"""RSS candidate fetching and fulltext extraction service."""
from __future__ import annotations

import concurrent.futures as cf
import hashlib
import json
import os
import re
import urllib.parse as up
from typing import Any

from zpd import config, db
from zpd.services import blacklist, learning_log

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)


def looks_garbled(text: str) -> bool:
    """Detect anti-bot obfuscated strings (e.g. CDN challenge tokens)."""
    return bool(re.search(r"[A-Za-z0-9_-]{120,}", text or ""))


def unwrap_feed_link(url: str) -> str:
    """Unwrap redirect links such as boyouquan /go?link=..."""
    try:
        q = up.parse_qs(up.urlparse(url or "").query).get("link")
        if q and q[0].startswith("http"):
            return q[0]
    except Exception:
        pass
    return url


def load_sources_config() -> dict[str, Any]:
    path = config.sources_path()
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return {}


def fetch_candidates() -> tuple[dict[str, Any], int]:
    """Fetch latest entries from enabled RSS sources and filter seen/blacklisted items."""
    try:
        import feedparser
        import requests as rq
    except Exception as exc:
        return {"ok": False, "error": f"缺少抓取依赖: {exc}"}, 500

    cfg = load_sources_config()
    srcs: list[dict[str, Any]] = []
    for cat in cfg.get("categories", []):
        for src in cat.get("sources", []):
            if src.get("enabled") is False:
                continue
            item = dict(src)
            item.setdefault("category", cat.get("id", ""))
            item.setdefault("category_name", cat.get("name", ""))
            srcs.append(item)

    seen = set(learning_log.extract_seen_urls())
    for d in db.list_dates():
        for c in db.cards(d["date"]):
            if c.get("src_url"):
                seen.add(c["src_url"])

    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/rss+xml, application/xml, text/xml, */*",
    }

    def _fetch_one(src: dict[str, Any]) -> dict[str, Any]:
        sid = src.get("id")
        rss_url = src.get("rss") or src.get("url")
        try:
            resp = rq.get(rss_url, headers=headers, timeout=25)
            feed = feedparser.parse(resp.content)
            items = []
            for entry in feed.entries[:10]:
                link = unwrap_feed_link(entry.get("link", ""))
                summary = re.sub(r"<[^>]+>", "", entry.get("summary", ""))[:280]
                hit = blacklist.check_text((entry.get("title", "") or "") + " " + summary)
                items.append({
                    "title": entry.get("title", ""),
                    "link": link,
                    "seen": link in seen,
                    "date": entry.get("published", entry.get("updated", "")),
                    "summary": summary,
                    "blocked": (hit["name"] + ":" + hit["keyword"]) if hit else None,
                })
            return {
                "id": sid,
                "name": src.get("name", ""),
                "category": src.get("category", ""),
                "category_name": src.get("category_name", ""),
                "source_class": src.get("source_class", ""),
                "rss": rss_url,
                "items": items,
                "error": None if items else f"empty/status {getattr(feed, 'bozo_exception', '')}",
            }
        except Exception as exc:
            return {
                "id": sid,
                "name": src.get("name", ""),
                "category": src.get("category", ""),
                "category_name": src.get("category_name", ""),
                "source_class": src.get("source_class", ""),
                "rss": rss_url,
                "items": [],
                "error": f"{type(exc).__name__}: {exc}"[:200],
            }

    with cf.ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(_fetch_one, srcs))

    try:
        cache_dir = config.rss_cache_dir()
        os.makedirs(cache_dir, exist_ok=True)
        now = config.now_iso()
        for entry in results:
            with open(os.path.join(cache_dir, f"{entry['id']}.json"), "w", encoding="utf-8") as fh:
                json.dump({**entry, "fetched_at": now}, fh, ensure_ascii=False)
    except Exception:
        pass

    return {"ok": True, "date": config.today_str(), "sources": results}, 200


def fetch_fulltext(raw_url: str) -> tuple[dict[str, Any], int]:
    """Fetch and extract article body text with caching and quality gates."""
    url = unwrap_feed_link((raw_url or "").strip())
    if not re.match(r"^https?://", url):
        return {"ok": False, "error": "url 需以 http(s) 开头"}, 400

    cache_dir = config.fulltext_dir()
    os.makedirs(cache_dir, exist_ok=True)
    key = hashlib.sha1(url.encode("utf-8")).hexdigest()[:16]
    cache_file = os.path.join(cache_dir, key + ".json")

    try:
        if os.path.exists(cache_file) and os.path.getmtime(cache_file) > 0:
            with open(cache_file, encoding="utf-8") as fh:
                cached = json.load(fh)
            if cached.get("ok") and "qualified" not in cached:
                text_val = cached.get("text", "")
                zh_count = len(re.findall(r"[\u4e00-\u9fff]", text_val))
                is_zh = zh_count >= len(text_val) * 0.25
                min_chars = 1500 if is_zh else 2000
                cached.update({
                    "zh_chars": zh_count,
                    "language": "zh" if is_zh else "en",
                    "min_chars": min_chars,
                    "qualified": len(text_val) >= min_chars,
                })
            if looks_garbled(cached.get("text", "")):
                cached["ok"] = False
                cached["qualified"] = False
                cached["error"] = "正文疑似反爬混淆（长连续无空格字符串）"
            cached["cached"] = True
            return cached, 200
    except Exception:
        pass

    try:
        import requests as rq
        import trafilatura

        headers = {
            "User-Agent": USER_AGENT,
            "Accept-Language": "en-US,en;q=0.9,zh-CN;q=0.8",
        }
        resp = rq.get(url, headers=headers, timeout=25)
        if resp.status_code >= 400:
            return {"ok": False, "url": url, "error": f"HTTP {resp.status_code}"}, 502

        raw_html = resp.text
        text = (
            trafilatura.extract(
                raw_html,
                include_comments=False,
                include_tables=False,
                include_formatting=False,
                favor_recall=True,
            )
            or ""
        )
        if len(text) < 600:
            try:
                from bs4 import BeautifulSoup

                soup = BeautifulSoup(raw_html, "html.parser")
                for tag in soup(["script", "style", "nav", "header", "footer", "aside"]):
                    tag.decompose()
                alt = "\n\n".join(p.get_text(" ", strip=True) for p in soup.find_all("p"))
                if len(alt) > len(text):
                    text = alt
            except Exception:
                pass

        title = author = published = ""
        try:
            meta = trafilatura.extract_metadata(raw_html)
            if meta:
                title = meta.title or ""
                author = meta.author or ""
                published = meta.date or ""
        except Exception:
            pass

        text = re.sub(r"\n{3,}", "\n\n", text).strip()
        zh_chars = len(re.findall(r"[\u4e00-\u9fff]", text))
        is_zh = zh_chars >= len(text) * 0.25
        min_chars = 1500 if is_zh else 2000
        out: dict[str, Any] = {
            "ok": len(text) >= 400,
            "url": url,
            "title": title,
            "author": author,
            "published": published,
            "chars": len(text),
            "words": len(text.split()),
            "zh_chars": zh_chars,
            "language": "zh" if is_zh else "en",
            "min_chars": min_chars,
            "qualified": len(text) >= min_chars,
            "text": text[:60000],
            "truncated": len(text) > 60000,
            "cached": False,
        }
        if looks_garbled(text):
            out["ok"] = False
            out["qualified"] = False
            out["error"] = "正文疑似反爬混淆（长连续无空格字符串）"
        elif len(text) < 400:
            out["error"] = "正文抽取过短（付费墙/反爬/非文章页）"
        elif not out["qualified"]:
            lang_cn = "中文" if is_zh else "英文"
            out["error"] = f"字数硬截断：{lang_cn}正文 {len(text)} 字，低于 {min_chars} 门槛"

        with open(cache_file, "w", encoding="utf-8") as fh:
            json.dump(out, fh, ensure_ascii=False)
        return out, 200
    except Exception as exc:
        return {"ok": False, "url": url, "error": f"{type(exc).__name__}: {exc}"[:200]}, 502

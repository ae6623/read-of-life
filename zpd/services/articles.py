"""Article lifecycle service: ingest, admin CRUD, disk sync, and disk bootstrap."""
from __future__ import annotations

import glob
import json
import os
import re
import traceback
from typing import Any

from bs4 import BeautifulSoup

from zpd import config, db
from zpd.renderers import jd as jd_renderer
from zpd.renderers import lit as lit_renderer
from zpd.renderers import legacy as legacy_renderer
from zpd.services import blacklist, learning_log


def _write_disk_files(date: str, slug: str, html_text: str, md_text: str) -> None:
    adir = os.path.join(config.ARTICLES_DIR, date)
    mdir = os.path.join(config.MD_DIR, date)
    os.makedirs(adir, exist_ok=True)
    os.makedirs(mdir, exist_ok=True)
    with open(os.path.join(adir, slug + ".html"), "w", encoding="utf-8") as fh:
        fh.write(html_text)
    with open(os.path.join(mdir, slug + ".md"), "w", encoding="utf-8") as fh:
        fh.write(md_text.strip() + "\n")


def _remove_disk_files(date: str, slug: str) -> None:
    for path in (
        os.path.join(config.ARTICLES_DIR, date, slug + ".html"),
        os.path.join(config.MD_DIR, date, slug + ".md"),
    ):
        try:
            if os.path.exists(path):
                os.remove(path)
        except OSError:
            pass


def ingest_articles(
    articles: list[dict[str, Any]],
    body_date: str | None = None,
    strict_quotes: bool = True,
    skip_blacklist: bool = False,
) -> tuple[dict[str, Any], int]:
    """Validate, render, persist, and sync a batch of articles."""
    default_date = body_date or config.today_str()
    results: list[dict[str, Any]] = []
    metas: list[dict[str, Any]] = []
    ok_n = 0

    for item in articles:
        try:
            if not isinstance(item, dict):
                raise ValueError("article 不是对象")
            if not skip_blacklist:
                hit = blacklist.check_article(item)
                if hit:
                    raise ValueError(f"blacklist: {hit['name']} 命中「{hit['keyword']}」——按规则不生产，请换主题")
            date = item.get("date") or default_date
            if item.get("kind", "jd") == "jd":
                item_norm = {**item, "kind": "jd"}
                meta, html_text, md_text, page_title = jd_renderer.render_article(
                    item_norm, date, strict_quotes=strict_quotes
                )
            elif item.get("kind") in ("lit", "bookwall"):
                item_norm = {**item, "kind": item.get("kind")}
                meta, html_text, md_text, page_title = lit_renderer.render_article(item_norm, date)
            else:
                meta, html_text, md_text, page_title = legacy_renderer.render_article(item, date)

            db.upsert_article(date, meta, html_text, md_text, page_title)
            _write_disk_files(date, meta["slug"], html_text, md_text)

            # Dedupe same-day RSS source if slug changed
            if meta.get("kind") == "rss":
                for row in db.cards(date):
                    if (
                        row["slug"] != meta["slug"]
                        and row.get("kind") == "rss"
                        and row.get("source") == meta.get("source")
                    ):
                        db.delete_article(date, row["slug"])
                        _remove_disk_files(date, row["slug"])

            pool_theme = item.get("pool_theme")
            if not pool_theme and isinstance(item.get("pool"), dict):
                pool_theme = item["pool"].get("theme")
            metas.append({**meta, "pool_theme": pool_theme})
            ok_n += 1
            results.append({
                "ok": True,
                "slug": meta["slug"],
                "date": date,
                "url": f"/articles/{date}/{meta['slug']}.html",
            })
        except Exception as exc:
            results.append({
                "ok": False,
                "slug": (item or {}).get("slug") if isinstance(item, dict) else None,
                "error": str(exc),
                "trace": traceback.format_exc()[-600:],
            })

    if metas:
        learning_log.sync_articles_to_log(metas[0]["date"], metas)

    payload = {
        "ok": ok_n == len(articles),
        "date": default_date,
        "written": ok_n,
        "total": len(articles),
        "results": results,
    }
    return payload, (200 if ok_n else 422)


def save_admin_article(payload: dict[str, Any]) -> dict[str, Any]:
    """Create or update an article from the Admin UI (structured form or raw JSON)."""
    if not isinstance(payload, dict):
        raise ValueError("请求体需为 JSON 对象")

    date = (payload.get("date") or config.today_str()).strip()
    slug = (payload.get("slug") or "").strip()
    if not slug or not re.fullmatch(r"[A-Za-z0-9._-]+", slug):
        raise ValueError("slug 仅允许字母、数字、连字符、下划线或点号")

    skip_blacklist = bool(payload.get("skip_blacklist", False))
    strict_quotes = bool(payload.get("strict_quotes", False))

    tags = payload.get("tags") or []
    if isinstance(tags, str):
        tags = [t.strip() for t in re.split(r"[,，\s]+", tags) if t.strip()]

    article_data: dict[str, Any] = {
        "kind": payload.get("kind") or "jd",
        "date": date,
        "slug": slug,
        "seq": int(payload.get("seq") or 0) or None,
        "title": (payload.get("title") or "").strip(),
        "subtitle": (payload.get("subtitle") or "").strip(),
        "domain": (payload.get("domain") or config.DEFAULT_DOMAINS[0]).strip(),
        "source": (payload.get("source") or "").strip(),
        "author": (payload.get("author") or "").strip(),
        "pub_date": (payload.get("pub_date") or "").strip(),
        "src_title": (payload.get("src_title") or "").strip(),
        "src_url": (payload.get("src_url") or "").strip(),
        "claim": (payload.get("claim") or "").strip(),
        "editor_note": (payload.get("editor_note") or "").strip(),
        "lead": (payload.get("lead") or "").strip(),
        "blindspot": (payload.get("blindspot") or "").strip(),
        "question": (payload.get("question") or "").strip(),
        "read": int(payload.get("read") or 6),
        "tags": tags,
        "refs": payload.get("refs") or [],
        "subtype": (payload.get("subtype") or "work").strip(),
        "series": (payload.get("series") or "").strip(),
        "writer": (payload.get("writer") or "").strip(),
        "writer_years": (payload.get("writer_years") or "").strip(),
        "work": (payload.get("work") or "").strip(),
        "period": (payload.get("period") or "").strip(),
        "tag": (payload.get("tag") or "").strip(),
    }

    # Support structured prose/secs OR plain Markdown body from admin editor
    if isinstance(payload.get("blocks"), list) and payload["blocks"]:
        article_data["kind"] = "lit"
        article_data["blocks"] = payload["blocks"]
    elif isinstance(payload.get("prose"), list) and payload["prose"]:
        article_data["form"] = "prose"
        article_data["prose"] = payload["prose"]
    elif isinstance(payload.get("secs"), list) and payload["secs"]:
        article_data["form"] = "sections"
        article_data["secs"] = payload["secs"]
    elif isinstance(payload.get("md_body"), str) and payload["md_body"].strip():
        article_data["form"] = "prose"
        article_data["prose"] = jd_renderer.markdown_to_prose_blocks(payload["md_body"])
    else:
        raise ValueError("文章正文不能为空（请提供 prose、secs 或 md_body）")

    res, status = ingest_articles(
        [article_data],
        body_date=date,
        strict_quotes=strict_quotes,
        skip_blacklist=skip_blacklist,
    )
    if status >= 400 or not res.get("ok"):
        err = res["results"][0].get("error") if res.get("results") else "保存失败"
        raise ValueError(err)

    # If renaming date/slug during edit, remove the previous record
    orig_date = (payload.get("orig_date") or "").strip()
    orig_slug = (payload.get("orig_slug") or "").strip()
    if orig_date and orig_slug and (orig_date != date or orig_slug != slug):
        delete_article_everywhere(orig_date, orig_slug)

    return db.get_article(date, slug) or {}


def delete_article_everywhere(date: str, slug: str) -> bool:
    deleted = db.delete_article(date, slug)
    _remove_disk_files(date, slug)
    learning_log.remove_article_from_log(date, slug)
    return deleted


def _parse_html_article(date: str, slug: str, html_text: str, md_text: str) -> tuple[dict[str, Any], str]:
    """Extract structured card metadata from an existing rendered HTML file."""
    soup = BeautifulSoup(html_text, "html.parser")
    h1 = soup.select_one("h1")
    title = h1.get_text(" ", strip=True) if h1 else slug
    page_title = soup.title.get_text(" ", strip=True) if soup.title else title
    desc_meta = soup.find("meta", attrs={"name": "description"})
    sub_el = soup.select_one(".jd-sub") or soup.select_one(".subtitle")
    subtitle = sub_el.get_text(" ", strip=True) if sub_el else (desc_meta.get("content", "") if desc_meta else "")

    is_jd = bool(soup.select_one(".jd-page"))
    kind = "jd" if is_jd else ("rss" if slug.startswith("rss") else "s36")

    seq_m = re.search(r"-(\d+)", slug)
    seq = int(seq_m.group(1)) if seq_m else 0

    kicker = soup.select_one(".kicker")
    kicker_txt = kicker.get_text(" ", strip=True) if kicker else ""
    domain = ""
    for d in config.DEFAULT_DOMAINS:
        if d in kicker_txt:
            domain = d
            break

    src_url = src_title = source = author = pub_date = ""
    read_min = 6
    srcbar = soup.select_one(".jd-srcbar")
    if srcbar:
        a_tag = srcbar.find("a")
        if a_tag:
            src_url = a_tag.get("href", "")
            src_title = a_tag.get_text(" ", strip=True)
        metas = [sp.get_text(" ", strip=True) for sp in srcbar.select(".jd-src-meta")]
        if metas:
            parts = [p.strip() for p in metas[0].split("·") if p.strip()]
            if len(parts) == 3:
                author, source, pub_date = parts
            elif len(parts) == 2:
                author, source = parts
            elif len(parts) == 1:
                source = parts[0]
        for mt in metas:
            rm = re.search(r"(\d+)\s*分钟", mt)
            if rm:
                read_min = int(rm.group(1))

    claim_el = soup.select_one(".jd-claim p")
    claim = claim_el.get_text(" ", strip=True) if claim_el else ""
    ednote_el = soup.select_one(".jd-ednote-box p")
    editor_note = ednote_el.get_text(" ", strip=True) if ednote_el else ""
    tags = [
        sp.get_text(" ", strip=True).lstrip("#")
        for sp in soup.select(".jd-tags span, .tags span")
        if sp.get_text(strip=True)
    ]

    # Parse prose blocks from .jd-prose so admin editor can edit existing articles directly
    prose: list[dict[str, Any]] = []
    prose_el = soup.select_one(".jd-prose")
    if prose_el:
        for child in prose_el.find_all(recursive=False):
            if child.name == "p":
                prose.append({"p": child.get_text(" ", strip=True)})
            elif child.name == "h3":
                prose.append({"h3": child.get_text(" ", strip=True)})
            elif child.name == "ul":
                prose.append({"li": [li.get_text(" ", strip=True) for li in child.select("li")]})
            elif child.name == "blockquote":
                q: dict[str, str] = {}
                en = child.select_one(".jd-quote-en")
                zh = child.select_one(".jd-quote-zh")
                why = child.select_one(".jd-quote-why")
                if en:
                    q["en"] = en.get_text(" ", strip=True).strip("“”\"")
                if zh:
                    q["zh"] = zh.get_text(" ", strip=True)
                if why:
                    q["why"] = why.get_text(" ", strip=True)
                if q:
                    prose.append({"quote": q})

    meta: dict[str, Any] = {
        "slug": slug,
        "seq": seq,
        "kind": kind,
        "source": source,
        "src_title": src_title,
        "src_url": src_url,
        "author": author,
        "pub_date": pub_date,
        "domain": domain or config.DEFAULT_DOMAINS[0],
        "theme": domain or "",
        "title": title,
        "short": title[:18],
        "subtitle": subtitle,
        "claim": claim,
        "editor_note": editor_note,
        "form": "prose" if prose else "sections",
        "read": read_min,
        "tags": tags,
        "file": f"articles/{date}/{slug}.html",
        "date": date,
    }
    if prose:
        meta["prose"] = prose
    return meta, page_title


def sync_from_disk(overwrite: bool = False) -> dict[str, Any]:
    """Import HTML/MD articles from articles/<date>/*.html into SQLite."""
    db.init_db()
    imported = 0
    skipped = 0
    if not os.path.isdir(config.ARTICLES_DIR):
        return {"imported": 0, "skipped": 0}

    date_dirs = sorted(
        d
        for d in os.listdir(config.ARTICLES_DIR)
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", d)
        and os.path.isdir(os.path.join(config.ARTICLES_DIR, d))
    )
    for date in date_dirs:
        html_files = sorted(glob.glob(os.path.join(config.ARTICLES_DIR, date, "*.html")))
        for hp in html_files:
            slug = os.path.splitext(os.path.basename(hp))[0]
            if not overwrite and db.get_article(date, slug):
                skipped += 1
                continue
            with open(hp, encoding="utf-8") as fh:
                html_text = fh.read()
            md_path = os.path.join(config.MD_DIR, date, slug + ".md")
            md_text = ""
            if os.path.exists(md_path):
                with open(md_path, encoding="utf-8") as fh:
                    md_text = fh.read()
            meta, page_title = _parse_html_article(date, slug, html_text, md_text)
            db.upsert_article(date, meta, html_text, md_text, page_title)
            imported += 1
    return {"imported": imported, "skipped": skipped}

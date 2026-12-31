"""Learning log synchronization (data/learning-log.json)."""
from __future__ import annotations

import json
import os
from typing import Any

from zpd import config, db


def load_log() -> dict[str, Any]:
    path = config.log_path()
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return {}


def save_log(log: dict[str, Any]) -> None:
    path = config.log_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(log, fh, ensure_ascii=False, indent=2)


def extract_seen_urls(log: dict[str, Any] | None = None) -> list[str]:
    """Normalize rss_seen (dict or list) into a deduplicated URL list."""
    data = log if log is not None else load_log()
    raw_seen = data.get("rss_seen", [])
    urls: list[str] = []
    if isinstance(raw_seen, dict):
        for val in raw_seen.values():
            if isinstance(val, list):
                urls.extend(val)
            elif val:
                urls.append(val)
    elif isinstance(raw_seen, list):
        urls.extend(raw_seen)
    return list(dict.fromkeys(u for u in urls if u))


def _record_seen_url(seen: Any, source: str, url: str) -> None:
    if not url:
        return
    if isinstance(seen, dict):
        bucket = seen.setdefault(source or "RSS", [])
        if isinstance(bucket, list) and url not in bucket:
            bucket.append(url)
    elif isinstance(seen, list) and url not in seen:
        seen.append(url)


def sync_articles_to_log(date: str, metas: list[dict[str, Any]]) -> None:
    """Merge newly written article metadata into data/learning-log.json."""
    log = load_log()
    topics = log.setdefault("topics", [])
    rss_topics = log.setdefault("rss_topics", [])
    jd_topics = log.setdefault("jd_topics", [])
    pool = log.setdefault("theme_pool", [])
    seen = log.setdefault("rss_seen", {})
    day = db.day_of(date)

    for m in metas:
        file_rel = f"articles/{date}/{m['slug']}.html"
        kind = m.get("kind")
        if kind == "jd":
            if not any(t.get("file") == file_rel for t in jd_topics):
                jd_topics.append({
                    "day": day,
                    "date": date,
                    "source": m.get("source", ""),
                    "source_url": m.get("src_url", ""),
                    "src_title": m.get("src_title", ""),
                    "title": m.get("title", ""),
                    "domain": m.get("domain", ""),
                    "theme": m.get("subtitle", ""),
                    "file": file_rel,
                    "series": "jd",
                })
            _record_seen_url(seen, m.get("source") or "RSS", m.get("src_url") or "")
        elif kind == "lit":
            lit = log.setdefault("lit_topics", [])
            if not any(t.get("file") == file_rel for t in lit):
                lit.append({
                    "day": day,
                    "date": date,
                    "slug": m.get("slug", ""),
                    "title": m.get("title", ""),
                    "subtype": m.get("subtype", "work"),
                    "writer": m.get("author", ""),
                    "work": m.get("work", ""),
                    "period": m.get("period", ""),
                    "file": file_rel,
                    "series": "lit",
                })
            _record_seen_url(seen, "lit", m.get("src_url") or "")
        elif kind == "bookwall":
            bw = log.setdefault("bookwall_topics", [])
            if not any(t.get("file") == file_rel for t in bw):
                bw.append({
                    "day": day,
                    "date": date,
                    "slug": m.get("slug", ""),
                    "title": m.get("title", ""),
                    "writer": m.get("author", ""),
                    "work": m.get("work", ""),
                    "period": m.get("period", ""),
                    "file": file_rel,
                    "series": "bookwall",
                })
            _record_seen_url(seen, "bookwall", m.get("src_url") or "")
        elif kind == "rss":
            if not any(t.get("file") == file_rel for t in rss_topics):
                rss_topics.append({
                    "day": day,
                    "date": date,
                    "source": m.get("source", ""),
                    "source_url": m.get("src_url", ""),
                    "rss_title": m.get("src_title", ""),
                    "title": m.get("title", ""),
                    "domain": m.get("domain", ""),
                    "theme": m.get("theme", ""),
                    "level": "L2",
                    "mastery": None,
                    "file": file_rel,
                    "quiz_count": 3,
                    "series": "rss",
                })
            _record_seen_url(seen, m.get("source") or "RSS", m.get("src_url") or "")
        else:
            if not any(t.get("file") == file_rel for t in topics):
                topics.append({
                    "day": day,
                    "date": date,
                    "slot": m.get("seq", 0),
                    "title": m.get("title", ""),
                    "theme": m.get("theme", ""),
                    "domain": m.get("domain", ""),
                    "keywords": [],
                    "level": "L2",
                    "mastery": None,
                    "file": file_rel,
                    "quiz_count": 3,
                    "series": "s36",
                })
            for item in pool:
                if (
                    item.get("status") != "used"
                    and item.get("domain") == m.get("domain")
                    and (
                        item.get("theme") == m.get("pool_theme")
                        or item.get("theme") == m.get("theme")
                    )
                ):
                    item["status"] = "used"
                    item["date"] = date
                    item["file"] = file_rel
                    break

    dates = db.list_dates()
    log["day_count"] = len(dates)
    log["updated"] = max((d["date"] for d in dates), default=date)
    log["daily_articles"] = dates[-1]["count"] if dates else 0
    save_log(log)


def remove_article_from_log(date: str, slug: str) -> None:
    """Remove deleted article entry from learning-log.json lists."""
    log = load_log()
    if not log:
        return
    file_rel = f"articles/{date}/{slug}.html"
    for key in ("jd_topics", "rss_topics", "topics", "lit_topics", "bookwall_topics"):
        if isinstance(log.get(key), list):
            log[key] = [t for t in log[key] if t.get("file") != file_rel]
    dates = db.list_dates()
    log["day_count"] = len(dates)
    log["daily_articles"] = dates[-1]["count"] if dates else 0
    save_log(log)


def sync_theme_pool_to_log(themes: list[dict[str, Any]]) -> None:
    """Write current DB themes back to learning-log.json theme_pool for compatibility."""
    log = load_log()
    log["theme_pool"] = [
        {
            "domain": t["domain"],
            "theme": t["title"],
            "description": t.get("description", ""),
            "status": t["status"],
            "priority": t.get("priority", 0),
            "date": t.get("used_date", ""),
            "file": t.get("article_file", ""),
            "tags": t.get("tags", []),
        }
        for t in themes
    ]
    save_log(log)

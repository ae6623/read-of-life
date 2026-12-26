"""SQLite storage layer: articles, content themes, and site settings."""
from __future__ import annotations

import datetime as dt
import json
import os
import sqlite3
from typing import Any

from zpd import config

_SCHEMA = """
CREATE TABLE IF NOT EXISTS articles (
  date TEXT NOT NULL,
  slug TEXT NOT NULL,
  seq INTEGER NOT NULL DEFAULT 0,
  kind TEXT NOT NULL DEFAULT 'jd',
  meta TEXT NOT NULL,
  page_html TEXT NOT NULL DEFAULT '',
  md TEXT NOT NULL DEFAULT '',
  page_title TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  PRIMARY KEY (date, slug)
);
CREATE INDEX IF NOT EXISTS idx_articles_date_seq ON articles(date, seq);

CREATE TABLE IF NOT EXISTS themes (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  domain TEXT NOT NULL,
  title TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'unused',
  priority INTEGER NOT NULL DEFAULT 0,
  used_date TEXT NOT NULL DEFAULT '',
  article_file TEXT NOT NULL DEFAULT '',
  tags TEXT NOT NULL DEFAULT '[]',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  UNIQUE(domain, title)
);
CREATE INDEX IF NOT EXISTS idx_themes_status_domain ON themes(status, domain);

CREATE TABLE IF NOT EXISTS settings (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
"""


def connect() -> sqlite3.Connection:
    path = config.db_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    conn = sqlite3.connect(path, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=30000")
    return conn


def init_db() -> str:
    path = config.db_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with connect() as conn:
        conn.executescript(_SCHEMA)
    return path


# ============================ Articles ============================

def _row_to_card(row: sqlite3.Row) -> dict[str, Any]:
    meta = json.loads(row["meta"])
    meta.setdefault("slug", row["slug"])
    meta.setdefault("seq", row["seq"])
    meta.setdefault("kind", row["kind"])
    meta["date"] = row["date"]
    meta.setdefault("file", f"articles/{row['date']}/{row['slug']}.html")
    meta["created_at"] = row["created_at"]
    meta["updated_at"] = row["updated_at"]
    return meta


def upsert_article(
    date: str,
    meta: dict[str, Any],
    page_html: str = "",
    md: str = "",
    page_title: str = "",
) -> dict[str, Any]:
    init_db()
    meta = dict(meta)
    meta["date"] = date
    meta.setdefault("file", f"articles/{date}/{meta['slug']}.html")
    ts = config.now_iso()
    with connect() as conn:
        conn.execute(
            """INSERT INTO articles(date, slug, seq, kind, meta, page_html, md, page_title, created_at, updated_at)
               VALUES(?,?,?,?,?,?,?,?,?,?)
               ON CONFLICT(date, slug) DO UPDATE SET
                 seq=excluded.seq, kind=excluded.kind, meta=excluded.meta,
                 page_html=excluded.page_html, md=excluded.md, page_title=excluded.page_title,
                 updated_at=excluded.updated_at""",
            (
                date,
                meta["slug"],
                int(meta.get("seq") or 0),
                meta.get("kind", "jd"),
                json.dumps(meta, ensure_ascii=False),
                page_html or "",
                md or "",
                page_title or "",
                ts,
                ts,
            ),
        )
    return meta


def cards(date: str) -> list[dict[str, Any]]:
    init_db()
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM articles WHERE date=? ORDER BY seq, slug", (date,)
        ).fetchall()
    return [_row_to_card(r) for r in rows]


def list_articles(
    date: str | None = None,
    domain: str | None = None,
    kind: str | None = None,
    q: str | None = None,
    limit: int = 200,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    init_db()
    where = []
    params: list[Any] = []
    if date:
        where.append("date = ?")
        params.append(date)
    if kind:
        where.append("kind = ?")
        params.append(kind)

    sql = "SELECT * FROM articles"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY date DESC, seq ASC, slug ASC"

    with connect() as conn:
        rows = conn.execute(sql, params).fetchall()

    items = [_row_to_card(r) for r in rows]
    if domain:
        items = [it for it in items if (it.get("domain") or "") == domain]
    if q:
        needle = q.strip().lower()
        items = [
            it
            for it in items
            if needle in (it.get("title") or "").lower()
            or needle in (it.get("subtitle") or "").lower()
            or needle in (it.get("source") or "").lower()
            or needle in (it.get("slug") or "").lower()
            or needle in " ".join(it.get("tags") or []).lower()
        ]
    total = len(items)
    return items[offset : offset + limit], total


def get_article(date: str, slug: str) -> dict[str, Any] | None:
    init_db()
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM articles WHERE date=? AND slug=?", (date, slug)
        ).fetchone()
    return dict(row) if row else None


def delete_article(date: str, slug: str) -> bool:
    init_db()
    with connect() as conn:
        cur = conn.execute("DELETE FROM articles WHERE date=? AND slug=?", (date, slug))
        return cur.rowcount > 0


def list_dates() -> list[dict[str, Any]]:
    init_db()
    with connect() as conn:
        rows = conn.execute(
            "SELECT date, COUNT(*) AS n FROM articles GROUP BY date ORDER BY date"
        ).fetchall()
    return [{"date": r["date"], "count": r["n"]} for r in rows]


def latest_date() -> str | None:
    ds = list_dates()
    return ds[-1]["date"] if ds else None


def article_count() -> int:
    init_db()
    with connect() as conn:
        row = conn.execute("SELECT COUNT(*) AS n FROM articles").fetchone()
    return int(row["n"]) if row else 0


def day_of(date: str) -> int:
    """Return 1-based day index for date."""
    ds = [d["date"] for d in list_dates()]
    if date in ds:
        return ds.index(date) + 1
    return sum(1 for d in ds if d < date) + 1


def date_info(date: str) -> dt.date:
    y, m, d = [int(x) for x in date.split("-")]
    return dt.date(y, m, d)


def day_parts(date: str) -> tuple[str, str, str]:
    """Return (day_pad, date_cn, date_dot)."""
    info = date_info(date)
    return (
        f"{day_of(date):03d}",
        f"{info.year} 年 {info.month} 月 {info.day} 日",
        f"{info.year:04d}.{info.month:02d}.{info.day:02d}",
    )


# ============================ Content Themes ============================

def _row_to_theme(row: sqlite3.Row) -> dict[str, Any]:
    try:
        tags = json.loads(row["tags"]) if row["tags"] else []
    except Exception:
        tags = []
    return {
        "id": row["id"],
        "domain": row["domain"],
        "title": row["title"],
        "description": row["description"],
        "status": row["status"],
        "priority": row["priority"],
        "used_date": row["used_date"],
        "article_file": row["article_file"],
        "tags": tags,
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def list_themes(
    domain: str | None = None,
    status: str | None = None,
    q: str | None = None,
) -> list[dict[str, Any]]:
    init_db()
    where = []
    params: list[Any] = []
    if domain:
        where.append("domain = ?")
        params.append(domain)
    if status:
        where.append("status = ?")
        params.append(status)
    sql = "SELECT * FROM themes"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY priority DESC, id DESC"
    with connect() as conn:
        rows = conn.execute(sql, params).fetchall()
    items = [_row_to_theme(r) for r in rows]
    if q:
        needle = q.strip().lower()
        items = [
            it
            for it in items
            if needle in it["title"].lower()
            or needle in it["description"].lower()
            or needle in it["domain"].lower()
            or needle in " ".join(it["tags"]).lower()
        ]
    return items


def get_theme(theme_id: int) -> dict[str, Any] | None:
    init_db()
    with connect() as conn:
        row = conn.execute("SELECT * FROM themes WHERE id=?", (theme_id,)).fetchone()
    return _row_to_theme(row) if row else None


def upsert_theme(
    domain: str,
    title: str,
    description: str = "",
    status: str = "unused",
    priority: int = 0,
    used_date: str = "",
    article_file: str = "",
    tags: list[str] | None = None,
) -> dict[str, Any]:
    init_db()
    ts = config.now_iso()
    tags_json = json.dumps(tags or [], ensure_ascii=False)
    with connect() as conn:
        conn.execute(
            """INSERT INTO themes(domain, title, description, status, priority, used_date, article_file, tags, created_at, updated_at)
               VALUES(?,?,?,?,?,?,?,?,?,?)
               ON CONFLICT(domain, title) DO UPDATE SET
                 description=excluded.description,
                 status=excluded.status,
                 priority=excluded.priority,
                 used_date=excluded.used_date,
                 article_file=excluded.article_file,
                 tags=excluded.tags,
                 updated_at=excluded.updated_at""",
            (domain, title, description, status, int(priority), used_date, article_file, tags_json, ts, ts),
        )
        row = conn.execute(
            "SELECT * FROM themes WHERE domain=? AND title=?", (domain, title)
        ).fetchone()
    return _row_to_theme(row)


def update_theme(theme_id: int, fields: dict[str, Any]) -> dict[str, Any] | None:
    init_db()
    existing = get_theme(theme_id)
    if not existing:
        return None
    allowed = {
        "domain": fields.get("domain", existing["domain"]),
        "title": fields.get("title", existing["title"]),
        "description": fields.get("description", existing["description"]),
        "status": fields.get("status", existing["status"]),
        "priority": int(fields.get("priority", existing["priority"])),
        "used_date": fields.get("used_date", existing["used_date"]),
        "article_file": fields.get("article_file", existing["article_file"]),
        "tags": json.dumps(fields.get("tags", existing["tags"]), ensure_ascii=False),
        "updated_at": config.now_iso(),
    }
    with connect() as conn:
        conn.execute(
            """UPDATE themes
               SET domain=?, title=?, description=?, status=?, priority=?,
                   used_date=?, article_file=?, tags=?, updated_at=?
               WHERE id=?""",
            (
                allowed["domain"],
                allowed["title"],
                allowed["description"],
                allowed["status"],
                allowed["priority"],
                allowed["used_date"],
                allowed["article_file"],
                allowed["tags"],
                allowed["updated_at"],
                theme_id,
            ),
        )
        row = conn.execute("SELECT * FROM themes WHERE id=?", (theme_id,)).fetchone()
    return _row_to_theme(row) if row else None


def delete_theme(theme_id: int) -> bool:
    init_db()
    with connect() as conn:
        cur = conn.execute("DELETE FROM themes WHERE id=?", (theme_id,))
        return cur.rowcount > 0


# ============================ Settings ============================

def get_setting(key: str, default: Any = None) -> Any:
    init_db()
    with connect() as conn:
        row = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    if not row:
        return default
    try:
        return json.loads(row["value"])
    except Exception:
        return row["value"]


def set_setting(key: str, value: Any) -> Any:
    init_db()
    ts = config.now_iso()
    encoded = json.dumps(value, ensure_ascii=False)
    with connect() as conn:
        conn.execute(
            """INSERT INTO settings(key, value, updated_at) VALUES(?,?,?)
               ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at""",
            (key, encoded, ts),
        )
    return value

#!/usr/bin/env python3
"""ZPD·DAILY 数据层：SQLite 单一数据源（文章 meta / 渲染后整页 HTML / Markdown）。

- DB 位置：环境变量 ZPD_DB，默认 /workspace/data/zpd.db
- 文章写入：upsert(date, meta, page_html, md)
- 读取：list_dates / cards(date) / get(date, slug) / latest_date / day_of(date)
"""
import datetime as dt
import json
import os
import re
import sqlite3

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.environ.get("ZPD_DB") or os.path.join(ROOT, "data", "zpd.db")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS articles (
  date TEXT NOT NULL,
  slug TEXT NOT NULL,
  seq INTEGER NOT NULL DEFAULT 0,
  kind TEXT NOT NULL DEFAULT 's36',
  meta TEXT NOT NULL,
  page_html TEXT NOT NULL DEFAULT '',
  md TEXT NOT NULL DEFAULT '',
  page_title TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  PRIMARY KEY (date, slug)
);
CREATE INDEX IF NOT EXISTS idx_articles_date_seq ON articles(date, seq);
"""


def connect():
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=30000")
    return conn


def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with connect() as c:
        c.executescript(_SCHEMA)
    return DB_PATH


def now_iso():
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).isoformat(timespec="seconds")


def upsert(date, meta, page_html="", md="", page_title=""):
    init_db()
    meta = dict(meta)
    meta["date"] = date
    meta.setdefault("file", f"articles/{date}/{meta['slug']}.html")
    ts = now_iso()
    with connect() as c:
        c.execute(
            """INSERT INTO articles(date, slug, seq, kind, meta, page_html, md, page_title, created_at, updated_at)
               VALUES(?,?,?,?,?,?,?,?,?,?)
               ON CONFLICT(date, slug) DO UPDATE SET
                 seq=excluded.seq, kind=excluded.kind, meta=excluded.meta,
                 page_html=excluded.page_html, md=excluded.md, page_title=excluded.page_title,
                 updated_at=excluded.updated_at""",
            (
                date, meta["slug"], int(meta.get("seq") or 0), meta.get("kind", "s36"),
                json.dumps(meta, ensure_ascii=False), page_html or "", md or "",
                page_title or "", ts, ts,
            ),
        )
    return meta


def _card(row):
    m = json.loads(row["meta"])
    m.setdefault("slug", row["slug"])
    m.setdefault("seq", row["seq"])
    m.setdefault("kind", row["kind"])
    m["date"] = row["date"]
    m.setdefault("file", f"articles/{row['date']}/{row['slug']}.html")
    return m


def cards(date):
    init_db()
    with connect() as c:
        rows = c.execute("SELECT * FROM articles WHERE date=? ORDER BY seq, slug", (date,)).fetchall()
    return [_card(r) for r in rows]


def get(date, slug):
    init_db()
    with connect() as c:
        r = c.execute("SELECT * FROM articles WHERE date=? AND slug=?", (date, slug)).fetchone()
    return dict(r) if r else None


def delete(date, slug):
    init_db()
    with connect() as c:
        c.execute("DELETE FROM articles WHERE date=? AND slug=?", (date, slug))


def list_dates():
    init_db()
    with connect() as c:
        rows = c.execute("SELECT date, COUNT(*) AS n FROM articles GROUP BY date ORDER BY date").fetchall()
    return [{"date": r["date"], "count": r["n"]} for r in rows]


def latest_date():
    ds = list_dates()
    return ds[-1]["date"] if ds else None


def day_of(date):
    """date 是第几天（从 1 开始）；不存在的日期返回 len(dates)+1（若晚于全部）或按位置。"""
    ds = [d["date"] for d in list_dates()]
    if date in ds:
        return ds.index(date) + 1
    return sum(1 for d in ds if d < date) + 1


def date_info(date):
    y, m, d = [int(x) for x in date.split("-")]
    return dt.date(y, m, d)


def day_parts(date):
    """(day_pad, date_cn, date_dot)"""
    info = date_info(date)
    return (f"{day_of(date):03d}", f"{info.year} 年 {info.month} 月 {info.day} 日",
            f"{info.year:04d}.{info.month:02d}.{info.day:02d}")


_TOKEN_PATH = os.path.join(ROOT, "data", "api-token.txt")


def api_token():
    """读取/生成 API 写入令牌（data/api-token.txt）。"""
    env = os.environ.get("ZPD_API_TOKEN")
    if env:
        return env.strip()
    if os.path.exists(_TOKEN_PATH):
        t = open(_TOKEN_PATH, encoding="utf-8").read().strip()
        if t:
            return t
    import secrets
    t = secrets.token_urlsafe(24)
    os.makedirs(os.path.dirname(_TOKEN_PATH), exist_ok=True)
    open(_TOKEN_PATH, "w", encoding="utf-8").write(t + "\n")
    return t

"""Centralized configuration and path helpers for ZPD·DAILY."""
from __future__ import annotations

import datetime as dt
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data")
ASSETS_DIR = os.path.join(ROOT, "assets")
ARTICLES_DIR = os.path.join(ROOT, "articles")
MD_DIR = os.path.join(ROOT, "md")

TZ = dt.timezone(dt.timedelta(hours=8))

DEFAULT_DOMAINS = [
    "时间与宇宙",
    "生命与自我",
    "文化与思维",
    "文明与未来",
    "心灵与关系",
    "思想与方法",
]

SITE_NAME = "最近发展区 · ZPD·DAILY"
GITHUB_REPO_URL = "https://github.com/ae6623/read-of-life"
MONITOR_URL = "https://luoyu-a.app.workbuddy.host/?sharecode=HQUSE3JWOA"


def db_path() -> str:
    return os.environ.get("ZPD_DB") or os.path.join(DATA_DIR, "zpd.db")


def log_path() -> str:
    return os.environ.get("ZPD_LOG") or os.path.join(DATA_DIR, "learning-log.json")


def blacklist_path() -> str:
    return os.environ.get("ZPD_BLACKLIST") or os.path.join(DATA_DIR, "blacklist.json")


def sources_path() -> str:
    return os.environ.get("ZPD_SOURCES") or os.path.join(DATA_DIR, "sources.json")


def token_path() -> str:
    return os.environ.get("ZPD_TOKEN_PATH") or os.path.join(DATA_DIR, "api-token.txt")


def fulltext_dir() -> str:
    return os.path.join(DATA_DIR, "fulltext")


def rss_cache_dir() -> str:
    return os.path.join(DATA_DIR, "rss")


def template_path() -> str:
    return os.path.join(DATA_DIR, "article-template.html")


def today_str() -> str:
    return dt.datetime.now(TZ).date().isoformat()


def now_iso() -> str:
    return dt.datetime.now(TZ).isoformat(timespec="seconds")

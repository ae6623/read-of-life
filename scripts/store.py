#!/usr/bin/env python3
"""向后兼容封装：委托给 zpd.db 与 zpd.auth（保留旧 scripts/store.py 导入接口）。"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from zpd import auth, config, db  # noqa: E402

DB_PATH = config.db_path()
connect = db.connect
init_db = db.init_db
now_iso = config.now_iso
upsert = db.upsert_article
cards = db.cards
get = db.get_article
delete = db.delete_article
list_dates = db.list_dates
latest_date = db.latest_date
day_of = db.day_of
date_info = db.date_info
day_parts = db.day_parts
api_token = auth.api_token

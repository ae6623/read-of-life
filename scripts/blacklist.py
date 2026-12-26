#!/usr/bin/env python3
"""向后兼容封装与 CLI：委托给 zpd.services.blacklist。

用法：
  python3 scripts/blacklist.py "标题文本"   # 检查一段文本
  python3 scripts/blacklist.py --scan      # 扫描 DB 现有文章，列出命中
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from zpd import db  # noqa: E402
from zpd.services.blacklist import (  # noqa: E402
    article_fields,
    check_article,
    check_text,
    labels,
    load,
)


def _scan():
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT date, slug, meta FROM articles ORDER BY date, seq, slug"
        ).fetchall()
    for row in rows:
        meta = json.loads(row["meta"])
        hit = check_article(meta)
        if hit:
            print(f"{row['date']} {row['slug']} | {hit['name']}:{hit['keyword']} | {meta.get('title')}")


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "--scan":
        _scan()
    elif len(sys.argv) >= 2:
        print(json.dumps(check_text(" ".join(sys.argv[1:])), ensure_ascii=False))
    else:
        print(json.dumps(labels(), ensure_ascii=False, indent=1))

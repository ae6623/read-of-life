#!/usr/bin/env python3
"""离线静态导出工具：基于 zpd.renderers.pages 生成 index.html 与 archive.html。

用法：
  python3 scripts/build_site.py            # 导出 DB 最新日期的首页与归档
  python3 scripts/build_site.py 2026-12-26 # 导出指定日期首页与归档
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from zpd import db  # noqa: E402
from zpd.renderers.common import (  # noqa: E402
    PALETTE_S36,
    RATIOS,
    clean_title,
    esc,
    hsum,
    note_card_html as note_html,
    num_cn,
)
from zpd.renderers.pages import render_archive, render_index  # noqa: E402
from zpd.services import articles  # noqa: E402


def build_index(date: str) -> None:
    html_text = render_index(date)
    if not html_text:
        raise ValueError(f"日期 {date} 无可导出文章")
    with open(os.path.join(ROOT, "index.html"), "w", encoding="utf-8") as fh:
        fh.write(html_text)


def build_archive() -> None:
    with open(os.path.join(ROOT, "archive.html"), "w", encoding="utf-8") as fh:
        fh.write(render_archive())


if __name__ == "__main__":
    db.init_db()
    if db.article_count() == 0:
        articles.sync_from_disk(overwrite=False)
    target_date = sys.argv[1] if len(sys.argv) > 1 else (db.latest_date() or "")
    if not target_date:
        print("DB 中暂无文章可导出")
        sys.exit(1)
    build_index(target_date)
    build_archive()
    print("built index.html + archive.html for", target_date)

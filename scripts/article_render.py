#!/usr/bin/env python3
"""把单篇「内容源 JSON」渲染成整页 HTML + Markdown + 卡片 meta（供 app.py 写入接口调用）。"""
import html
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
if os.path.join(ROOT, "scripts") not in sys.path:
    sys.path.insert(0, os.path.join(ROOT, "scripts"))

import render_issue as ri  # noqa: E402
import store  # noqa: E402

TEMPLATE_PATH = os.path.join(ROOT, "data", "article-template.html")


def _norm_article(a, date, total):
    a = dict(a)
    a["slug"] = a.get("slug") or f"{a.get('kind', 's36')}-{int(a.get('seq', 0)):02d}"
    a["kind"] = a.get("kind") or ("rss" if a["slug"].startswith("rss") else "s36")
    a["seq"] = int(a.get("seq") or 0)
    a.setdefault("source", "")
    a.setdefault("src_title", "")
    a.setdefault("src_url", "")
    a.setdefault("theme", "")
    a.setdefault("subtitle", "")
    a.setdefault("lead", "")
    a.setdefault("core", "")
    a.setdefault("read", 9)
    a.setdefault("tags", [])
    a["short"] = a.get("short") or a["title"][:18]
    # quiz 归一化为四元组 [qno, qtitle, stem, ans]
    a["quiz"] = [(q if len(q) >= 4 else [q[0], "", q[1], q[2]]) for q in a.get("quiz", [])]
    if len(a["quiz"]) != 3:
        raise ValueError(f"{a['slug']}: quiz 必须恰为 3 道（当前 {len(a['quiz'])}）")
    if len(a.get("refs") or []) < 4:
        raise ValueError(f"{a['slug']}: refs 至少 4 条真实来源（当前 {len(a.get('refs') or [])}）")
    return a


def render_article(a, date=None):
    """渲染并返回 (meta, page_html, md, page_title)。不写库。"""
    date = date or a.get("date") or store.latest_date() or "2026-12-23"
    cards = store.cards(date)
    total = max(len(cards) + (0 if any(c["slug"] == a.get("slug") for c in cards) else 1), 1)
    a = _norm_article(a, date, total)

    # 同日同系列 prev/next（存在则复用，否则自身）
    same = [c for c in cards if c.get("kind") == a["kind"] and c["slug"] != a["slug"]]
    same.append({"slug": a["slug"], "short": a["short"], "seq": a["seq"]})
    same.sort(key=lambda c: (c.get("seq") or 0, c["slug"]))
    idx = [c["slug"] for c in same].index(a["slug"])
    prev_a = same[idx - 1] if idx > 0 else same[-1]
    next_a = same[idx + 1] if idx < len(same) - 1 else same[0]

    day_pad, date_cn, date_dot = store.day_parts(date)
    ri.DAYS[date] = (day_pad, date_cn, date_dot)
    ri.TOTAL = total
    tpl = open(TEMPLATE_PATH, encoding="utf-8").read()
    h, md = ri.render_one(a, tpl, date, prev_a, next_a, None)

    meta = {
        "slug": a["slug"], "seq": a["seq"], "kind": a["kind"], "source": a.get("source", ""),
        "domain": a.get("domain", ""), "theme": a.get("theme", ""), "title": a["title"],
        "short": a["short"], "subtitle": a["subtitle"], "lead": a.get("lead", ""),
        "core": a.get("core", ""), "read": a.get("read", 9), "tags": a.get("tags", []),
        "src_url": a.get("src_url", ""), "src_title": a.get("src_title", ""),
        "file": f"articles/{date}/{a['slug']}.html", "date": date,
    }
    page_title = f"{a['seq']:02d} · {a['title']} · 最近发展区 ZPD·DAILY 第 {day_pad} 天"
    return meta, h, md, page_title

"""Shared HTML chrome, escaping, typography helpers, and waterfall card rendering."""
from __future__ import annotations

import html
import re
from typing import Any

from zpd import config

PALETTE_S36 = {
    "时间与宇宙": "g1",
    "生命与自我": "g5",
    "文化与思维": "g3",
    "文明与未来": "g2",
    "心灵与关系": "g4",
    "思想与方法": "g6",
}
RATIOS = ["r-34", "r-45", "r-11"]
CN_NUM = {
    1: "一", 2: "二", 3: "三", 4: "四", 5: "五", 6: "六",
    7: "七", 8: "八", 9: "九", 10: "十", 11: "十一", 12: "十二",
}

THEME_LINK_TAG = '<link rel="stylesheet" href="/assets/theme.css">'


def esc(text: Any) -> str:
    return html.escape(str(text or ""), quote=True)


def clean_title(text: str) -> str:
    return re.sub(r"\s+", "", text or "")


def hsum(text: str) -> int:
    return sum(ord(ch) for ch in text)


def num_cn(n: int) -> str:
    if n <= 0:
        return "零"
    if n < 13:
        return CN_NUM[n]
    if n < 20:
        return "十" + CN_NUM.get(n - 10, str(n))
    if n < 100:
        a, r = divmod(n, 10)
        return CN_NUM[a] + "十" + (CN_NUM[r] if r else "")
    return str(n)


def inject_theme_css(html_text: str) -> str:
    """Inject /assets/theme.css into pre-rendered/static HTML pages if missing."""
    if not html_text or "/assets/theme.css" in html_text:
        return html_text
    if "</head>" in html_text:
        return html_text.replace("</head>", f"{THEME_LINK_TAG}\n</head>", 1)
    return html_text


def render_head(
    title: str,
    day: str,
    dot: str,
    description: str = "ZPD·DAILY · 19 世纪俄国文学深读：8 位作家、16 部作品单篇拆解 + 4 篇横向专题，每篇配人物关系思维导图。",
    prefix: str = "",
    active: str = "today",
) -> str:
    cls_today = ' class="active"' if active == "today" else ""
    cls_archive = ' class="active"' if active == "archive" else ""
    cls_about = ' class="active"' if active == "about" else ""
    cls_prompt = ' class="active"' if active == "prompt" else ""
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#121613">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<link rel="stylesheet" href="{prefix}assets/style.css">
{THEME_LINK_TAG}
</head>
<body>
<div class="progress" id="progress"></div>

<header class="topbar">
  <div class="wrap topbar-inner">
    <a class="brand" href="{prefix}index.html"><b>最近发展区</b><span>ZPD·DAILY</span></a>
    <nav class="nav" aria-label="主导航">
      <a href="{prefix}index.html"{cls_today}>今日</a>
      <a href="{prefix}index.html#lit">俄国文学</a>
      <a href="{prefix}archive.html"{cls_archive}>往期归档</a>
      <a href="{prefix}about.html"{cls_about}>怎么读</a>
      <a href="{prefix}prompt.html"{cls_prompt}>编辑规则</a>
      <a href="/admin">管理后台</a>
      <a class="ext" href="{prefix}bookwall.html">书墙</a>
    </nav>
    <span class="daypill">DAY {esc(day)} · {esc(dot)}</span>
  </div>
</header>
<main class="wrap">
"""


def render_foot(day: str, iso: str, prefix: str = "") -> str:
    return f"""
<footer class="site-footer">
  <div class="wrap foot-grid">
    <div>
      <div class="foot-brand">{esc(config.SITE_NAME)}</div>
      <p>19 世纪俄国文学深读：8 位作家、16 部作品单篇拆解 + 4 篇横向专题。先核史实，再讲故事，不写鸡汤。</p>
    </div>
    <div>
      <p><a href="{prefix}index.html">今日</a> · <a href="{prefix}archive.html">往期归档</a> · <a href="{prefix}about.html">怎么读</a> · <a href="{prefix}prompt.html">编辑规则</a> · <a href="/admin">管理后台</a> · <a href="{prefix}bookwall.html">书墙</a></p>
      <p>第 {esc(day)} 天 · {esc(iso)} · <a href="{config.GITHUB_REPO_URL}" target="_blank" rel="noopener">GitHub 仓库</a></p>
    </div>
  </div>
</footer>
<script src="{prefix}assets/app.js"></script>
</body>
</html>
"""


def note_card_html(card: dict[str, Any]) -> str:
    """Render a waterfall card for the homepage feed."""
    kind = card.get("kind") or "jd"
    slug = card["slug"]
    is_jd = kind == "jd"
    is36 = kind == "s36"
    is_lit = kind == "lit"
    is_bw = kind == "bookwall"
    if is_jd or is_lit or is_bw:
        g = PALETTE_S36.get(card.get("domain", ""), f"g{hsum(slug) % 8 + 1}")
    else:
        g = PALETTE_S36.get(card.get("domain", ""), "g7") if is36 else f"g{hsum(slug) % 8 + 1}"
    ratio = RATIOS[hsum(slug) % 3]
    theme = (card.get("theme") or "").strip()
    title_raw = card.get("title") or slug
    glyph = title_raw[:1] if (is_jd or is_lit or is_bw) else (theme[:1] or (card.get("domain") or "?")[:1])
    title = clean_title(title_raw)
    if is_bw:
        series = "书墙 · 精读"
        who = esc(card.get("author") or "") + (f"《{esc(card.get('work') or '')}》" if card.get("work") else "")
        bottom = "书墙精读"
    elif is_lit:
        series = "俄国文学 · 深读"
        who = esc(card.get("author") or "") + (f"《{esc(card.get('work') or '')}》" if card.get("work") else "")
        bottom = "作品拆解" if (card.get("subtype") or "work") == "work" else "横向专题"
    elif is_jd:
        series = "每日精读"
        who = esc(card.get("source") or "")
        bottom = "原文精读"
    elif is36:
        series = "系列一 · 六问"
        who = "每日六问 · " + esc(card.get("domain") or "")
        bottom = "3 题自测"
    else:
        series = esc(card.get("source") or "RSS")
        who = esc(card.get("source") or "")
        bottom = "3 题自测"
    domain = esc(card.get("domain") or "")
    tags = "".join(f"<span>#{esc(t)}</span>" for t in (card.get("tags") or [])[:3])
    desc = esc(card.get("subtitle") or card.get("lead") or "")
    seq = int(card.get("seq") or 0)
    return f"""    <a class="note" data-kind="{esc(kind)}" data-seq="{seq:02d}" href="{esc(card['file'])}">
      <div class="note-cover {g} {ratio}">
        <div class="cov-top"><span class="cov-series">{series}</span><span class="cov-no">NO.{seq:02d}</span></div>
        <div class="cov-mid"><div class="cov-title">{esc(title)}</div></div>
        <div class="cov-bot"><span>{domain}</span><span>{bottom}</span></div>
        <span class="cov-glyph" aria-hidden="true">{esc(glyph)}</span>
      </div>
      <div class="note-body">
        <h3 class="note-title">{esc(title_raw)}</h3>
        <p class="note-desc">{desc}</p>
        <div class="note-tags">{tags}</div>
        <div class="note-foot"><span class="ava {g}">{esc(glyph)}</span><span class="who">{who}</span><span class="mins">约 {card.get('read', 6)} 分钟</span></div>
      </div>
    </a>"""

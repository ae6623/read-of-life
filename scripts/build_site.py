#!/usr/bin/env python3
"""生成当日首页 index.html 与 archive.html（两大系列：系列一 36 问 · 系列二 RSS 18 源）。

用法：python3 scripts/build_site.py 2026-12-23
依赖：data/issues/<date>/_rendered.json + articles/<date>/s36-01..05.html（旧篇卡片信息抽取）
"""
import glob
import html
import json
import os
import re
import sys

from bs4 import BeautifulSoup

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOMAIN_ORDER = ["时间与宇宙", "生命与自我", "文化与思维", "文明与未来", "心灵与关系", "思想与方法"]
RSS_DOMAIN_ORDER = ["全域母站", "时间与宇宙", "生命与自我", "文化与思维", "文明与未来", "心灵与关系", "思想与方法"]
CAT_LABEL = {
    "全域母站": "全域母站 · 四本母刊", "时间与宇宙": "时间与宇宙", "生命与自我": "生命与自我",
    "文化与思维": "文化与思维", "文明与未来": "文明与未来", "心灵与关系": "心灵与关系", "思想与方法": "思想与方法",
}
DATE_CN = {"2026-12-23": "2026 年 12 月 23 日"}
DATE_DOT = {"2026-12-23": "2026.12.23"}

HEAD = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#121613">
<title>{title}</title>
<meta name="description" content="ZPD·DAILY：每天从六板块对应的人类长文里挑 3–6 篇，读完原文再写中文精读。宁缺毋滥。">
<link rel="stylesheet" href="assets/style.css">
</head>
<body>
<div class="progress" id="progress"></div>

<header class="topbar">
  <div class="wrap topbar-inner">
    <a class="brand" href="index.html"><b>最近发展区</b><span>ZPD·DAILY</span></a>
    <nav class="nav" aria-label="主导航">
      <a href="index.html" class="active">今日</a>
      <a href="index.html#jd">精读</a>
      <a href="archive.html">往期归档</a>
      <a href="about.html">怎么读</a>
      <a href="prompt.html">编辑规则</a>
      <a class="ext" href="https://luoyu-a.app.workbuddy.host/?sharecode=HQUSE3JWOA" target="_blank" rel="noopener">A队监控 ↗</a>
    </nav>
    <span class="daypill">DAY {day} · {dot}</span>
  </div>
</header>
<main class="wrap">
"""

FOOT = """
<footer class="site-footer">
  <div class="wrap foot-grid">
    <div>
      <div class="foot-brand">最近发展区 · ZPD·DAILY</div>
      <p>每天 3–6 篇人类长文精读，宁缺毋滥。读完原文全文再写中文笔记：原文直链、原文引句、这篇的盲区，和一个留给你的问题。</p>
    </div>
    <div>
      <p><a href="index.html">今日</a> · <a href="archive.html">往期归档</a> · <a href="about.html">学习方法</a> · <a href="prompt.html">提示词</a> · <a href="https://luoyu-a.app.workbuddy.host/?sharecode=HQUSE3JWOA" target="_blank" rel="noopener">A队监控</a></p>
      <p>第 {day} 天 · {iso} · <a href="https://github.com/ae6623/read-of-life" target="_blank" rel="noopener">GitHub 仓库</a></p>
    </div>
  </div>
</footer>
<script src="assets/app.js"></script>
</body>
</html>
"""


def esc(s):
    return html.escape(s, quote=True)


def load_cards(date):
    meta = json.load(open(os.path.join(ROOT, "data/issues", date, "_rendered.json"), encoding="utf-8"))
    log = json.load(open(os.path.join(ROOT, "data/learning-log.json"), encoding="utf-8"))
    s36map = {t["slot"]: t for t in log.get("topics", []) if t.get("series") == "s36" and t.get("date") == date}
    cards = []
    for m in meta:
        cards.append(dict(m))
    # 旧 5 篇（s36-01..05）从 HTML 抽卡片信息
    for i in range(1, 6):
        slug = f"s36-{i:02d}"
        p = os.path.join(ROOT, "articles", date, slug + ".html")
        if not os.path.exists(p):
            continue
        soup = BeautifulSoup(open(p, encoding="utf-8").read(), "html.parser")
        sub = soup.find("meta", attrs={"name": "description"})
        kb = soup.select_one(".keybox p")
        core = kb.get_text(" ", strip=True) if kb else ""
        mt = soup.select_one(".meta-row")
        title = soup.select_one("h1").get_text(" ", strip=True)
        theme = ""
        for sp in (mt.find_all("span") if mt else []):
            t = sp.get_text(strip=True)
            if t.startswith("主题"):
                theme = t.replace("主题 · ", "")
        tk = s36map.get(i, {})
        cards.append({"slug": slug, "seq": i, "kind": "s36", "source": "", "domain": tk.get("domain") or theme.split("·")[0].strip() or "时间与宇宙",
                      "theme": theme, "title": title, "short": title[:18],
                      "subtitle": sub["content"] if sub else "", "read": 10, "tags": [],
                      "core": core, "file": f"articles/{date}/{slug}.html", "src_url": "", "src_title": "",
                      "domain_zh": theme})
    cards.sort(key=lambda c: c["seq"])
    return cards


PALETTE_S36 = {
    "时间与宇宙": "g1", "生命与自我": "g5", "文化与思维": "g3",
    "文明与未来": "g2", "心灵与关系": "g4", "思想与方法": "g6",
}
RATIOS = ["r-34", "r-45", "r-11"]


def hsum(s):
    return sum(ord(ch) for ch in s)


def clean_title(t):
    return re.sub(r"\s+", "", t or "")


def note_html(c):
    kind = c.get("kind")
    slug = c["slug"]
    is_jd = kind == "jd"
    is36 = kind == "s36"
    if is_jd:
        g = PALETTE_S36.get(c.get("domain", ""), "g%d" % (hsum(slug) % 8 + 1))
    else:
        g = PALETTE_S36.get(c.get("domain", ""), "g7") if is36 else "g%d" % (hsum(slug) % 8 + 1)
    r = RATIOS[hsum(slug) % 3]
    theme = (c.get("theme") or "").strip()
    glyph = (c["title"][:1] if is_jd else (theme[:1] or (c.get("domain") or "?")[:1]))
    title = clean_title(c["title"])
    if is_jd:
        series = "每日精读"
        who = esc(c.get("source") or "")
        bottom = "原文精读"
    elif is36:
        series = "系列一 · 六问"
        who = "每日六问 · " + esc(c.get("domain") or "")
        bottom = "3 题自测"
    else:
        series = esc(c.get("source") or "RSS")
        who = esc(c.get("source") or "")
        bottom = "3 题自测"
    domain = esc(c.get("domain") or "")
    tags = "".join(f"<span>#{esc(t)}</span>" for t in (c.get("tags") or [])[:3])
    desc = esc(c.get("subtitle") or c.get("lead") or "")
    return f'''    <a class="note" data-kind="{kind}" data-seq="{c["seq"]:02d}" href="{c["file"]}">
      <div class="note-cover {g} {r}">
        <div class="cov-top"><span class="cov-series">{series}</span><span class="cov-no">NO.{c["seq"]:02d}</span></div>
        <div class="cov-mid"><div class="cov-title">{esc(title)}</div></div>
        <div class="cov-bot"><span>{domain}</span><span>{bottom}</span></div>
        <span class="cov-glyph" aria-hidden="true">{esc(glyph)}</span>
      </div>
      <div class="note-body">
        <h3 class="note-title">{esc(c["title"])}</h3>
        <p class="note-desc">{desc}</p>
        <div class="note-tags">{tags}</div>
        <div class="note-foot"><span class="ava {g}">{esc(glyph)}</span><span class="who">{who}</span><span class="mins">约 {c.get("read", 6)} 分钟</span></div>
      </div>
    </a>'''


CN_NUM = {1:"一",2:"二",3:"三",4:"四",5:"五",6:"六",7:"七",8:"八",9:"九",10:"十",11:"十一",12:"十二"}


def num_cn(n):
    if n < 13: return CN_NUM[n]
    if n < 20: return "十" + CN_NUM.get(n - 10, str(n))
    if n < 100:
        a, r = divmod(n, 10)
        return CN_NUM[a] + "十" + (CN_NUM[r] if r else "")
    return str(n)


def period(date):
    log = json.load(open(os.path.join(ROOT, "data/learning-log.json"), encoding="utf-8"))
    return f"{log.get('day_count', 1):03d}"


def build_index(date):
    cards = load_cards(date)
    day = period(date)
    N = len(cards)
    dot = DATE_DOT.get(date, date)
    cn = DATE_CN.get(date, date)
    s36 = [c for c in cards if c["kind"] == "s36"]
    rss = [c for c in cards if c["kind"] == "rss"]

    cnn = num_cn(N)
    out = [HEAD.format(title=f"今日 · {N} 篇 · 最近发展区 ZPD·DAILY 第 {day} 天", day=day, dot=dot)]
    out.append(f'''
  <section class="feed-head">
    <div class="kicker">ZPD·DAILY — 第 {day} 天 · {cn} · 两个系列 · {N} 篇</div>
    <h1>一天，<span class="accent">{cnn}次</span>把世界看清楚</h1>
    <p class="subtitle">系列一「每日六问」：六个板块、36 个根本问题，每天六问各一篇。系列二「每日十八源」：18 个 RSS 信源，每个订阅每天一篇。每篇只回答一个问题，都落回「那么，怎么活」。</p>
    <div class="feed-pills">
      <span><b>第 {day} 天</b> · {dot}</span>
      <span>系列一 · <b>{len(s36)}</b> 篇</span>
      <span>系列二 · <b>{len(rss)}</b> 篇</span>
      <span>合计 <b>{N}</b> 篇</span>
      <span>今日可达 · 每篇只往前半步</span>
      <span>每篇 <b>3</b> 道自测题 · 4–12 条可核实来源</span>
    </div>
  </section>

  <div class="channelbar" role="tablist" aria-label="频道">
    <button type="button" class="chip on" data-filter="all">全部 <em>{N}</em></button>
    <button type="button" class="chip" data-filter="s36">系列一 · 每日六问 <em>{len(s36)}</em></button>
    <button type="button" class="chip" data-filter="rss">系列二 · 每日十八源 <em>{len(rss)}</em></button>
  </div>
  <span class="anchor" id="s36"></span><span class="anchor" id="rss"></span>
  <div class="waterfall" id="feed">
''')
    out += [note_html(c) for c in cards]
    out.append("  </div>\n")
    out.append(f'''
  <div class="daily-note">
    <h3>今天怎么读</h3>
    <p><b>系列一 · 每日六问</b>：来自六个板块的 36 个根本问题，每天 6 篇、每板块各 1 篇（今天 {len(s36)} 篇，含前一日版 5 篇 + 补足的心灵与关系 / 思想与方法 2 篇）。<b>系列二 · 每日十八源</b>：Aeon、Nautilus、Quanta、Psyche、Noema 等 18 个 RSS 订阅，每个信源每天从最新文章中生长出 1 篇，标题下标注信源原文链接。</p>
    <p>规则与选题池见 <a href="prompt.html">提示词页</a>，方法见 <a href="about.html">学习方法</a>，往日见 <a href="archive.html">往期归档</a>，全部文件在 <a href="https://github.com/ae6623/read-of-life" target="_blank" rel="noopener">GitHub</a>。</p>
  </div>
</main>
<script src="assets/feed.js"></script>
''')
    out.append(FOOT.format(day=day, iso=date, N=N))
    open(os.path.join(ROOT, "index.html"), "w", encoding="utf-8").write("\n".join(out))


def build_archive(date):
    cards = load_cards(date)
    day = period(date)
    N = len(cards)
    n36 = sum(1 for c in cards if c["kind"] == "s36")
    nrss = N - n36
    dot = DATE_DOT.get(date, date)
    rows = []
    for c in cards:
        kind = "系列一 · 六问" if c["kind"] == "s36" else f'系列二 · {c.get("source","RSS")}'
        tags = "".join(f"<span>{esc(t)}</span>" for t in (c.get("tags") or [])[:4])
        rows.append(f'''    <li class="entry">
      <div class="d">{c["seq"]:02d} / {N}<small>{esc(kind)}</small></div>
      <div>
        <h3><a href="{c["file"]}">{esc(c["title"])}</a></h3>
        <p>{esc(c["subtitle"])}</p>
        <div class="entry-tags">{tags}</div>
      </div>
      <a class="go" href="{c["file"]}">阅读 →</a>
    </li>''')
    body = HEAD.format(title=f"往期归档 · 最近发展区 ZPD·DAILY", day=day, dot=dot) + f'''
  <section class="masthead">
    <div>
      <div class="kicker">ARCHIVE — 每天 {N} 篇 · 两个系列</div>
      <h1>往期<span class="accent">归档</span></h1>
      <p class="subtitle">按天分组：每天先「系列一 · 每日六问」（36 个根本问题），再「系列二 · 每日十八源」（18 个 RSS 信源各一篇）。</p>
      <div class="meta-row"><span id="archiveCount">共 1 天 · {N} 篇</span><span>最新：{dot}</span></div>
    </div>
  </section>
  <div class="series-head"><span class="series-no">{dot}</span><h2>第 {day} 天 · 两个系列 {N} 篇</h2><span class="series-note">系列一 {n36} 篇 · 系列二 {nrss} 篇</span></div>
  <ol class="entries" id="entries">
''' + "\n".join(rows) + '''
  </ol>
  <p class="empty-note">下一次更新：明天 08:50，系列一抽 6 个板块各 1 篇，系列二 18 个信源各 1 篇（共 24 篇，自动避开已用信源条目）。</p>
</main>
''' + FOOT.format(day=day, iso=date, N=N)
    open(os.path.join(ROOT, "archive.html"), "w", encoding="utf-8").write(body)


if __name__ == "__main__":
    date = sys.argv[1] if len(sys.argv) > 1 else "2026-12-23"
    build_index(date)
    build_archive(date)
    print("built index + archive for", date)

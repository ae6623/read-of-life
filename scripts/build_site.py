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
<meta name="description" content="ZPD·DAILY：每天两个系列——系列一「每日六问」六个板块 36 个根本问题；系列二「每日十八源」18 个 RSS 信源各一篇。">
<link rel="stylesheet" href="assets/style.css">
</head>
<body>
<div class="progress" id="progress"></div>

<header class="topbar">
  <div class="wrap topbar-inner">
    <a class="brand" href="index.html"><b>最近发展区</b><span>ZPD·DAILY</span></a>
    <nav class="nav" aria-label="主导航">
      <a href="index.html" class="active">今日</a>
      <a href="index.html#s36">36问</a>
      <a href="index.html#rss">RSS 18源</a>
      <a href="archive.html">往期归档</a>
      <a href="about.html">学习方法</a>
      <a href="prompt.html">提示词</a>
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
      <p>两个系列、每天 {N} 篇：系列一「每日六问」沿着 36 个根本问题各走半步；系列二「每日十八源」给 18 个 RSS 信源各写一篇。不写公式，不写代码，每篇落回「那么，怎么活」。</p>
    </div>
    <div>
      <p><a href="index.html">今日</a> · <a href="archive.html">往期归档</a> · <a href="about.html">学习方法</a> · <a href="prompt.html">提示词</a></p>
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


def card_html(c):
    tags = "".join(f"<span>{esc(t)}</span>" for t in (c.get("tags") or [])[:4])
    tag = c.get("source") or (c.get("domain") or "")
    return f'''    <a class="piece" href="{c["file"]}">
      <div class="piece-top"><span class="piece-no">{c["seq"]:02d}</span><span class="piece-tag">{esc(tag)}</span></div>
      <h2>{esc(c["title"])}</h2>
      <p class="p-question">{esc(c["subtitle"])}</p>
      <p class="p-core">{esc(c.get("core") or c.get("theme") or "")}</p>
      <div class="piece-foot"><div class="piece-tags">{tags}</div><span class="piece-read">约 {c.get("read", 9)} 分钟 · 阅读 →</span></div>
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
  <section class="masthead">
    <div>
      <div class="kicker">ZPD·DAILY — 第 {day} 天 · {cn} · 两个系列 · {N} 篇</div>
      <h1>一天，<span class="accent">{cnn}次</span><br>把世界看清楚</h1>
      <p class="subtitle">系列一「每日六问」：六个板块、36 个根本问题，每天六问各一篇。系列二「每日十八源」：18 个 RSS 信源，每个订阅每天一篇。每篇只回答一个问题，都落回「那么，怎么活」。</p>
      <div class="meta-row">
        <span>第 {day} 天</span><span>{cn}</span>
        <span>系列一 · {len(s36)} 篇</span><span>系列二 · {len(rss)} 篇</span><span>合计 {N} 篇</span>
      </div>
    </div>
    <aside class="zpd-card" aria-label="今日在最近发展区中的位置">
      <div class="zpd-head"><span class="mono">今日坐标 · ZONE</span><span class="badge">ZPD · L2</span></div>
      <div class="zpd-track">
        <div class="zpd-seg"><span>已掌握</span><b>日常经验里的常识与直觉</b></div>
        <div class="zpd-seg now"><span>今日可达</span><b>每个根本问题、每条信源文章，都只往前半步</b></div>
        <div class="zpd-seg future"><span>暂不要求</span><b>专业推导与学术争论的完整谱系</b></div>
      </div>
      <p class="zpd-note">今天怎么读：先挑一个板块或一个信源；每篇都配 3 道具体可答的自测题与 4–12 条可核实来源。</p>
    </aside>
  </section>

  <div class="series-head" id="s36">
    <span class="series-no">SERIES 01</span>
    <h2>系列一 · 每日六问（36 个根本问题）</h2>
    <span class="series-note">六个板块轮流 · 今天覆盖六板块（共 {len(s36)} 篇）</span>
  </div>''')
    for dom in DOMAIN_ORDER:
        group = [c for c in s36 if c["domain"] == dom]
        if not group:
            continue
        out.append(f'\n  <div class="subgroup-head"><h3>{esc(dom)}</h3><span>{len(group)} 篇</span></div>\n  <div class="issue-grid">')
        out += [card_html(c) for c in group]
        out.append("  </div>")

    out.append(f'''
  <div class="series-head" id="rss">
    <span class="series-no">SERIES 02</span>
    <h2>系列二 · 每日十八源（RSS 精选）</h2>
    <span class="series-note">18 个订阅 · 每个信源每天 1 篇 · 由当日 RSS 文章生长出来</span>
  </div>''')
    for dom in RSS_DOMAIN_ORDER:
        group = [c for c in rss if c["domain"] == dom]
        if not group:
            continue
        out.append(f'\n  <div class="subgroup-head"><h3>{esc(CAT_LABEL[dom])}</h3><span>{len(group)} 篇</span></div>\n  <div class="issue-grid">')
        out += [card_html(c) for c in group]
        out.append("  </div>")

    out.append('''
  <div class="daily-note">
    <h3>今天怎么读</h3>
    <p><b>系列一 · 每日六问</b>：来自六个板块的 36 个根本问题，每天 6 篇、每板块各 1 篇（今天 7 篇，含前一日版 5 篇 + 补足的心灵与关系 / 思想与方法 2 篇）。<b>系列二 · 每日十八源</b>：Aeon、Nautilus、Quanta、Psyche、Noema 等 18 个 RSS 订阅，每个信源每天从最新文章中生长出 1 篇，标题下标注信源原文链接。</p>
    <p>规则与选题池见 <a href="prompt.html">提示词页</a>，方法见 <a href="about.html">学习方法</a>，往日见 <a href="archive.html">往期归档</a>，全部文件在 <a href="https://github.com/ae6623/read-of-life" target="_blank" rel="noopener">GitHub</a>。</p>
  </div>
</main>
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
  <p class="empty-note">下一次更新：明天 10:00，系列一抽 6 个板块各 1 篇，系列二 18 个信源各 1 篇（共 24 篇，自动避开已用信源条目）。</p>
</main>
''' + FOOT.format(day=day, iso=date, N=N)
    open(os.path.join(ROOT, "archive.html"), "w", encoding="utf-8").write(body)


if __name__ == "__main__":
    date = sys.argv[1] if len(sys.argv) > 1 else "2026-12-23"
    build_index(date)
    build_archive(date)
    print("built index + archive for", date)

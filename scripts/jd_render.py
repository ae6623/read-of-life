#!/usr/bin/env python3
"""每日精读（kind=jd）渲染：人类长文 → 中文精读页 HTML + Markdown。

输入 JSON 字段：
  kind:"jd", slug, seq, source, src_url, src_title, author?, pub_date?,
  domain(六板块之一), title, subtitle(核心刺点，≤40字), read,
  secs: 3 节（01 切入点 / 02 论证骨架 / 03 最值得画线的三句话），
        每节 blocks: {"p": "..."} | {"h3": "..."} | {"quote": {"en","zh","why"}}（全篇恰 3 个 quote）
  blindspot: 这篇长文的盲区（1–2 段）
  question: 留给你的一个问题（≤80字）
  refs?: [[说明, url, 类型]]（可省；原文自动列第一条）
  tags: []
"""
import html
import json
import os
import re

import store

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOTAL_JD = 3


def esc(t):
    return html.escape(str(t or ""), quote=True)


def inline(t):
    t = html.escape(str(t or ""), quote=False)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"「编者注：(.+?)」", r'<span class="jd-ednote">编者注：\1</span>', t)
    return t


def count_quotes(secs):
    n = 0
    for s in secs or []:
        for b in s.get("blocks") or []:
            if isinstance(b, dict) and "quote" in b:
                n += 1
    return n


def count_quotes_blocks(blocks):
    return sum(1 for b in (blocks or []) if isinstance(b, dict) and "quote" in b)


def validate(a):
    errs = []
    if a.get("kind") != "jd":
        errs.append("kind 需为 jd")
    for k in ("slug", "title", "subtitle", "source", "src_url", "domain", "claim"):
        if not str(a.get(k) or "").strip():
            errs.append(f"缺少字段 {k}")
    blocks = None
    if a.get("form") == "prose":
        prose = a.get("prose")
        if not isinstance(prose, list) or len(prose) < 4:
            errs.append("prose 至少 4 个段落/引文块")
        else:
            blocks = prose
    else:
        if not str(a.get("blindspot") or "").strip() or not str(a.get("question") or "").strip():
            errs.append("缺少字段 blindspot / question")
        secs = a.get("secs")
        if not isinstance(secs, list) or len(secs) < 3:
            errs.append("secs 至少 3 节")
        blocks = [b for s in secs for b in (s.get("blocks") or [])]
    nq = count_quotes_blocks(blocks)
    if nq != 3:
        errs.append(f"原文引句需恰好 3 处（当前 {nq}）")
    if str(a.get("src_url") or "").strip() and not str(a.get("src_url")).startswith("http"):
        errs.append("src_url 需为链接")
    return errs


def body_html(secs):
    out = []
    for i, s in enumerate(secs, 1):
        out.append(f'<h2 id="s{i}"><span class="no">{s.get("no") or f"{i:02d}"}</span>{inline(s.get("t"))}</h2>')
        for b in s.get("blocks") or []:
            if "p" in b:
                out.append(f"<p>{inline(b['p'])}</p>")
            elif "h3" in b:
                out.append(f"<h3>{inline(b['h3'])}</h3>")
            elif "li" in b:
                items = b["li"] if isinstance(b["li"], list) else [b["li"]]
                out.append('<ul class="jd-list">' + "".join(f"<li>{inline(x)}</li>" for x in items) + "</ul>")
            elif "quote" in b:
                q = b["quote"] or {}
                en = f'<p class="jd-quote-en">“{esc(q.get("en"))}”</p>' if q.get("en") else ""
                zh = f'<p class="jd-quote-zh">{inline(q.get("zh"))}</p>' if q.get("zh") else ""
                why = f'<p class="jd-quote-why">{inline(q.get("why"))}</p>' if q.get("why") else ""
                out.append(f'<blockquote class="jd-quote">{en}{zh}{why}</blockquote>')
            elif "note" in b:
                out.append(f'<p class="jd-ednote-wrap">「编者注：{inline(b["note"])}」</p>')
    return "\n      ".join(out)


def body_md(secs):
    out = []
    for i, s in enumerate(secs, 1):
        out.append(f'## {s.get("no") or f"{i:02d}"} {s.get("t")}')
        out.append("")
        for b in s.get("blocks") or []:
            if "p" in b:
                out.append(b["p"]); out.append("")
            elif "h3" in b:
                out.append("### " + b["h3"]); out.append("")
            elif "li" in b:
                items = b["li"] if isinstance(b["li"], list) else [b["li"]]
                out.extend(f"- {x}" for x in items); out.append("")
            elif "quote" in b:
                q = b["quote"] or {}
                if q.get("en"):
                    out.append(f'> {q["en"]}')
                    out.append(">")
                if q.get("zh"):
                    out.append(f'> {q["zh"]}')
                    out.append(">")
                if q.get("why"):
                    out.append(f'> {q["why"]}')
                out.append("")
            elif "note" in b:
                out.append(f'「编者注：{b["note"]}」'); out.append("")
    return "\n".join(out)




def blocks_html(blocks):
    out = []
    for b in blocks or []:
        if "p" in b:
            out.append(f"<p>{inline(b['p'])}</p>")
        elif "h3" in b:
            out.append(f"<h3>{inline(b['h3'])}</h3>")
        elif "li" in b:
            items = b["li"] if isinstance(b["li"], list) else [b["li"]]
            out.append('<ul class="jd-list">' + "".join(f"<li>{inline(x)}</li>" for x in items) + "</ul>")
        elif "quote" in b:
            q = b["quote"] or {}
            en = f'<p class="jd-quote-en">“{esc(q.get("en"))}”</p>' if q.get("en") else ""
            zh = f'<p class="jd-quote-zh">{inline(q.get("zh"))}</p>' if q.get("zh") else ""
            why = f'<p class="jd-quote-why">{inline(q.get("why"))}</p>' if q.get("why") else ""
            out.append(f'<blockquote class="jd-quote">{en}{zh}{why}</blockquote>')
        elif "note" in b:
            out.append(f'<p class="jd-ednote-wrap">「编者注：{inline(b["note"])}」</p>')
    return "\n      ".join(out)


def blocks_md(blocks):
    out = []
    for b in blocks or []:
        if "p" in b:
            out.append(b["p"]); out.append("")
        elif "h3" in b:
            out.append("### " + b["h3"]); out.append("")
        elif "li" in b:
            items = b["li"] if isinstance(b["li"], list) else [b["li"]]
            out.extend(f"- {x}" for x in items); out.append("")
        elif "quote" in b:
            q = b["quote"] or {}
            if q.get("en"):
                out.append(f'> {q["en"]}'); out.append(">")
            if q.get("zh"):
                out.append(f'> {q["zh"]}'); out.append(">")
            if q.get("why"):
                out.append(f'> {q["why"]}')
            out.append("")
        elif "note" in b:
            out.append(f'「编者注：{b["note"]}」'); out.append("")
    return "\n".join(out)


def render_article(a, date=None):
    errs = validate(a)
    if errs:
        raise ValueError("；".join(errs))
    date = date or a.get("date") or store.latest_date() or "2026-12-25"
    day_pad, date_cn, date_dot = store.day_parts(date)
    slug = a["slug"]
    seq = int(a.get("seq") or 1)
    cards = [c for c in store.cards(date) if c.get("kind") == "jd" and c.get("slug") != slug]
    total = len(cards) + 1
    seq = a.get("seq") or total
    prev_c = next((c for c in cards if c.get("seq") == seq - 1), None)
    next_c = next((c for c in cards if c.get("seq") == seq + 1), None)
    tags = a.get("tags") or []
    refs = list(a.get("refs") or [])
    if not any(str(r[1]).rstrip("/") == str(a["src_url"]).rstrip("/") for r in refs if len(r) > 1):
        refs.insert(0, [f"原文：{a.get('author') or ''}《{a.get('src_title') or a['title']}》".strip("《》"), a["src_url"], "原始长文"])
    read_min = int(a.get("read") or 6)
    author = a.get("author") or ""
    pub = a.get("pub_date") or ""
    meta_line = " · ".join([x for x in [author, a.get("source"), pub] if x])

    page_title = f"{seq:02d} · {a['title']} · 最近发展区 ZPD·DAILY 第 {day_pad} 天"
    prev_html = (f'<a href="{esc(prev_c["slug"])}.html">← 上一篇 · {esc(prev_c.get("title"))}</a>' if prev_c else "<span></span>")
    next_html = (f'<a href="{esc(next_c["slug"])}.html">下一篇 · {esc(next_c.get("title"))} →</a>' if next_c else "<span></span>")

    is_prose = a.get("form") == "prose"
    editor_note_html = (f'<div class="jd-ednote-box"><span>编辑导读</span><p>{inline(a["editor_note"])}</p></div>'
                        if a.get("editor_note") else "")
    if is_prose:
        quotes_html = blocks_html(a["prose"])
        body_section = f'<div class="jd-body jd-prose">\n      {quotes_html}\n    </div>'
        lead_block = ""
    else:
        quotes_html = body_html(a["secs"])
        body_section = f"""<div class="jd-body">
      {quotes_html}
      <h2 id="s4"><span class="no">04</span>这篇长文的盲区</h2>
      <p>{inline(a['blindspot'])}</p>
      <h2 id="s5"><span class="no">05</span>留给你的一个问题</h2>
      <div class="jd-question">{inline(a['question'])}</div>
    </div>"""
        lead_block = f'<p class="lead">{inline(a.get("lead") or "")}</p>'

    refs_html = "".join(
        f'<li>{inline(r[0])} <a href="{esc(r[1])}" target="_blank" rel="noopener">{esc(r[1])}</a>'
        f'<span class="src-type">{esc(r[2] if len(r) > 2 else "")}</span></li>' for r in refs)

    page = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#121613">
<title>{esc(page_title)}</title>
<meta name="description" content="{esc(a['subtitle'])}">
<link rel="stylesheet" href="../../assets/style.css">
</head>
<body>
<div class="progress" id="progress"></div>

<header class="topbar">
  <div class="wrap topbar-inner">
    <a class="brand" href="../../index.html"><b>最近发展区</b><span>ZPD·DAILY</span></a>
    <nav class="nav" aria-label="主导航">
      <a href="../../index.html" class="active">今日</a>
      <a href="../../index.html#jd">精读</a>
      <a href="../../archive.html">往期归档</a>
      <a href="../../about.html">怎么读</a>
      <a href="../../prompt.html">编辑规则</a>
      <a class="ext" href="https://luoyu-a.app.workbuddy.host/?sharecode=HQUSE3JWOA" target="_blank" rel="noopener">A队监控 ↗</a>
    </nav>
    <span class="daypill">DAY {day_pad} · {date_dot}</span>
  </div>
</header>

<main class="wrap">
  <article class="jd-page">
    <div class="kicker">每日精读 — 第 {day_pad} 天 · 第 {seq:02d} / {total:02d} 篇 · {esc(a['domain'])}</div>
    <h1>{esc(a['title'])}</h1>
    <p class="jd-sub">{esc(a['subtitle'])}</p>

    <div class="jd-srcbar">
      <span class="jd-src-label">原文</span>
      <a href="{esc(a['src_url'])}" target="_blank" rel="noopener nofollow">{esc(a.get('src_title') or a['title'])}</a>
      <span class="jd-src-meta">{esc(meta_line)}</span>
      <span class="jd-src-meta">约 {read_min} 分钟读完</span>
    </div>

    <div class="jd-claim"><span class="jd-claim-tag">核心刺点</span><p>{inline(a['claim'])}</p></div>
    {editor_note_html}
    {lead_block}

    {body_section}

    <div class="jd-refs">
      <h3>原文与出处</h3>
      <ol>{refs_html}</ol>
    </div>

    <div class="jd-tags">{''.join(f'<span>#{esc(t)}</span>' for t in tags)}</div>

    <nav class="issue-nav" aria-label="当日精读">
      {prev_html}
      <span class="issue-pos">第 {seq:02d} / {total:02d} 篇</span>
      {next_html}
    </nav>

    <p class="jd-disclaimer">本文是阅读原文后的中文笔记：事实、引文与数据均来自原文；括号内的「编者注」是编辑补充的背景，不属于原文。点上面的原文标题可直接核对。</p>
  </article>
</main>

<footer class="site-footer">
  <div class="wrap foot-grid">
    <div>
      <div class="foot-brand">最近发展区 · ZPD·DAILY</div>
      <p>每天从六板块对应的人类长文站点里挑 3–6 篇，读完原文再写中文精读。宁缺毋滥。</p>
    </div>
    <div>
      <p><a href="../../index.html">今日</a> · <a href="../../archive.html">往期归档</a> · <a href="../../about.html">怎么读</a> · <a href="../../prompt.html">编辑规则</a></p>
      <p>第 {day_pad} 天 · {date} · <a href="https://github.com/ae6623/read-of-life" target="_blank" rel="noopener">GitHub 仓库</a></p>
    </div>
  </div>
</footer>
<script src="../../assets/app.js"></script>
</body>
</html>'''

    md = [f'# {a["title"]}', "", f'> {a["subtitle"]}', "", f'**原文**：[{a.get("src_title") or a["title"]}]({a["src_url"]}) · {meta_line}', "",
          f'**核心刺点**：{a["claim"]}', "", a.get("lead") or "", ""]
    if is_prose:
        if a.get("editor_note"):
            md.append("> 编辑导读：" + a["editor_note"]); md.append("")
        md.append(blocks_md(a["prose"]))
    else:
        md.append(body_md(a["secs"]))
        md.append("## 04 这篇长文的盲区")
        md.append("")
        md.append(a["blindspot"]); md.append("")
        md.append("## 05 留给你的一个问题")
        md.append("")
        md.append(a["question"]); md.append("")
    if tags:
        md.append("标签：" + " · ".join(tags)); md.append("")
    md.append("**原文与出处**")
    md.append("")
    for i, r in enumerate(refs, 1):
        md.append(f"{i}. {r[0]} <{r[1]}>")
    md.append("")

    meta = {
        "slug": slug, "seq": seq, "kind": "jd", "source": a.get("source", ""),
        "src_title": a.get("src_title", ""), "src_url": a.get("src_url", ""),
        "author": author, "pub_date": pub, "domain": a.get("domain", ""),
        "theme": a.get("domain", ""), "title": a["title"], "short": a.get("short") or a["title"][:18],
        "subtitle": a["subtitle"], "claim": a["claim"], "lead": a.get("lead", ""),
        "blindspot": a.get("blindspot", ""), "question": a.get("question", ""),
        "form": a.get("form", "sections"), "editor_note": a.get("editor_note", ""),
        "read": read_min, "tags": tags, "file": f"articles/{date}/{slug}.html", "date": date,
    }
    return meta, page, "\n".join(md).strip() + "\n", page_title

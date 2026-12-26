"""Daily close-reading (kind=jd) HTML & Markdown renderer."""
from __future__ import annotations

import html
import re
from typing import Any

from zpd import config, db
from zpd.renderers.common import THEME_LINK_TAG, esc

TOTAL_JD = 3


def inline(text: Any) -> str:
    t = html.escape(str(text or ""), quote=False)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"「编者注：(.+?)」", r'<span class="jd-ednote">编者注：\1</span>', t)
    return t


def count_quotes_blocks(blocks: list[Any] | None) -> int:
    return sum(1 for b in (blocks or []) if isinstance(b, dict) and "quote" in b)


def count_quotes(secs: list[dict[str, Any]] | None) -> int:
    return sum(count_quotes_blocks(s.get("blocks")) for s in (secs or []))


def validate(article: dict[str, Any], strict_quotes: bool = True) -> list[str]:
    errs: list[str] = []
    if article.get("kind") != "jd":
        errs.append("kind 需为 jd")
    for key in ("slug", "title", "subtitle", "source", "src_url", "domain", "claim"):
        if not str(article.get(key) or "").strip():
            errs.append(f"缺少字段 {key}")

    blocks: list[Any] = []
    if article.get("form") == "prose":
        prose = article.get("prose")
        if not isinstance(prose, list) or len(prose) < (4 if strict_quotes else 1):
            errs.append("prose 至少 4 个段落/引文块" if strict_quotes else "prose 不能为空")
        else:
            blocks = prose
    else:
        if strict_quotes:
            if not str(article.get("blindspot") or "").strip() or not str(article.get("question") or "").strip():
                errs.append("缺少字段 blindspot / question")
        secs = article.get("secs")
        if not isinstance(secs, list) or len(secs) < (3 if strict_quotes else 1):
            errs.append("secs 至少 3 节" if strict_quotes else "secs 不能为空")
        else:
            blocks = [b for s in secs for b in (s.get("blocks") or [])]

    if strict_quotes:
        nq = count_quotes_blocks(blocks)
        if nq != 3:
            errs.append(f"原文引句需恰好 3 处（当前 {nq}）")

    src_url = str(article.get("src_url") or "").strip()
    if src_url and not src_url.startswith("http"):
        errs.append("src_url 需为链接")
    return errs


def blocks_html(blocks: list[dict[str, Any]] | None) -> str:
    out: list[str] = []
    for b in blocks or []:
        if not isinstance(b, dict):
            continue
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


def blocks_md(blocks: list[dict[str, Any]] | None) -> str:
    out: list[str] = []
    for b in blocks or []:
        if not isinstance(b, dict):
            continue
        if "p" in b:
            out.append(str(b["p"]))
            out.append("")
        elif "h3" in b:
            out.append("### " + str(b["h3"]))
            out.append("")
        elif "li" in b:
            items = b["li"] if isinstance(b["li"], list) else [b["li"]]
            out.extend(f"- {x}" for x in items)
            out.append("")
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
            out.append(f'「编者注：{b["note"]}」')
            out.append("")
    return "\n".join(out)


def body_html(secs: list[dict[str, Any]]) -> str:
    out: list[str] = []
    for idx, sec in enumerate(secs, 1):
        no = sec.get("no") or f"{idx:02d}"
        out.append(f'<h2 id="s{idx}"><span class="no">{esc(no)}</span>{inline(sec.get("t"))}</h2>')
        rendered = blocks_html(sec.get("blocks"))
        if rendered:
            out.append(rendered)
    return "\n      ".join(out)


def body_md(secs: list[dict[str, Any]]) -> str:
    out: list[str] = []
    for idx, sec in enumerate(secs, 1):
        no = sec.get("no") or f"{idx:02d}"
        out.append(f'## {no} {sec.get("t")}')
        out.append("")
        out.append(blocks_md(sec.get("blocks")))
    return "\n".join(out)


def markdown_to_prose_blocks(md_body: str) -> list[dict[str, Any]]:
    """Convert simple Markdown paragraphs/headings/quotes into jd prose blocks."""
    blocks: list[dict[str, Any]] = []
    chunks = re.split(r"\n\s*\n", (md_body or "").strip())
    for raw in chunks:
        chunk = raw.strip()
        if not chunk:
            continue
        lines = [ln.rstrip() for ln in chunk.splitlines() if ln.strip()]
        if not lines:
            continue
        if lines[0].startswith("### "):
            blocks.append({"h3": lines[0][4:].strip()})
        elif lines[0].startswith(">"):
            q_lines = [ln.lstrip(">").strip() for ln in lines if ln.lstrip(">").strip()]
            if len(q_lines) >= 3:
                blocks.append({"quote": {"en": q_lines[0], "zh": q_lines[1], "why": " ".join(q_lines[2:])}})
            elif len(q_lines) == 2:
                if re.search(r"[\u4e00-\u9fff]", q_lines[0]):
                    blocks.append({"quote": {"zh": q_lines[0], "why": q_lines[1]}})
                else:
                    blocks.append({"quote": {"en": q_lines[0], "zh": q_lines[1]}})
            elif q_lines:
                blocks.append({"quote": {"zh": q_lines[0]}})
        elif all(ln.startswith("- ") for ln in lines):
            blocks.append({"li": [ln[2:].strip() for ln in lines]})
        else:
            blocks.append({"p": " ".join(lines)})
    return blocks


def render_article(
    a: dict[str, Any],
    date: str | None = None,
    strict_quotes: bool = True,
) -> tuple[dict[str, Any], str, str, str]:
    """Render a jd article dict into (meta, page_html, md_text, page_title)."""
    errs = validate(a, strict_quotes=strict_quotes)
    if errs:
        raise ValueError("；".join(errs))

    date = date or a.get("date") or db.latest_date() or config.today_str()
    day_pad, _, date_dot = db.day_parts(date)
    slug = a["slug"].strip()
    cards = [c for c in db.cards(date) if c.get("kind") == "jd" and c.get("slug") != slug]
    total = len(cards) + 1
    seq = int(a.get("seq") or total)
    prev_c = next((c for c in cards if c.get("seq") == seq - 1), None)
    next_c = next((c for c in cards if c.get("seq") == seq + 1), None)

    tags = a.get("tags") or []
    refs = list(a.get("refs") or [])
    if not any(str(r[1]).rstrip("/") == str(a["src_url"]).rstrip("/") for r in refs if len(r) > 1):
        label = f"原文：{a.get('author') or ''}《{a.get('src_title') or a['title']}》".strip("《》")
        refs.insert(0, [label, a["src_url"], "原始长文"])

    read_min = int(a.get("read") or 6)
    author = a.get("author") or ""
    pub = a.get("pub_date") or ""
    meta_line = " · ".join(x for x in [author, a.get("source"), pub] if x)

    page_title = f"{seq:02d} · {a['title']} · {config.SITE_NAME} 第 {day_pad} 天"
    prev_html = (
        f'<a href="{esc(prev_c["slug"])}.html">← 上一篇 · {esc(prev_c.get("title"))}</a>'
        if prev_c
        else "<span></span>"
    )
    next_html = (
        f'<a href="{esc(next_c["slug"])}.html">下一篇 · {esc(next_c.get("title"))} →</a>'
        if next_c
        else "<span></span>"
    )

    is_prose = a.get("form") == "prose"
    editor_note_html = (
        f'<div class="jd-ednote-box"><span>编辑导读</span><p>{inline(a["editor_note"])}</p></div>'
        if a.get("editor_note")
        else ""
    )
    if is_prose:
        body_section = f'<div class="jd-body jd-prose">\n      {blocks_html(a["prose"])}\n    </div>'
        lead_block = ""
    else:
        blindspot_block = (
            f'<h2 id="s4"><span class="no">04</span>这篇长文的盲区</h2>\n      <p>{inline(a["blindspot"])}</p>'
            if a.get("blindspot")
            else ""
        )
        question_block = (
            f'<h2 id="s5"><span class="no">05</span>留给你的一个问题</h2>\n      <div class="jd-question">{inline(a["question"])}</div>'
            if a.get("question")
            else ""
        )
        body_section = f"""<div class="jd-body">
      {body_html(a['secs'])}
      {blindspot_block}
      {question_block}
    </div>"""
        lead_block = f'<p class="lead">{inline(a.get("lead") or "")}</p>' if a.get("lead") else ""

    refs_html = "".join(
        f'<li>{inline(r[0])} <a href="{esc(r[1])}" target="_blank" rel="noopener">{esc(r[1])}</a>'
        f'<span class="src-type">{esc(r[2] if len(r) > 2 else "")}</span></li>'
        for r in refs
    )

    page = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#121613">
<title>{esc(page_title)}</title>
<meta name="description" content="{esc(a['subtitle'])}">
<link rel="stylesheet" href="../../assets/style.css">
{THEME_LINK_TAG}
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
      <a href="/admin">管理后台</a>
      <a class="ext" href="{config.MONITOR_URL}" target="_blank" rel="noopener">A队监控 ↗</a>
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
      <div class="foot-brand">{esc(config.SITE_NAME)}</div>
      <p>每天从六板块对应的人类长文站点里挑 3–6 篇，读完原文再写中文精读。宁缺毋滥。</p>
    </div>
    <div>
      <p><a href="../../index.html">今日</a> · <a href="../../archive.html">往期归档</a> · <a href="../../about.html">怎么读</a> · <a href="../../prompt.html">编辑规则</a> · <a href="/admin">管理后台</a></p>
      <p>第 {day_pad} 天 · {date} · <a href="{config.GITHUB_REPO_URL}" target="_blank" rel="noopener">GitHub 仓库</a></p>
    </div>
  </div>
</footer>
<script src="../../assets/app.js"></script>
</body>
</html>"""

    md_lines = [
        f'# {a["title"]}',
        "",
        f'> {a["subtitle"]}',
        "",
        f'**原文**：[{a.get("src_title") or a["title"]}]({a["src_url"]}) · {meta_line}',
        "",
        f'**核心刺点**：{a["claim"]}',
        "",
        a.get("lead") or "",
        "",
    ]
    if is_prose:
        if a.get("editor_note"):
            md_lines.append("> 编辑导读：" + a["editor_note"])
            md_lines.append("")
        md_lines.append(blocks_md(a["prose"]))
    else:
        md_lines.append(body_md(a["secs"]))
        if a.get("blindspot"):
            md_lines.extend(["## 04 这篇长文的盲区", "", a["blindspot"], ""])
        if a.get("question"):
            md_lines.extend(["## 05 留给你的一个问题", "", a["question"], ""])
    if tags:
        md_lines.extend(["标签：" + " · ".join(tags), ""])
    md_lines.extend(["**原文与出处**", ""])
    for idx, ref in enumerate(refs, 1):
        md_lines.append(f"{idx}. {ref[0]} <{ref[1]}>")
    md_lines.append("")

    meta: dict[str, Any] = {
        "slug": slug,
        "seq": seq,
        "kind": "jd",
        "source": a.get("source", ""),
        "src_title": a.get("src_title", ""),
        "src_url": a.get("src_url", ""),
        "author": author,
        "pub_date": pub,
        "domain": a.get("domain", ""),
        "theme": a.get("theme") or a.get("domain", ""),
        "title": a["title"],
        "short": a.get("short") or a["title"][:18],
        "subtitle": a["subtitle"],
        "claim": a["claim"],
        "lead": a.get("lead", ""),
        "blindspot": a.get("blindspot", ""),
        "question": a.get("question", ""),
        "form": a.get("form", "sections"),
        "editor_note": a.get("editor_note", ""),
        "read": read_min,
        "tags": tags,
        "file": f"articles/{date}/{slug}.html",
        "date": date,
    }
    if is_prose:
        meta["prose"] = a.get("prose", [])
    else:
        meta["secs"] = a.get("secs", [])
    return meta, page, "\n".join(md_lines).strip() + "\n", page_title

"""Legacy article renderer (kind=s36 / rss) using data/article-template.html."""
from __future__ import annotations

import html
import re
from typing import Any

from zpd import config, db
from zpd.renderers.common import inject_theme_css


def inline(text: str) -> str:
    t = html.escape(text, quote=False)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"\[(\d+)\]", r'<sup class="ref"><a href="#ref\1">[\1]</a></sup>', t)
    return t


def body_html(secs: list[dict[str, Any]], lead: str) -> str:
    out = [f'<p class="lead">{inline(lead)}</p>']
    for idx, sec in enumerate(secs, 1):
        out.append(f'<h2 id="s{idx}"><span class="no">{sec["no"]}</span>{inline(sec["t"])}</h2>')
        for b in sec["blocks"]:
            if "p" in b:
                out.append(f"<p>{inline(b['p'])}</p>")
            elif "h3" in b:
                out.append(f"<h3>{inline(b['h3'])}</h3>")
            elif "q" in b:
                out.append(f'<div class="keyquote"><span class="tag">反问 · Q</span>{inline(b["q"])}</div>')
            elif "case" in b:
                ps = "".join(f"<p>{inline(p)}</p>" for p in b["case"]["p"])
                out.append(f'<div class="case"><span class="tag">{inline(b["case"]["tag"])}</span>{ps}</div>')
            elif "box" in b:
                ps = "".join(f"<p>{inline(p)}</p>" for p in b["box"]["p"])
                out.append(f'<div class="keybox"><span class="tag">{inline(b["box"]["tag"])}</span>{ps}</div>')
            elif "bridge" in b:
                lis = "".join(
                    f'<li><span class="li-tag">{inline(k)}</span>{inline(v)}</li>'
                    for k, v in b["bridge"]["items"]
                )
                out.append(f'<div class="bridge"><span class="tag">{inline(b["bridge"]["tag"])}</span><ul>{lis}</ul></div>')
    return "\n      ".join(out)


def body_md(secs: list[dict[str, Any]], lead: str) -> str:
    out = [lead, ""]
    for sec in secs:
        out.append(f'## {sec["no"]} {sec["t"]}')
        out.append("")
        for b in sec["blocks"]:
            if "p" in b:
                out.extend([b["p"], ""])
            elif "h3" in b:
                out.extend(["### " + b["h3"], ""])
            elif "q" in b:
                out.extend([f'> **反问 · Q**\n>\n> {b["q"]}', ""])
            elif "case" in b:
                c = b["case"]
                out.extend([f'> **{c["tag"]}**\n>\n' + "\n>\n".join("> " + p for p in c["p"]), ""])
            elif "box" in b:
                c = b["box"]
                out.extend([f'> **{c["tag"]}**\n>\n' + "\n>\n".join("> " + p for p in c["p"]), ""])
            elif "bridge" in b:
                br = b["bridge"]
                lines = [f'> **{br["tag"]}**', ">"]
                for k, v in br["items"]:
                    lines.append(f"> - **{k}**：{v}")
                out.extend(["\n".join(lines), ""])
    return "\n".join(out)


def _norm_article(a: dict[str, Any]) -> dict[str, Any]:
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
    a["quiz"] = [(q if len(q) >= 4 else [q[0], "", q[1], q[2]]) for q in a.get("quiz", [])]
    if len(a["quiz"]) != 3:
        raise ValueError(f"{a['slug']}: quiz 必须恰为 3 道（当前 {len(a['quiz'])}）")
    if len(a.get("refs") or []) < 4:
        raise ValueError(f"{a['slug']}: refs 至少 4 条真实来源（当前 {len(a.get('refs') or [])}）")
    return a


def render_one(
    a: dict[str, Any],
    tpl: str,
    date: str,
    prev_a: dict[str, Any],
    next_a: dict[str, Any],
    day_parts: tuple[str, str, str],
    total: int,
) -> tuple[str, str]:
    day_pad, date_cn, date_dot = day_parts
    slot_pad = f"{a['seq']:02d}"
    theme = a["theme"]
    src_line = f" · 信源 {a['source']}" if a.get("kind") == "rss" else ""

    subs = {
        "{{SLOT}}": str(a["seq"]),
        "{{SLOT_PADDED}}": slot_pad,
        "{{TITLE}}": html.escape(a["title"]),
        "{{TITLE_HTML}}": a.get("title_html") or html.escape(a["title"]),
        "{{SUBTITLE}}": html.escape(a["subtitle"]),
        "{{DATE_ISO}}": date,
        "{{DATE_CN}}": date_cn,
        "{{DATE_DOT}}": date_dot,
        "{{DAY_PADDED}}": day_pad,
        "{{LEVEL}}": "L2",
        "{{READ_MIN}}": str(a["read"]),
        "{{DOMAIN}}": html.escape(a["domain"]),
        "{{THEME}}": html.escape(theme + src_line),
        "{{ZPD_DONE}}": html.escape(a["zpd"][0]),
        "{{ZPD_NOW}}": html.escape(a["zpd"][1]),
        "{{ZPD_FUTURE}}": html.escape(a["zpd"][2]),
        "{{ZPD_NOTE}}": html.escape(a["note"]),
        "{{TOC_ITEMS}}": "\n        ".join(
            f'<li><a href="#s{i}"><span class="toc-num">{s["no"]}</span>{html.escape(s["t"])}</a></li>'
            for i, s in enumerate(a["secs"], 1)
        ),
        "{{ARTICLE_BODY}}": body_html(a["secs"], a["lead"]),
        "{{QUIZ_NO}}": f"{len(a['secs']) + 1:02d}",
        "{{QUIZ_INTRO}}": "三道题都落在本篇的核心原理上：先写下自己的推理，再展开对照——不必写漂亮，讲清因果即可。",
        "{{QUIZ}}": "\n        ".join(
            f'<div class="q"><div class="qno">{html.escape(q[0])}</div>'
            + (f'<div class="qtitle">{html.escape(q[1])}</div>' if q[1] else "")
            + f'<p>{html.escape(q[2])}</p><textarea aria-label="{html.escape(q[0])}" placeholder="先写下你的推理……"></textarea>'
            + f'<details><summary>对照参考要点</summary><div class="ans">{inline(q[3])}</div></details></div>'
            for q in a["quiz"]
        ),
        "{{REFS}}": "\n      ".join(
            f'<li id="ref{i}">{inline(r[0])} <a href="{r[1]}" target="_blank" rel="noopener">{html.escape(r[1])}</a> '
            f'<span class="src-type">{html.escape(r[2])}</span></li>'
            for i, r in enumerate(a["refs"], 1)
        ),
        "{{TOPIC_TAGS}}": "".join(f"<span>{html.escape(t)}</span>" for t in a["tags"]),
        "{{NEXT_CANDIDATES}}": "明日继续：18 个信源各 1 篇 + 六板块各 1 篇（24 篇）",
        "{{PREV_HREF}}": prev_a["slug"] + ".html",
        "{{PREV_TITLE}}": html.escape(prev_a["short"]),
        "{{NEXT_HREF}}": next_a["slug"] + ".html",
        "{{NEXT_TITLE}}": html.escape(next_a["short"]),
    }

    h = tpl
    for k, v in subs.items():
        h = h.replace(k, v)
    sname = "系列一 · 每日六问" if a["kind"] == "s36" else "系列二 · 每日十八源"
    h = h.replace("ZPD·DAILY — 第 ", f"ZPD·DAILY · {sname} — 第 ")
    h = h.replace(
        '<a href="../../index.html">今日</a>',
        '<a href="../../index.html">今日</a>\n      <a href="../../index.html#s36">36问</a>\n      <a href="../../index.html#rss">RSS 18源</a>',
        1,
    )
    h = (
        h.replace("共 5 篇", f"共 {total} 篇")
        .replace("/05", f"/{total}")
        .replace("/ 05", f"/ {total}")
        .replace(" / 5 篇", f" / {total} 篇")
        .replace("今日累计主题 <b>5</b> 个", f"今日累计主题 <b>{total}</b> 个")
        .replace("今日自测题 <b>15</b> 道", f"今日自测题 <b>{total * 3}</b> 道")
        .replace("每天 5 篇、5 个方向，各走半步", "每天 25 篇：六板块各一问 + 十八信源各一篇")
    )
    h = h.replace(f"第 {slot_pad} 篇 / 共 {total} 篇", f"第 {slot_pad} / {total} 篇")
    h = re.sub(r"<!--.*?-->", "", h, flags=re.S)
    if a.get("kind") == "rss":
        prov = (
            f'      <p class="prov">本期信源 · <a href="{a["src_url"]}" target="_blank" rel="noopener">'
            f'{html.escape(a["source"])}：{html.escape(a["src_title"])}</a></p>\n'
        )
        h = h.replace('<p class="lead">', prov + '<p class="lead">', 1)
    h = inject_theme_css(h)

    md = [
        f'# {a["title"]}',
        "",
        f'> **第 {day_pad} 天 · {date} · 第 {slot_pad} / {total} 篇 · {a["domain"]}{src_line} · ZPD L2**',
        ">",
        "> " + a["subtitle"],
        "",
        "**今日坐标（ZPD）**",
        f'- **已掌握**：{a["zpd"][0]}',
        f'- **今日可达**：{a["zpd"][1]}',
        f'- **暂不要求**：{a["zpd"][2]}',
        "",
        f'> {a["note"]}',
        "",
        f'[在线阅读网页版](../../articles/{date}/{a["slug"]}.html)',
    ]
    if a.get("kind") == "rss":
        md.extend(["", f'信源原文：[{a["source"]} — {a["src_title"]}]({a["src_url"]})'])
    md.extend(["", "---", "", body_md(a["secs"], a["lead"]), "---", "", f'## {len(a["secs"]) + 1:02d} 检验理解 · 三道题', ""])
    for q in a["quiz"]:
        md.extend([
            f'### {q[0]}' + (f'：{q[1]}' if q[1] else ""),
            "",
            q[2],
            "",
            "<details>",
            "<summary>对照参考要点</summary>",
            "",
            q[3],
            "",
            "</details>",
            "",
        ])
    md.extend([
        "---",
        "",
        f'**学习档案**：今日覆盖：{theme}{src_line} · 难度 L2（引导可达） · 今日第 {slot_pad} / {total} 篇 · 今日累计主题 {total} 个 · 今日自测题 {total * 3} 道。',
        "",
        "标签：" + " · ".join(a["tags"]),
        "",
        "## 参考文献",
        "",
    ])
    for idx, r in enumerate(a["refs"], 1):
        md.append(f"{idx}. {r[0]} [{r[2]}]({r[1]}) 〔{r[2]}〕" if r[0] else f"{idx}. [{r[2]}]({r[1]})")
    md.append("")
    return h, "\n".join(md)


def render_article(a: dict[str, Any], date: str | None = None) -> tuple[dict[str, Any], str, str, str]:
    date = date or a.get("date") or db.latest_date() or "2026-12-23"
    cards = db.cards(date)
    total = max(len(cards) + (0 if any(c["slug"] == a.get("slug") for c in cards) else 1), 1)
    a = _norm_article(a)

    same = [c for c in cards if c.get("kind") == a["kind"] and c["slug"] != a["slug"]]
    same.append({"slug": a["slug"], "short": a["short"], "seq": a["seq"]})
    same.sort(key=lambda c: (c.get("seq") or 0, c["slug"]))
    idx = [c["slug"] for c in same].index(a["slug"])
    prev_a = same[idx - 1] if idx > 0 else same[-1]
    next_a = same[idx + 1] if idx < len(same) - 1 else same[0]

    dp = db.day_parts(date)
    with open(config.template_path(), encoding="utf-8") as fh:
        tpl = fh.read()
    page_html, md = render_one(a, tpl, date, prev_a, next_a, dp, total)

    meta = {
        "slug": a["slug"],
        "seq": a["seq"],
        "kind": a["kind"],
        "source": a.get("source", ""),
        "domain": a.get("domain", ""),
        "theme": a.get("theme", ""),
        "title": a["title"],
        "short": a["short"],
        "subtitle": a["subtitle"],
        "lead": a.get("lead", ""),
        "core": a.get("core", ""),
        "read": a.get("read", 9),
        "tags": a.get("tags", []),
        "src_url": a.get("src_url", ""),
        "src_title": a.get("src_title", ""),
        "file": f"articles/{date}/{a['slug']}.html",
        "date": date,
    }
    page_title = f"{a['seq']:02d} · {a['title']} · {config.SITE_NAME} 第 {dp[0]} 天"
    return meta, page_html, md, page_title

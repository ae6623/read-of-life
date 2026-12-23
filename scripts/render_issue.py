#!/usr/bin/env python3
"""渲染当日合集：data/issues/<DATE>/*.json → articles/<DATE>/<slug>.html + md/<DATE>/<slug>.md

用法：python3 scripts/render_issue.py 2026-12-23
JSON 结构见 data/issues/2026-12-23/*.json（字段：slug, seq, kind, source, src_title, src_url, domain, theme,
title, subtitle, lead, read, zpd[3], note, secs[...], quiz[[qno,qt,stem,ans]x3], refs[[text,url,kind]], tags[]）
"""
import glob
import html
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOTAL = 25  # 由 main 按当日篇数覆盖
DAYS = {"2026-12-23": ("001", "2026 年 12 月 23 日", "2026.12.23")}


def inline(t):
    t = html.escape(t, quote=False)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"\[(\d+)\]", r'<sup class="ref"><a href="#ref\1">[\1]</a></sup>', t)
    return t


def md_inline(t):
    return t


def body_html(secs, lead):
    out = [f'<p class="lead">{inline(lead)}</p>']
    for i, s in enumerate(secs, 1):
        out.append(f'<h2 id="s{i}"><span class="no">{s["no"]}</span>{inline(s["t"])}</h2>')
        for b in s["blocks"]:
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
                    f'<li><span class="li-tag">{inline(k)}</span>{inline(v)}</li>' for k, v in b["bridge"]["items"]
                )
                out.append(f'<div class="bridge"><span class="tag">{inline(b["bridge"]["tag"])}</span><ul>{lis}</ul></div>')
    return "\n      ".join(out)


def body_md(secs, lead):
    out = [lead, ""]
    for i, s in enumerate(secs, 1):
        out.append(f'## {s["no"]} {s["t"]}')
        out.append("")
        for b in s["blocks"]:
            if "p" in b:
                out.append(b["p"]); out.append("")
            elif "h3" in b:
                out.append("### " + b["h3"]); out.append("")
            elif "q" in b:
                out.append(f'> **反问 · Q**\n>\n> {b["q"]}'); out.append("")
            elif "case" in b:
                c = b["case"]
                out.append(f'> **{c["tag"]}**\n>\n' + "\n>\n".join("> " + p for p in c["p"])); out.append("")
            elif "box" in b:
                c = b["box"]
                out.append(f'> **{c["tag"]}**\n>\n' + "\n>\n".join("> " + p for p in c["p"])); out.append("")
            elif "bridge" in b:
                br = b["bridge"]
                lines = [f'> **{br["tag"]}**', ">"]
                for k, v in br["items"]:
                    lines.append(f"> - **{k}**：{v}")
                out.append("\n".join(lines)); out.append("")
    return "\n".join(out)


def render_one(a, tpl, date, prev_a, next_a, extra):
    day_pad, date_cn, date_dot = DAYS[date]
    slot_pad = f"{a['seq']:02d}"
    theme = a["theme"]
    src_line = f" · 信源 {a['source']}" if a.get("kind") == "rss" else ""
    subs = {
        "{{SLOT}}": str(a["seq"]), "{{SLOT_PADDED}}": slot_pad, "{{TITLE}}": html.escape(a["title"]),
        "{{TITLE_HTML}}": a.get("title_html") or html.escape(a["title"]), "{{SUBTITLE}}": html.escape(a["subtitle"]),
        "{{DATE_ISO}}": date, "{{DATE_CN}}": date_cn, "{{DATE_DOT}}": date_dot, "{{DAY_PADDED}}": day_pad,
        "{{LEVEL}}": "L2", "{{READ_MIN}}": str(a["read"]), "{{DOMAIN}}": html.escape(a["domain"]),
        "{{THEME}}": html.escape(theme + src_line),
        "{{ZPD_DONE}}": html.escape(a["zpd"][0]), "{{ZPD_NOW}}": html.escape(a["zpd"][1]),
        "{{ZPD_FUTURE}}": html.escape(a["zpd"][2]), "{{ZPD_NOTE}}": html.escape(a["note"]),
        "{{TOC_ITEMS}}": "\n        ".join(
            f'<li><a href="#s{i}"><span class="toc-num">{s["no"]}</span>{html.escape(s["t"])}</a></li>'
            for i, s in enumerate(a["secs"], 1)),
        "{{ARTICLE_BODY}}": body_html(a["secs"], a["lead"]),
        "{{QUIZ_NO}}": f"{len(a['secs']) + 1:02d}",
        "{{QUIZ_INTRO}}": "三道题都落在本篇的核心原理上：先写下自己的推理，再展开对照——不必写漂亮，讲清因果即可。",
        "{{QUIZ}}": "\n        ".join(
            f'<div class="q"><div class="qno">{html.escape(q[0])}</div>' + (f'<div class="qtitle">{html.escape(q[1])}</div>' if q[1] else '') +
            f'<p>{html.escape(q[2])}</p><textarea aria-label="{html.escape(q[0])}" placeholder="先写下你的推理……"></textarea>'
            f'<details><summary>对照参考要点</summary><div class="ans">{inline(q[3])}</div></details></div>'
            for q in a["quiz"]),
        "{{REFS}}": "\n      ".join(
            f'<li id="ref{i}">{inline(r[0])} <a href="{r[1]}" target="_blank" rel="noopener">{html.escape(r[1])}</a> '
            f'<span class="src-type">{html.escape(r[2])}</span></li>' for i, r in enumerate(a["refs"], 1)),
        "{{TOPIC_TAGS}}": "".join(f"<span>{html.escape(t)}</span>" for t in a["tags"]),
        "{{NEXT_CANDIDATES}}": "明日继续：18 个信源各 1 篇 + 六板块各 1 篇（24 篇）",
        "{{PREV_HREF}}": prev_a["slug"] + ".html", "{{PREV_TITLE}}": html.escape(prev_a["short"]),
        "{{NEXT_HREF}}": next_a["slug"] + ".html", "{{NEXT_TITLE}}": html.escape(next_a["short"]),
    }
    h = tpl
    for k, v in subs.items():
        h = h.replace(k, v)
    sname = "系列一 · 每日六问" if a["kind"] == "s36" else "系列二 · 每日十八源"
    h = h.replace("ZPD·DAILY — 第 ", f"ZPD·DAILY · {sname} — 第 ")
    h = h.replace('<a href="../../index.html">今日</a>', '<a href="../../index.html">今日</a>\n      <a href="../../index.html#s36">36问</a>\n      <a href="../../index.html#rss">RSS 18源</a>', 1)
    h = (h.replace("共 5 篇", f"共 {TOTAL} 篇").replace("/05", f"/{TOTAL}").replace("/ 05", f"/ {TOTAL}").replace(" / 5 篇", f" / {TOTAL} 篇")
         .replace("今日累计主题 <b>5</b> 个", f"今日累计主题 <b>{TOTAL}</b> 个")
         .replace("今日自测题 <b>15</b> 道", f"今日自测题 <b>{TOTAL * 3}</b> 道")
         .replace("每天 5 篇、5 个方向，各走半步", "每天 25 篇：六板块各一问 + 十八信源各一篇"))
    h = h.replace(f"第 {slot_pad} 篇 / 共 {TOTAL} 篇", f"第 {slot_pad} / {TOTAL} 篇")
    # 删除模板注释
    h = re.sub(r"<!--.*?-->", "", h, flags=re.S)
    # 源文章溯源条（RSS 篇）
    if a.get("kind") == "rss":
        prov = (f'      <p class="prov">本期信源 · <a href="{a["src_url"]}" target="_blank" rel="noopener">{html.escape(a["source"])}'
                f'：{html.escape(a["src_title"])}</a></p>\n')
        h = h.replace('<p class="lead">', prov + '<p class="lead">', 1)

    # ---------- Markdown ----------
    md = [f'# {a["title"]}', ""]
    md.append(f'> **第 {day_pad} 天 · {date} · 第 {slot_pad} / {TOTAL} 篇 · {a["domain"]}{src_line} · ZPD L2**')
    md.append(">")
    md.append("> " + a["subtitle"])
    md.append("")
    md.append("**今日坐标（ZPD）**")
    md.append(f'- **已掌握**：{a["zpd"][0]}')
    md.append(f'- **今日可达**：{a["zpd"][1]}')
    md.append(f'- **暂不要求**：{a["zpd"][2]}')
    md.append("")
    md.append(f'> {a["note"]}')
    md.append("")
    md.append(f'[在线阅读网页版](../../articles/{date}/{a["slug"]}.html)')
    if a.get("kind") == "rss":
        md.append("")
        md.append(f'信源原文：[{a["source"]} — {a["src_title"]}]({a["src_url"]})')
    md.append("")
    md.append("---")
    md.append("")
    md.append(body_md(a["secs"], a["lead"]))
    md.append("---")
    md.append("")
    md.append(f'## {len(a["secs"]) + 1:02d} 检验理解 · 三道题')
    md.append("")
    for q in a["quiz"]:
        md.append(f'### {q[0]}' + (f'：{q[1]}' if q[1] else ''))
        md.append("")
        md.append(q[2])
        md.append("")
        md.append("<details>")
        md.append("<summary>对照参考要点</summary>")
        md.append("")
        md.append(q[3])
        md.append("")
        md.append("</details>")
        md.append("")
    md.append("---")
    md.append("")
    md.append(f'**学习档案**：今日覆盖：{theme}{src_line} · 难度 L2（引导可达） · 今日第 {slot_pad} / {TOTAL} 篇 · 今日累计主题 {TOTAL} 个 · 今日自测题 {TOTAL * 3} 道。')
    md.append("")
    md.append("标签：" + " · ".join(a["tags"]))
    md.append("")
    md.append("## 参考文献")
    md.append("")
    for i, r in enumerate(a["refs"], 1):
        md.append(f"{i}. {r[0]} [{r[2]}]({r[1]}) 〔{r[2]}〕" if r[0] else f"{i}. [{r[2]}]({r[1]})")
    md.append("")
    return h, "\n".join(md)


def main():
    date = sys.argv[1] if len(sys.argv) > 1 else "2026-12-23"
    src_dir = os.path.join(ROOT, "data", "issues", date)
    arts = []
    for f in sorted(glob.glob(os.path.join(src_dir, "*.json"))):
        if os.path.basename(f).startswith("_"):
            continue
        d = json.load(open(f, encoding="utf-8"))
        arts.extend(d if isinstance(d, list) else [d])
    arts.sort(key=lambda a: a["seq"])
    global TOTAL
    TOTAL = max(len(arts), len(glob.glob(os.path.join(ROOT, "articles", date, "*.html"))))
    for a in arts:
        a["quiz"] = [(q if len(q) == 4 else [q[0], "", q[1], q[2]]) for q in a["quiz"]]
    for a in arts:
        a["short"] = a.get("short") or a["title"][:18]
    tpl = open(os.path.join(ROOT, "data", "article-template.html"), encoding="utf-8").read()
    art_dir = os.path.join(ROOT, "articles", date)
    md_dir = os.path.join(ROOT, "md", date)
    os.makedirs(art_dir, exist_ok=True)
    os.makedirs(md_dir, exist_ok=True)
    for i, a in enumerate(arts):
        same = [x for x in arts if x["kind"] == a["kind"]]
        j = same.index(a)
        prev_a = same[j - 1] if j > 0 else same[-1]
        next_a = same[j + 1] if j < len(same) - 1 else same[0]
        a["series_pos"] = f"{j + 1}/{len(same)}"
        h, md = render_one(a, tpl, date, prev_a, next_a, None)
        open(os.path.join(art_dir, a["slug"] + ".html"), "w", encoding="utf-8").write(h)
        open(os.path.join(md_dir, a["slug"] + ".md"), "w", encoding="utf-8").write(md.strip() + "\n")
    meta = [{"slug": a["slug"], "seq": a["seq"], "kind": a["kind"], "source": a.get("source", ""), "domain": a["domain"],
             "theme": a["theme"], "title": a["title"], "short": a["short"], "subtitle": a["subtitle"], "read": a["read"],
             "tags": a["tags"], "lead": a["lead"], "src_url": a.get("src_url", ""), "src_title": a.get("src_title", ""),
             "core": a.get("core", ""), "file": f"articles/{date}/{a['slug']}.html"} for a in arts]
    json.dump(meta, open(os.path.join(src_dir, "_rendered.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("rendered", len(arts), "articles for", date)


if __name__ == "__main__":
    main()

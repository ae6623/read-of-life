"""19th-century Russian literature deep-dive (kind=lit) HTML & Markdown renderer."""
from __future__ import annotations

import html
import re
from typing import Any

from zpd import config, db
from zpd.renderers.common import THEME_LINK_TAG, esc

SERIES_DEFAULT = "19 世纪俄国文学 · 深读"
SERIES_BY_KIND = {"lit": SERIES_DEFAULT, "bookwall": "书墙 · 精读"}


def inline(text: Any) -> str:
    t = html.escape(str(text or ""), quote=False)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    return t


def _blocks(article: dict[str, Any]) -> list[dict[str, Any]]:
    b = article.get("blocks")
    return [x for x in b if isinstance(x, dict)] if isinstance(b, list) else []


def validate(article: dict[str, Any]) -> list[str]:
    errs: list[str] = []
    if article.get("kind") not in ("lit", "bookwall"):
        errs.append("kind 需为 lit 或 bookwall")
    for key in ("slug", "title", "subtitle", "work", "writer", "blocks"):
        if not article.get(key) and key != "blocks":
            errs.append(f"缺少字段 {key}")
    blocks = _blocks(article)
    if not blocks:
        errs.append("blocks 不能为空")
    errs.extend(_validate_blocks(blocks))
    refs = article.get("refs") or []
    for r in refs:
        if not isinstance(r, (list, tuple)) or len(r) < 2:
            errs.append("refs 每项至少 [名称, 链接]")
            break
    return errs


def _validate_blocks(blocks: list[dict[str, Any]]) -> list[str]:
    errs: list[str] = []
    has_mermaid = False
    for b in blocks:
        if "mermaid" in b:
            has_mermaid = True
            if not str(b.get("mermaid") or "").strip():
                errs.append("mermaid 块不能为空")
        elif "table" in b:
            t = b.get("table") or {}
            cols = t.get("cols")
            rows = t.get("rows")
            if not isinstance(cols, list) or not cols or not isinstance(rows, list) or not rows:
                errs.append("table 需包含 cols 与 rows")
            else:
                for row in rows:
                    if not isinstance(row, list) or len(row) != len(cols):
                        errs.append("table 每行列数需与 cols 一致")
                        break
        elif "quote" in b:
            q = b.get("quote") or {}
            if not str(q.get("zh") or "").strip():
                errs.append("quote 需提供 zh")
        elif not any(k in b for k in ("h2", "h3", "p", "li", "note")):
            errs.append(f"未知块类型 {list(b.keys())[:2]}")
    if not has_mermaid:
        errs.append("至少需要 1 个 mermaid 思维导图块")
    return errs


def blocks_html(blocks: list[dict[str, Any]]) -> str:
    out: list[str] = []
    for b in blocks:
        if "h2" in b:
            out.append(f'<h2 class="lit-h2">{inline(b["h2"])}</h2>')
        if "h3" in b:
            out.append(f'<h3 class="lit-h3">{inline(b["h3"])}</h3>')
        if "p" in b:
            out.append(f'<p class="lit-p">{inline(b["p"])}</p>')
        elif "li" in b:
            items = b["li"] if isinstance(b["li"], list) else [b["li"]]
            out.append('<ul class="jd-list">' + "".join(f"<li>{inline(x)}</li>" for x in items) + "</ul>")
        elif "note" in b:
            out.append(f'<p class="jd-ednote-wrap">「编者注：{inline(b["note"])}」</p>')
        elif "quote" in b:
            q = b["quote"] or {}
            zh = f'<p class="jd-quote-zh">{inline(q.get("zh"))}</p>' if q.get("zh") else ""
            why = f'<p class="jd-quote-why">{inline(q.get("why"))}</p>' if q.get("why") else ""
            out.append(f'<blockquote class="jd-quote">{zh}{why}</blockquote>')
        elif "table" in b:
            t = b["table"] or {}
            cols = t.get("cols") or []
            rows = t.get("rows") or []
            head = "".join(f"<th>{inline(c)}</th>" for c in cols)
            body = "".join(
                "<tr>" + "".join(f"<td>{inline(c)}</td>" for c in row) + "</tr>" for row in rows
            )
            out.append(
                '<div class="lit-tablewrap"><table class="lit-table">'
                f"<thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>"
            )
        elif "mermaid" in b:
            src = str(b.get("mermaid") or "").strip()
            out.append(
                '<div class="lit-mermaid"><div class="lit-mermaid-tag">思维导图</div>'
                f'<pre class="mermaid">{html.escape(src, quote=False)}</pre>'
                f'<details class="lit-mermaid-src"><summary>查看 Mermaid 源码</summary><code>{html.escape(src, quote=False)}</code></details></div>'
            )
    return "\n      ".join(out)


def blocks_md(blocks: list[dict[str, Any]]) -> list[str]:
    out: list[str] = []
    for b in blocks:
        if "h2" in b:
            out.extend([f"## {b['h2']}", ""])
        if "h3" in b:
            out.extend([f"### {b['h3']}", ""])
        if "p" in b:
            out.extend([str(b["p"]), ""])
        elif "li" in b:
            items = b["li"] if isinstance(b["li"], list) else [b["li"]]
            out.extend(f"- {x}" for x in items)
            out.append("")
        elif "note" in b:
            out.extend([f"「编者注：{b['note']}」", ""])
        elif "quote" in b:
            q = b["quote"] or {}
            if q.get("zh"):
                out.extend([f"> {q['zh']}", ">"])
            if q.get("why"):
                out.extend([f"> {q['why']}", ""])
        elif "table" in b:
            t = b["table"] or {}
            cols = t.get("cols") or []
            rows = t.get("rows") or []
            out.append("| " + " | ".join(str(c) for c in cols) + " |")
            out.append("|" + "---|" * len(cols))
            for row in rows:
                out.append("| " + " | ".join(str(c) for c in row) + " |")
            out.append("")
        elif "mermaid" in b:
            out.extend(["```mermaid", str(b.get("mermaid") or "").strip(), "```", ""])
    return out


def render_article(a: dict[str, Any], date: str | None = None) -> tuple[dict[str, Any], str, str, str]:
    errs = validate(a)
    if errs:
        raise ValueError("；".join(errs))

    date = date or a.get("date") or db.latest_date() or config.today_str()
    day_pad, _, date_dot = db.day_parts(date)
    slug = str(a["slug"]).strip()
    kind = a.get("kind") or "lit"
    cards = [c for c in db.cards(date) if c.get("kind") == kind and c.get("slug") != slug]
    total = len(cards) + 1
    seq = int(a.get("seq") or total)
    prev_c = next((c for c in cards if c.get("seq") == seq - 1), None)
    next_c = next((c for c in cards if c.get("seq") == seq + 1), None)

    tags = a.get("tags") or []
    refs = list(a.get("refs") or [])
    read_min = int(a.get("read") or 9)
    subtype = a.get("subtype") or "work"
    series = a.get("series") or SERIES_BY_KIND.get(kind, SERIES_DEFAULT)
    is_bookwall = kind == "bookwall"
    writer = a.get("writer") or ""
    writer_years = a.get("writer_years") or ""
    work = a.get("work") or ""
    period = a.get("period") or ""
    tag = a.get("tag") or ""
    title = a["title"]
    subtitle = a["subtitle"]

    page_title = f"{seq:02d} · {title} · {config.SITE_NAME} 第 {day_pad} 天"
    prev_html = (
        f'<a href="{esc(prev_c["slug"])}.html">← 上一篇 · {esc(prev_c.get("title"))}</a>' if prev_c else "<span></span>"
    )
    next_html = (
        f'<a href="{esc(next_c["slug"])}.html">下一篇 · {esc(next_c.get("title"))} →</a>' if next_c else "<span></span>"
    )

    file_rows = [
        ("作家" if not is_bookwall else "作者", f"{writer}{'（' + writer_years + '）' if writer_years else ''}"),
        ("作品" if subtype == "work" else "专题", f"《{work}》" if subtype == "work" else work),
        ("时期" if not is_bookwall else "分类", period or ("19 世纪俄国" if not is_bookwall else "书墙精读")),
        ("标签", tag or ("单部作品拆解" if subtype == "work" else "作家横向对比")),
    ]
    file_html = "".join(
        f'<div class="lit-file-cell"><span>{esc(k)}</span><b>{inline(v)}</b></div>' for k, v in file_rows if v
    )

    refs_html = ""
    if refs:
        items = "".join(
            f'<li>{inline(r[0])} <a href="{esc(r[1])}" target="_blank" rel="noopener">{esc(r[1])}</a>'
            f'<span class="src-type">{esc(r[2] if len(r) > 2 else "")}</span></li>'
            for r in refs
        )
        refs_html = f'<div class="jd-refs"><h3>参考资料</h3><ol>{items}</ol></div>'

    body_html = blocks_html(_blocks(a))

    page = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#121613">
<title>{esc(page_title)}</title>
<meta name="description" content="{esc(subtitle)}">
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
      <a href="../../index.html#lit">俄国文学</a>
      <a href="../../archive.html">往期归档</a>
      <a href="../../about.html">怎么读</a>
      <a href="../../prompt.html">编辑规则</a>
      <a href="/admin">管理后台</a>
      <a class="ext" href="../../bookwall.html">书墙</a>
    </nav>
    <span class="daypill">DAY {day_pad} · {date_dot}</span>
  </div>
</header>

<main class="wrap">
  <article class="jd-page lit-page">
    <div class="kicker">{esc(series)} — 第 {day_pad} 天 · 第 {seq:02d} / {total:02d} 篇</div>
    <h1>{inline(title)}</h1>
    <p class="jd-sub">{inline(subtitle)}</p>

    <div class="lit-file">{file_html}</div>

    <div class="lit-body">
      {body_html}
    </div>

    {refs_html}

    <div class="jd-tags">{''.join(f'<span>#{esc(t)}</span>' for t in tags)}</div>

    <nav class="issue-nav" aria-label="当日专栏">
      {prev_html}
      <span class="issue-pos">第 {seq:02d} / {total:02d} 篇</span>
      {next_html}
    </nav>

    <p class="jd-disclaimer">{"本专栏按「作品档案 → 创作背景 → 内容主线 → 三个名场面 → 思维导图 → 版本与口碑 → 今天的回响」拆解；史实、年份与情节以原著及公开资料核对为准。" if is_bookwall else "本专栏按「作家档案 → 创作背景 → 故事主线 → 名场面 → 人物关系思维导图 → 今天的回响」拆解；史实、年份与情节以原著及公开资料核对为准。"}</p>
  </article>
</main>

<footer class="site-footer">
  <div class="wrap foot-grid">
    <div>
      <div class="foot-brand">{esc(config.SITE_NAME)}</div>
      <p>{"书墙精读：从书墙 1467 本中每日推进 10 本，联网核对书评、内容与百科，再写深度拆解。" if is_bookwall else "19 世纪俄国文学深读：8 位作家、16 部作品单篇拆解 + 4 篇横向专题，每篇配人物关系思维导图。"}</p>
    </div>
    <div>
      <p><a href="../../index.html">今日</a> · <a href="../../archive.html">往期归档</a> · <a href="../../about.html">怎么读</a> · <a href="../../prompt.html">编辑规则</a> · <a href="/admin">管理后台</a></p>
      <p>第 {day_pad} 天 · {date} · <a href="{config.GITHUB_REPO_URL}" target="_blank" rel="noopener">GitHub 仓库</a></p>
    </div>
  </div>
</footer>
<script src="../../assets/mermaid.min.js"></script>
<script>
  if (window.mermaid) {{
    mermaid.initialize({{
      startOnLoad: true,
      theme: 'dark',
      securityLevel: 'loose',
      themeVariables: {{
        background: '#121613',
        primaryColor: '#1a322e',
        primaryTextColor: '#ece6d8',
        primaryBorderColor: '#86cfbf',
        lineColor: '#86cfbf',
        secondaryColor: '#1b211c',
        tertiaryColor: '#161b17',
        fontSize: '14px'
      }}
    }});
  }}
</script>
<script src="../../assets/app.js"></script>
</body>
</html>"""

    md_lines = [
        f'# {title}',
        "",
        f"> {subtitle}",
        "",
        f"**档案**：{writer} · 《{work}》 · {period} · {tag}",
        "",
    ]
    md_lines.extend(blocks_md(_blocks(a)))
    if tags:
        md_lines.extend(["标签：" + " · ".join(tags), ""])
    if refs:
        md_lines.extend(["**参考资料**", ""])
        for idx, ref in enumerate(refs, 1):
            md_lines.append(f"{idx}. {ref[0]} <{ref[1]}>")
        md_lines.append("")

    meta: dict[str, Any] = {
        "slug": slug,
        "seq": seq,
        "kind": kind,
        "subtype": subtype,
        "series": series,
        "source": "书墙" if is_bookwall else "俄国文学",
        "src_title": f"{writer}《{work}》",
        "src_url": (refs[0][1] if refs else ""),
        "author": writer,
        "writer_years": writer_years,
        "work": work,
        "period": period,
        "tag": tag,
        "domain": a.get("domain") or ("书墙精读" if is_bookwall else "19世纪俄国文学"),
        "theme": f"{writer}《{work}》",
        "title": title,
        "short": a.get("short") or title[:18],
        "subtitle": subtitle,
        "claim": subtitle,
        "read": read_min,
        "tags": tags,
        "file": f"articles/{date}/{slug}.html",
        "date": date,
    }
    return meta, page, "\n".join(md_lines).strip() + "\n", page_title

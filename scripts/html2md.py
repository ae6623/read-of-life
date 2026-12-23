#!/usr/bin/env python3
"""把当日文章 HTML 转成 Markdown，按日期放入 /workspace/md/<YYYY-MM-DD>/<slot>.md。

用法：
    python3 /workspace/scripts/html2md.py              # 处理 learning-log.json 里的最新一天
    python3 /workspace/scripts/html2md.py 2026-12-23   # 处理指定日期

依赖：beautifulsoup4（沙箱已预装）。
"""
import json
import os
import re
import sys

from bs4 import BeautifulSoup, NavigableString, Tag

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def norm(s):
    return re.sub(r"[ \t\r\n]+", " ", s)


def inline(el):
    out = []
    for c in el.children:
        if isinstance(c, NavigableString):
            out.append(norm(str(c)))
        elif isinstance(c, Tag):
            cl = c.get("class") or []
            if c.name in ("b", "strong"):
                out.append("**" + inline(c).strip() + "**")
            elif c.name in ("em", "i"):
                out.append("*" + inline(c).strip() + "*")
            elif c.name == "br":
                out.append("\n")
            elif c.name == "sup":
                out.append(inline(c).strip())
            elif c.name == "a":
                txt = inline(c).strip()
                href = c.get("href", "")
                if href.startswith("#") or not href:
                    out.append(txt)
                else:
                    out.append(f"[{txt}]({href})" if txt else "")
            elif c.name == "span" and "src-type" in cl:
                out.append("〔" + inline(c).strip() + "〕")
            elif c.name == "span" and "li-tag" in cl:
                out.append("**" + inline(c).strip() + "**：")
            elif c.name == "code":
                out.append("`" + c.get_text() + "`")
            else:
                out.append(inline(c))
    return "".join(out)


def para(el):
    t = inline(el).strip()
    return re.sub(r"[ ]{2,}", " ", t)


def quote_block(head, blocks):
    lines = [f"> **{head}**", ">"]
    for b in blocks:
        lines.append("> " + b)
        lines.append(">")
    while lines and lines[-1] == ">":
        lines.pop()
    return "\n".join(lines)


def convert_article(path, topic):
    soup = BeautifulSoup(open(path, encoding="utf-8").read(), "html.parser")
    art = soup.select_one("article")
    mast = soup.select_one(".masthead")
    subtitle = mast.select_one(".subtitle").get_text(strip=True)
    zpd = mast.select_one(".zpd-card")
    segs = []
    for seg in zpd.select(".zpd-seg"):
        label = seg.find("span").get_text(strip=True)
        val = seg.find("b").get_text(strip=True)
        segs.append(f"- **{label}**：{val}")
    note = zpd.select_one(".zpd-note").get_text(strip=True)

    L = []
    L.append(f"# {topic['title']}")
    L.append("")
    L.append(
        f"> **第 {topic['day']:03d} 天 · {topic['date']} · 第 {topic['slot']:02d} / 05 篇 · "
        f"{topic['domain']} · ZPD {topic['level']}**"
    )
    L.append(">")
    L.append("> " + subtitle)
    L.append("")
    L.append("**今日坐标（ZPD）**")
    L += segs
    L.append("")
    L.append(f"> {note}")
    L.append("")
    L.append(f"[在线阅读网页版](../../{topic['file']})")
    L.append("")
    L.append("---")
    L.append("")

    for el in art.find_all(recursive=False):
        cl = el.get("class") or []
        if el.name == "h2":
            no = el.select_one(".no")
            num = no.get_text(strip=True) if no else ""
            if no:
                no.extract()
            title = el.get_text(" ", strip=True)
            L.append(f"## {num} {title}".replace("  ", " ").strip())
            L.append("")
        elif el.name == "h3":
            L.append("### " + el.get_text(" ", strip=True))
            L.append("")
        elif el.name == "p":
            L.append(para(el))
            L.append("")
        elif el.name == "div" and "case" in cl:
            tag = el.find("span", class_="tag")
            head = tag.get_text(" ", strip=True)
            tag.extract()
            blocks = [para(p) for p in el.find_all("p")]
            L.append(quote_block(head, blocks))
            L.append("")
        elif el.name == "div" and "keyquote" in cl:
            tag = el.find("span", class_="tag")
            head = tag.get_text(" ", strip=True)
            tag.extract()
            blocks = [para(p) for p in el.find_all("p")] or [norm(el.get_text()).strip()]
            L.append(quote_block(head, blocks))
            L.append("")
        elif el.name == "div" and "keybox" in cl:
            tag = el.find("span", class_="tag")
            head = tag.get_text(" ", strip=True)
            tag.extract()
            blocks = [para(p) for p in el.find_all("p")]
            L.append(quote_block(head, blocks))
            L.append("")
        elif el.name == "div" and "bridge" in cl:
            tag = el.find("span", class_="tag")
            head = tag.get_text(" ", strip=True)
            tag.extract()
            items = ["- " + para(li) for li in el.select("li")]
            block = "\n>\n".join([f"> **{head}**", ">"] + ["> " + i for i in items])
            L.append(block)
            L.append("")
        elif el.name == "div" and "quiz" in cl:
            for q in el.select(".q"):
                qno = q.select_one(".qno").get_text(strip=True)
                qtitle = q.select_one(".qtitle").get_text(" ", strip=True)
                stem = q.find("p").get_text(" ", strip=True)
                ans = q.select_one(".ans")
                L.append(f"### {qno}：{qtitle}")
                L.append("")
                L.append(stem)
                L.append("")
                L.append("<details>")
                L.append("<summary>对照参考要点</summary>")
                L.append("")
                L.append(re.sub(r"\s+", " ", para(ans)).strip())
                L.append("")
                L.append("</details>")
                L.append("")
        elif el.name == "div" and "logstrip" in cl:
            tag = el.find("span", class_="tag")
            if tag:
                tag.extract()
            tags_el = el.select_one(".tags")
            tags = [t.get_text(strip=True) for t in el.select(".tags span")]
            if tags_el:
                tags_el.extract()
            txt = re.sub(r"\s+", " ", el.get_text(" ", strip=True)).strip()
            L.append("---")
            L.append("")
            L.append("**学习档案**：" + txt.replace("： ", "："))
            L.append("")
            L.append("标签：" + " · ".join(tags))
            L.append("")
        elif el.name == "nav":
            continue

    refs = soup.select_one(".refs")
    if refs:
        L.append("## 参考文献")
        L.append("")
        n = 0
        for li in refs.select("li"):
            n += 1
            L.append(f"{n}. " + re.sub(r"\s+", " ", para(li)).strip())
        L.append("")
    return "\n".join(L)


def main():
    log = json.load(open(os.path.join(ROOT, "data", "learning-log.json"), encoding="utf-8"))
    target = sys.argv[1] if len(sys.argv) > 1 else log["updated"]
    topics = [t for t in log["topics"] if t.get("date") == target]
    if not topics:
        print(f"learning-log.json 中没有 date={target} 的主题")
        sys.exit(1)
    out_dir = os.path.join(ROOT, "md", target)
    os.makedirs(out_dir, exist_ok=True)
    for t in topics:
        src = os.path.join(ROOT, t["file"])
        if not os.path.exists(src):
            print(f"跳过（找不到 HTML）：{t['file']}")
            continue
        md = convert_article(src, t)
        dst = os.path.join(out_dir, f"{t['slot']:02d}.md")
        open(dst, "w", encoding="utf-8").write(md.strip() + "\n")
        print(f"wrote md/{target}/{t['slot']:02d}.md ({len(md)} chars)")


if __name__ == "__main__":
    main()

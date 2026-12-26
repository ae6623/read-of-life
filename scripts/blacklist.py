#!/usr/bin/env python3
"""主题黑名单：命中即不生产（写入接口拒收 / 候选跳过 / 选题池隐藏 / 历史清理）。

用法：
  python3 scripts/blacklist.py "标题文本"            # 检查一段文本
  python3 scripts/blacklist.py --scan               # 扫描 DB 现有文章，列出命中
数据：data/blacklist.json（可用 ZPD_BLACKLIST 指定路径）
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.environ.get("ZPD_BLACKLIST") or os.path.join(ROOT, "data", "blacklist.json")

_CACHE = {"mtime": None, "data": None}


def load():
    try:
        m = os.path.getmtime(PATH)
    except OSError:
        return {"categories": []}
    if _CACHE["data"] is None or _CACHE["mtime"] != m:
        _CACHE["data"] = json.load(open(PATH, encoding="utf-8"))
        _CACHE["mtime"] = m
    return _CACHE["data"]


def _norm(text):
    return (text or "").lower()


def _hit(text, categories):
    t = _norm(text)
    if not t:
        return None
    for cat in categories:
        for kw in cat.get("keywords", []):
            k = _norm(kw)
            if not k:
                continue
            # 纯英文词按词边界匹配（避免 love 命中 beloved 之类）；中文按子串
            if re.fullmatch(r"[a-z0-9\s'&.-]+", k):
                if re.search(r"(?<![a-z0-9])" + re.escape(k) + r"(?![a-z0-9])", t):
                    return {"category": cat.get("id"), "name": cat.get("name"), "keyword": kw}
            elif k in t:
                return {"category": cat.get("id"), "name": cat.get("name"), "keyword": kw}
    return None


def check_text(text):
    """检查一段文本，命中返回 {category,name,keyword}，否则 None。"""
    return _hit(text, load().get("categories", []))


def article_fields(a):
    """抽取一篇文章要过筛的文本（不含正文段落，避免比喻性的词误伤）。"""
    if not isinstance(a, dict):
        return []
    parts = [a.get("title"), a.get("subtitle"), a.get("theme"), a.get("claim"), a.get("question")]
    tags = a.get("tags") or []
    if isinstance(tags, list):
        parts.append(" ".join([str(x) for x in tags]))
    parts.append(a.get("pool_theme"))
    return [p for p in parts if isinstance(p, str) and p.strip()]


def check_article(a):
    """检查一篇文章，返回第一个命中 {category,name,keyword,field}，否则 None。"""
    cats = load().get("categories", [])
    for f in article_fields(a):
        hit = _hit(f, cats)
        if hit:
            hit["field"] = f[:60]
            return hit
    return None


def labels():
    return [{"id": c.get("id"), "name": c.get("name"), "keywords": c.get("keywords", [])}
            for c in load().get("categories", [])]


def _scan():
    import sqlite3
    db = os.environ.get("ZPD_DB") or os.path.join(ROOT, "data", "zpd.db")
    c = sqlite3.connect(db)
    for date, slug, meta in c.execute("select date, slug, meta from articles order by date, seq, slug"):
        m = json.loads(meta)
        hit = check_article(m)
        if hit:
            print(f"{date} {slug} | {hit['name']}:{hit['keyword']} | {m.get('title')}")


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "--scan":
        _scan()
    elif len(sys.argv) >= 2:
        print(json.dumps(check_text(" ".join(sys.argv[1:])), ensure_ascii=False))
    else:
        print(json.dumps(labels(), ensure_ascii=False, indent=1))

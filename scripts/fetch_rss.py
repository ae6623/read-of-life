#!/usr/bin/env python3
"""RSS 抓取器：读取 data/sources.json，抓取全部订阅源，缓存到 data/rss/<id>.json。

用法：
    python3 scripts/fetch_rss.py            # 抓取全部源并写入缓存
    python3 scripts/fetch_rss.py --summary  # 抓取后打印每源最新一条（标题/日期/链接/摘要）

依赖：feedparser, requests（已安装）。
"""
import json
import os
import re
import sys
import time

import feedparser
import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCES = os.path.join(ROOT, "data", "sources.json")
CACHE = os.path.join(ROOT, "data", "rss")
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
HEADERS = {"User-Agent": UA, "Accept": "application/rss+xml,application/atom+xml,application/xml;q=0.9,text/html,*/*;q=0.8"}


def strip_html(s):
    s = re.sub(r"<script.*?</script>|<style.*?</style>", " ", s or "", flags=re.S)
    s = re.sub(r"<[^>]+>", " ", s)
    s = re.sub(r"&nbsp;", " ", s)
    s = re.sub(r"&amp;", "&", s)
    s = re.sub(r"&#39;|&rsquo;|&lsquo;", "'", s)
    s = re.sub(r"&quot;|&ldquo;|&rdquo;", '"', s)
    return re.sub(r"\s+", " ", s).strip()


def fetch_feed(url, timeout=30):
    r = requests.get(url, headers=HEADERS, timeout=timeout)
    r.raise_for_status()
    return feedparser.parse(r.content)


def main():
    cfg = json.load(open(SOURCES, encoding="utf-8"))
    os.makedirs(CACHE, exist_ok=True)
    summary = []
    for cat in cfg["categories"]:
        for src in cat["sources"]:
            sid = src["id"]
            rec = {
                "id": sid, "name": src["name"], "category": cat["id"], "category_name": cat["name"],
                "url": src["url"], "rss": src.get("rss", ""), "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                "status": "ok", "error": "", "items": [],
            }
            try:
                feed = fetch_feed(src["rss"])
                entries = feed.entries or []
                if not entries:
                    rec["status"] = "empty"
                    rec["error"] = "feed 解析出 0 条"
                for e in entries[:10]:
                    content = ""
                    if e.get("content"):
                        content = " ".join(c.get("value", "") for c in e.content)
                    desc = strip_html(content or e.get("summary", "") or e.get("description", ""))
                    rec["items"].append({
                        "title": strip_html(e.get("title", "")),
                        "link": e.get("link", ""),
                        "date": e.get("published", e.get("updated", "")),
                        "summary": desc[:600],
                        "full_len": len(desc),
                    })
            except Exception as ex:  # noqa: BLE001
                rec["status"] = "error"
                rec["error"] = f"{type(ex).__name__}: {str(ex)[:160]}"
            json.dump(rec, open(os.path.join(CACHE, sid + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
            first = rec["items"][0] if rec["items"] else {}
            summary.append((sid, src["name"], rec["status"], len(rec["items"]), first.get("title", "")[:64], first.get("date", "")[:16], first.get("link", ""), len(first.get("summary", ""))))
    for row in summary:
        print(" | ".join(str(x) for x in row))
    if "--summary" in sys.argv:
        for row in summary:
            if row[2] == "ok":
                rec = json.load(open(os.path.join(CACHE, row[0] + ".json"), encoding="utf-8"))
                it = rec["items"][0]
                print(f"\n[{row[0]}] {it['title']}\n  {it['link']}\n  {it['summary'][:260]}")


if __name__ == "__main__":
    main()

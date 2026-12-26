#!/usr/bin/env python3
"""ZPD·DAILY 动态站点：从 SQLite 直接读取文章渲染首页/归档/文章页，并提供写入接口。

启动：python app.py            （监听 PORT，默认 3000）
接口：
  GET  /api/health            健康检查
  GET  /api/context?token=    今日上下文（未用主题、已见 RSS 链接、18 源配置、天数）
  POST /api/articles?token=   写入 1~N 篇文章（内容源 JSON，同 data/issues schema），服务端渲染入 DB
  DELETE /api/articles/<date>/<slug>?token=  删除一篇（纠错/测试）
页面：
  /  /index.html  /archive.html  /articles/<date>/<slug>.html  /md/<date>/<slug>.md
  /prompt.html  /about.html  /assets/*
"""
import datetime as dt
import json
import os
import re
import sys
import traceback

ROOT = os.path.dirname(os.path.abspath(__file__))
for p in (ROOT, os.path.join(ROOT, "scripts")):
    if p not in sys.path:
        sys.path.insert(0, p)

from flask import Flask, Response, abort, jsonify, request, send_from_directory  # noqa: E402

import article_render  # noqa: E402
import jd_render  # noqa: E402
import blacklist  # noqa: E402
import build_site  # noqa: E402
import store  # noqa: E402

app = Flask(__name__)
TZ = dt.timezone(dt.timedelta(hours=8))
LOG_PATH = os.environ.get("ZPD_LOG") or os.path.join(ROOT, "data", "learning-log.json")


def today_str():
    return dt.datetime.now(TZ).date().isoformat()


def json_resp(obj, status=200):
    return Response(json.dumps(obj, ensure_ascii=False), status=status,
                    mimetype="application/json; charset=utf-8")


def authorized():
    want = store.api_token()
    cands = [request.args.get("token") or "", request.headers.get("X-ZPD-Token") or ""]
    h = request.headers.get("Authorization", "")
    if h.lower().startswith("bearer "):
        cands.append(h[7:].strip())
    return any(c and c == want for c in cands)


# ============================ 页面渲染 ============================
def page_index(date):
    cards = store.cards(date)
    if not cards:
        return None
    day = f"{store.day_of(date):03d}"
    cn = store.day_parts(date)[1]
    dot = store.day_parts(date)[2]
    N = len(cards)
    jd = [c for c in cards if c.get("kind") == "jd"]
    s36 = [c for c in cards if c.get("kind") == "s36"]
    rss = [c for c in cards if c.get("kind") == "rss"]
    chips = [
        '<button type="button" class="chip on" data-filter="all">全部 <em>%d</em></button>' % N,
        '<button type="button" class="chip" data-filter="jd">每日精读 <em>%d</em></button>' % len(jd),
    ]
    if s36:
        chips.append('<button type="button" class="chip" data-filter="s36">旧 · 每日六问 <em>%d</em></button>' % len(s36))
    if rss:
        chips.append('<button type="button" class="chip" data-filter="rss">旧 · RSS 18源 <em>%d</em></button>' % len(rss))
    out = [build_site.HEAD.format(title=f"今日 · {N} 篇 · 最近发展区 ZPD·DAILY 第 {day} 天", day=day, dot=dot)]
    out.append(f'''
  <section class="feed-head">
    <div class="kicker">ZPD·DAILY — 第 {day} 天 · {cn} · 每日精读 · {N} 篇</div>
    <h1>今天，读<span class="accent">{build_site.num_cn(N)}篇</span>真文章</h1>
    <p class="subtitle">从六个板块对应的人类长文站点里，只挑值得的 3–6 篇。先读原文，再写中文精读：附原文直链、原文引句、这篇的盲区，和留给你的一个问题。宁缺毋滥。</p>
    <div class="feed-pills">
      <span><b>第 {day} 天</b> · {dot}</span>
      <span>今日精读 · <b>{len(jd)}</b> 篇</span>
      <span>六板块 · 时间与宇宙 / 生命与自我 / 文化与思维 / 文明与未来 / 心灵与关系 / 思想与方法</span>
      <span>每篇都给 <b>原文直链</b></span>
      <span>宁缺毋滥 · 好稿不够就少发</span>
    </div>
  </section>

  <div class="channelbar" role="tablist" aria-label="频道">
    ''' + "\n    ".join(chips) + f'''
  </div>
  <span class="anchor" id="jd"></span><span class="anchor" id="s36"></span><span class="anchor" id="rss"></span>
  <div class="waterfall" id="feed">
''')
    out += [build_site.note_html(c) for c in cards]
    out.append("  </div>\n")
    out.append(f'''
  <div class="daily-note">
    <h3>怎么读</h3>
    <p>每篇都指向一篇人写的长文。我们读完原文全文，再用中文重写一版笔记：它具体讲了什么事、怎么推出来的、哪三句话值得画线、它哪里站不住，最后留一个问题给你。</p>
    <p>编辑规则见 <a href="prompt.html">编辑规则页</a>，读法见 <a href="about.html">怎么读</a>，往日见 <a href="archive.html">往期归档</a>，全部文件在 <a href="https://github.com/ae6623/read-of-life" target="_blank" rel="noopener">GitHub</a>。</p>
  </div>
</main>
<script src="assets/feed.js"></script>
''')
    out.append(build_site.FOOT.format(day=day, iso=date, N=N))
    return "\n".join(out)


def page_archive():
    dates = list(reversed(store.list_dates()))
    total = sum(d["count"] for d in dates)
    day = f"{store.day_of(dates[0]['date']):03d}" if dates else "001"
    dot = store.day_parts(dates[0]["date"])[2] if dates else ""
    blocks = []
    for d in dates:
        date = d["date"]
        cards = store.cards(date)
        dnum = f"{store.day_of(date):03d}"
        rows = []
        for c in cards:
            kk = c.get("kind")
            kind = "每日精读" if kk == "jd" else ("系列一 · 六问" if kk == "s36" else "系列二 · " + str(c.get("source", "RSS")))
            tags = "".join(f"<span>{build_site.esc(t)}</span>" for t in (c.get("tags") or [])[:4])
            rows.append(f'''    <li class="entry">
      <div class="d">{c.get("seq", 0):02d} / {len(cards)}<small>{build_site.esc(kind)}</small></div>
      <div>
        <h3><a href="{build_site.esc(c['file'])}">{build_site.esc(c['title'])}</a></h3>
        <p>{build_site.esc(c.get('subtitle') or '')}</p>
        <div class="entry-tags">{tags}</div>
      </div>
      <a class="go" href="{build_site.esc(c['file'])}">阅读 →</a>
    </li>''')
        blocks.append(f'''  <div class="series-head"><span class="series-no">{store.day_parts(date)[2]}</span><h2>第 {dnum} 天 · {len(cards)} 篇</h2><span class="series-note">{build_site.esc(store.day_parts(date)[1])}</span></div>
  <ol class="entries">
''' + "\n".join(rows) + "\n  </ol>")
    title = "往期归档 · 最近发展区 ZPD·DAILY"
    head = build_site.HEAD.format(title=title, day=day, dot=dot)
    body = head + f'''
  <section class="masthead">
    <div>
      <div class="kicker">ARCHIVE — 共 {len(dates)} 天 · {total} 篇 · 每日精读</div>
      <h1>往期<span class="accent">归档</span></h1>
      <p class="subtitle">按天分组：每天 3–6 篇人类长文精读，宁缺毋滥。每篇附原文直链、原文引句、盲区与一个问题。</p>
      <div class="meta-row"><span id="archiveCount">共 {len(dates)} 天 · {total} 篇</span><span>最新：{dot}</span></div>
    </div>
  </section>
''' + "\n".join(blocks) + f'''
  <p class="empty-note">每天 08:50 自动更新：从六板块对应的人类长文源里筛稿、读原文全文，再发 3–6 篇精读；宁缺毋滥，好稿不够就少发。</p>
</main>
''' + build_site.FOOT.format(day=day, iso=dates[0]["date"] if dates else today_str(), N=total)
    return body


# ============================ 学习档案同步 ============================
def update_learning_log(date, metas):
    """把新写入文章的元数据并入 data/learning-log.json（尽力而为）。"""
    try:
        log = json.load(open(LOG_PATH, encoding="utf-8"))
    except Exception:
        log = {}
    changed = False
    topics = log.setdefault("topics", [])
    rss_topics = log.setdefault("rss_topics", [])
    pool = log.setdefault("theme_pool", [])
    seen = log.setdefault("rss_seen", [])
    day = store.day_of(date)
    for m in metas:
        f = f"articles/{date}/{m['slug']}.html"
        if m.get("kind") == "jd":
            jd_topics = log.setdefault("jd_topics", [])
            if not any(t.get("file") == f for t in jd_topics):
                jd_topics.append({
                    "day": day, "date": date, "source": m.get("source", ""),
                    "source_url": m.get("src_url", ""), "src_title": m.get("src_title", ""),
                    "title": m.get("title", ""), "domain": m.get("domain", ""),
                    "theme": m.get("subtitle", ""), "file": f, "series": "jd",
                })
                changed = True
            if m.get("src_url"):
                if isinstance(seen, dict):
                    bucket = seen.setdefault(m.get("source") or "RSS", [])
                    if isinstance(bucket, list) and m["src_url"] not in bucket:
                        bucket.append(m["src_url"]); changed = True
                elif isinstance(seen, list) and m["src_url"] not in seen:
                    seen.append(m["src_url"]); changed = True
            continue
        if m.get("kind") == "rss":
            if not any(t.get("file") == f for t in rss_topics):
                rss_topics.append({
                    "day": day, "date": date, "source": m.get("source", ""),
                    "source_url": m.get("src_url", ""), "rss_title": m.get("src_title", ""),
                    "title": m.get("title", ""), "domain": m.get("domain", ""),
                    "theme": m.get("theme", ""), "level": "L2", "mastery": None, "file": f,
                    "quiz_count": 3, "series": "rss",
                })
                changed = True
            if m.get("src_url"):
                if isinstance(seen, dict):
                    bucket = seen.setdefault(m.get("source") or "RSS", [])
                    if isinstance(bucket, list) and m["src_url"] not in bucket:
                        bucket.append(m["src_url"])
                        changed = True
                elif isinstance(seen, list) and m["src_url"] not in seen:
                    seen.append(m["src_url"])
                    changed = True
        else:
            if not any(t.get("file") == f for t in topics):
                topics.append({
                    "day": day, "date": date, "slot": m.get("seq", 0),
                    "title": m.get("title", ""), "theme": m.get("theme", ""),
                    "domain": m.get("domain", ""), "keywords": [], "level": "L2",
                    "mastery": None, "file": f, "quiz_count": 3, "series": "s36",
                })
                changed = True
            # 标记主题池
            for it in pool:
                if it.get("status") != "used" and it.get("domain") == m.get("domain") and (
                        it.get("theme") == m.get("pool_theme") or it.get("theme") == m.get("theme")):
                    it["status"] = "used"
                    it["date"] = date
                    it["file"] = f
                    changed = True
                    break
    dates = [d["date"] for d in store.list_dates()]
    log["day_count"] = len(dates)
    log["updated"] = max(dates) if dates else date
    log["daily_articles"] = store.list_dates()[-1]["count"] if dates else 0
    if changed or True:
        json.dump(log, open(LOG_PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=2)


# ============================ 路由：页面 ============================
@app.route("/")
@app.route("/index.html")
def route_index():
    date = store.latest_date()
    if not date:
        return Response("<h1>暂无内容</h1>", status=200, mimetype="text/html; charset=utf-8")
    html_text = page_index(date)
    return Response(html_text, mimetype="text/html; charset=utf-8")


@app.route("/archive.html")
def route_archive():
    return Response(page_archive(), mimetype="text/html; charset=utf-8")


@app.route("/articles/<date>/<slug>.html")
def route_article(date, slug):
    row = store.get(date, slug)
    if row and row.get("page_html"):
        return Response(row["page_html"], mimetype="text/html; charset=utf-8")
    fp = os.path.join(ROOT, "articles", date, slug + ".html")
    if os.path.exists(fp):
        return Response(open(fp, encoding="utf-8").read(), mimetype="text/html; charset=utf-8")
    abort(404)


@app.route("/md/<date>/<slug>.md")
def route_md(date, slug):
    row = store.get(date, slug)
    text = row["md"] if row and row.get("md") else None
    if text is None:
        fp = os.path.join(ROOT, "md", date, slug + ".md")
        if os.path.exists(fp):
            text = open(fp, encoding="utf-8").read()
    if text is None:
        abort(404)
    return Response(text, mimetype="text/markdown; charset=utf-8")


@app.route("/prompt.html")
@app.route("/about.html")
def route_static_pages():
    name = request.path.lstrip("/")
    fp = os.path.join(ROOT, name)
    if not os.path.exists(fp):
        abort(404)
    return Response(open(fp, encoding="utf-8").read(), mimetype="text/html; charset=utf-8")


@app.route("/assets/<path:p>")
def route_assets(p):
    return send_from_directory(os.path.join(ROOT, "assets"), p)


# ============================ 路由：API ============================
@app.route("/api/health")
def api_health():
    ds = store.list_dates()
    return json_resp({"ok": True, "dates": len(ds), "latest": ds[-1]["date"] if ds else None})


@app.route("/api/blacklist")
def api_blacklist():
    """黑名单（动物 / 医药 / 亲密关系 / 计算机技术 / 神秘学与伪科学）。命中即不生产。"""
    return json_resp({"ok": True, "version": blacklist.load().get("version"),
                      "fields": blacklist.load().get("fields"), "categories": blacklist.labels()})


def looks_garbled(text):
    """识别反爬返回的长串混淆字符（如独立博客 CDN 挑战页）。"""
    return bool(re.search(r"[A-Za-z0-9_-]{120,}", text or ""))


def unwrap_feed_link(u):
    """博友圈等聚合源 /go?link= 跳转还原为原文直链。"""
    try:
        import urllib.parse as up
        q = up.parse_qs(up.urlparse(u or "").query).get("link")
        if q and q[0].startswith("http"):
            return q[0]
    except Exception:
        pass
    return u


@app.route("/api/candidates")
def api_candidates():
    """抓取 18 源最新条目并过滤 rss_seen（供定时任务选今日题，不依赖本地文件/脚本）。"""
    import concurrent.futures as cf
    if not authorized():
        return json_resp({"ok": False, "error": "unauthorized: 需要 token"}, 401)
    try:
        import feedparser
        import requests as rq
    except Exception as e:
        return json_resp({"ok": False, "error": f"缺少抓取依赖: {e}"}, 500)
    cfg = json.load(open(os.path.join(ROOT, "data", "sources.json"), encoding="utf-8"))
    srcs = []
    for cat in cfg.get("categories", []):
        for src in cat.get("sources", []):
            if src.get("enabled") is False:
                continue
            it = dict(src)
            it.setdefault("category", cat.get("id", ""))
            it.setdefault("category_name", cat.get("name", ""))
            srcs.append(it)
    try:
        log = json.load(open(LOG_PATH, encoding="utf-8"))
    except Exception:
        log = {}
    raw_seen = log.get("rss_seen", [])
    seen = set()
    if isinstance(raw_seen, dict):
        for v in raw_seen.values():
            seen.update(v if isinstance(v, list) else [v])
    else:
        seen.update(raw_seen)
    for d in store.list_dates():
        for c in store.cards(d["date"]):
            if c.get("src_url"):
                seen.add(c["src_url"])
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
               "Accept": "application/rss+xml, application/xml, text/xml, */*"}

    def one(s):
        sid, rss = s.get("id"), s.get("rss") or s.get("url")
        try:
            r = rq.get(rss, headers=headers, timeout=25)
            f = feedparser.parse(r.content)
            items = []
            for e in f.entries[:10]:
                link = unwrap_feed_link(e.get("link", ""))
                summary = re.sub(r"<[^>]+>", "", e.get("summary", ""))[:280]
                hit = blacklist.check_text((e.get("title", "") or "") + " " + summary)
                items.append({"title": e.get("title", ""), "link": link, "seen": link in seen,
                              "date": e.get("published", e.get("updated", "")),
                              "summary": summary,
                              "blocked": (hit["name"] + ":" + hit["keyword"]) if hit else None})
            return {"id": sid, "name": s.get("name", ""), "category": s.get("category", ""),
                    "category_name": s.get("category_name", ""), "source_class": s.get("source_class", ""),
                    "rss": rss, "items": items,
                    "error": None if items else f"empty/status {getattr(f, 'bozo_exception', '')}"}
        except Exception as e:
            return {"id": sid, "name": s.get("name", ""), "category": s.get("category", ""),
                    "category_name": s.get("category_name", ""), "source_class": s.get("source_class", ""),
                    "rss": rss, "items": [],
                    "error": f"{type(e).__name__}: {e}"[:200]}

    with cf.ThreadPoolExecutor(max_workers=8) as ex:
        out = list(ex.map(one, srcs))
    # 落一份缓存（便于排查）
    try:
        os.makedirs(os.path.join(ROOT, "data", "rss"), exist_ok=True)
        for s in out:
            json.dump({**s, "fetched_at": store.now_iso()},
                      open(os.path.join(ROOT, "data", "rss", f"{s['id']}.json"), "w", encoding="utf-8"),
                      ensure_ascii=False)
    except Exception:
        pass
    return json_resp({"ok": True, "date": today_str(), "sources": out})


@app.route("/api/context", methods=["GET", "POST"])
def api_context():
    if not authorized():
        return json_resp({"ok": False, "error": "unauthorized: 需要 token"}, 401)
    date = request.args.get("date") or today_str()
    try:
        log = json.load(open(LOG_PATH, encoding="utf-8"))
    except Exception:
        log = {}
    used_db_themes = set()
    seen_db = []
    for d in store.list_dates():
        for c in store.cards(d["date"]):
            used_db_themes.add((c.get("domain"), c.get("theme") or ""))
            if c.get("pool_theme"):
                used_db_themes.add((c.get("domain"), c.get("pool_theme") or ""))
            if c.get("kind") == "rss" and c.get("src_url"):
                seen_db.append(c["src_url"])
    pool = []
    for it in log.get("theme_pool", []):
        key = (it.get("domain"), it.get("theme") or "")
        used = it.get("status") == "used" or key in used_db_themes
        if not used:
            if blacklist.check_text((it.get("theme") or "") + " " + (it.get("domain") or "")):
                continue
            pool.append({"domain": it.get("domain"), "theme": it.get("theme")})
    raw_log_seen = log.get("rss_seen", [])
    log_seen_list = []
    if isinstance(raw_log_seen, dict):
        for v in raw_log_seen.values():
            log_seen_list.extend(v if isinstance(v, list) else [v])
    else:
        log_seen_list = list(raw_log_seen)
    seen = list(dict.fromkeys(seen_db + log_seen_list))
    try:
        sources = json.load(open(os.path.join(ROOT, "data", "sources.json"), encoding="utf-8"))
    except Exception:
        sources = {}
    dates = store.list_dates()
    today_exists = any(d["date"] == date for d in dates)
    today_cards = store.cards(date) if today_exists else []
    jd_today = [{"slug": c["slug"], "title": c.get("title"), "source": c.get("source"),
                 "domain": c.get("domain"), "src_url": c.get("src_url")}
                for c in today_cards if c.get("kind") == "jd"]
    return json_resp({
        "ok": True, "today": date, "latest_date": dates[-1]["date"] if dates else None,
        "day_count": len(dates), "day": store.day_of(date), "today_exists": today_exists,
        "mode": "jd", "daily_rule": "每天 3–6 篇，宁缺毋滥；只发读过原文全文、通过筛稿的长文精读",
        "jd_count": len(jd_today), "jd_today": jd_today,
        "existing_count": next((d["count"] for d in dates if d["date"] == date), 0),
        "unused_themes": pool, "rss_seen": seen, "sources": sources,
        "blacklist": [{"id": c.get("id"), "name": c.get("name"),
                       "keywords": c.get("keywords", [])} for c in blacklist.labels()],
    })


@app.route("/api/fulltext")
def api_fulltext():
    """抓取任一文章链接并抽取正文（trafilatura），供每日精读先读原文。"""
    if not authorized():
        return json_resp({"ok": False, "error": "unauthorized: 需要 token"}, 401)
    import hashlib
    import urllib.parse
    url = unwrap_feed_link((request.args.get("url") or "").strip())
    if not re.match(r"^https?://", url):
        return json_resp({"ok": False, "error": "url 需以 http(s) 开头"}, 400)
    cache_dir = os.path.join(ROOT, "data", "fulltext")
    os.makedirs(cache_dir, exist_ok=True)
    key = hashlib.sha1(url.encode("utf-8")).hexdigest()[:16]
    cf = os.path.join(cache_dir, key + ".json")
    try:
        if os.path.exists(cf) and os.path.getmtime(cf) > 0:
            cached = json.load(open(cf, encoding="utf-8"))
            if cached.get("ok") and "qualified" not in cached:
                _t = cached.get("text", "")
                _zh = len(re.findall(r"[\u4e00-\u9fff]", _t))
                _is_zh = _zh >= len(_t) * 0.25
                _min = 1500 if _is_zh else 2000
                cached.update({"zh_chars": _zh, "language": "zh" if _is_zh else "en",
                               "min_chars": _min, "qualified": len(_t) >= _min})
            if looks_garbled(cached.get("text", "")):
                cached["ok"] = False
                cached["qualified"] = False
                cached["error"] = "正文疑似反爬混淆（长连续无空格字符串）"
            cached["cached"] = True
            return json_resp(cached)
    except Exception:
        pass
    try:
        import requests as rq
        import trafilatura
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
                   "Accept-Language": "en-US,en;q=0.9,zh-CN;q=0.8"}
        r = rq.get(url, headers=headers, timeout=25)
        if r.status_code >= 400:
            return json_resp({"ok": False, "url": url, "error": f"HTTP {r.status_code}"}, 502)
        raw = r.text
        text = trafilatura.extract(raw, include_comments=False, include_tables=False,
                                   include_formatting=False, favor_recall=True) or ""
        if len(text) < 600:
            try:
                from bs4 import BeautifulSoup
                soup = BeautifulSoup(raw, "html.parser")
                for t in soup(["script", "style", "nav", "header", "footer", "aside"]):
                    t.decompose()
                alt = "\n\n".join(p.get_text(" ", strip=True) for p in soup.find_all("p"))
                if len(alt) > len(text):
                    text = alt
            except Exception:
                pass
        title = author = published = ""
        try:
            md = trafilatura.extract_metadata(raw)
            if md:
                title = md.title or ""
                author = md.author or ""
                published = md.date or ""
        except Exception:
            pass
        text = re.sub(r"\n{3,}", "\n\n", text).strip()
        zh_chars = len(re.findall(r"[\u4e00-\u9fff]", text))
        is_zh = zh_chars >= len(text) * 0.25
        min_chars = 1500 if is_zh else 2000
        out = {"ok": len(text) >= 400, "url": url, "title": title, "author": author or "",
               "published": published or "", "chars": len(text), "words": len(text.split()),
               "zh_chars": zh_chars, "language": "zh" if is_zh else "en",
               "min_chars": min_chars,
               "qualified": len(text) >= min_chars,
               "text": text[:60000], "truncated": len(text) > 60000, "cached": False}
        if looks_garbled(text):
            out["ok"] = False
            out["qualified"] = False
            out["error"] = "正文疑似反爬混淆（长连续无空格字符串）"
        elif len(text) < 400:
            out["error"] = "正文抽取过短（付费墙/反爬/非文章页）"
        elif not out["qualified"]:
            out["error"] = f"字数硬截断：{'中文' if is_zh else '英文'}正文 {len(text)} 字，低于 {min_chars} 门槛"
        json.dump(out, open(cf, "w", encoding="utf-8"), ensure_ascii=False)
        return json_resp(out)
    except Exception as e:
        return json_resp({"ok": False, "url": url, "error": f"{type(e).__name__}: {e}"[:200]}, 502)


@app.route("/api/articles", methods=["POST"])
def api_articles_post():
    if not authorized():
        return json_resp({"ok": False, "error": "unauthorized: 需要 token"}, 401)
    try:
        body = request.get_json(force=True, silent=True)
    except Exception:
        body = None
    if body is None:
        return json_resp({"ok": False, "error": "body 需为 JSON"}, 400)
    default_date = today_str()
    if isinstance(body, list):
        arts, body_date = body, default_date
    elif isinstance(body, dict) and "articles" in body:
        arts, body_date = body["articles"], body.get("date") or default_date
    else:
        arts, body_date = [body], body.get("date") or default_date
    if not isinstance(arts, list) or not arts:
        return json_resp({"ok": False, "error": "没有可写入的文章"}, 400)

    results, metas, ok_n = [], [], 0
    for a in arts:
        try:
            if not isinstance(a, dict):
                raise ValueError("article 不是对象")
            hit = blacklist.check_article(a)
            if hit:
                raise ValueError(f"blacklist: {hit['name']} 命中「{hit['keyword']}」——按规则不生产，请换主题")
            date = a.get("date") or body_date
            if a.get("kind") == "jd":
                meta, html_text, md_text, page_title = jd_render.render_article(a, date)
            else:
                meta, html_text, md_text, page_title = article_render.render_article(a, date)
            store.upsert(date, meta, html_text, md_text, page_title)
            # 同步落盘（仓库/GitHub 可追溯；站点本身直接读 DB）
            adir = os.path.join(ROOT, "articles", date)
            mdir = os.path.join(ROOT, "md", date)
            os.makedirs(adir, exist_ok=True)
            os.makedirs(mdir, exist_ok=True)
            open(os.path.join(adir, meta["slug"] + ".html"), "w", encoding="utf-8").write(html_text)
            open(os.path.join(mdir, meta["slug"] + ".md"), "w", encoding="utf-8").write(md_text.strip() + "\n")
            # 同一信源每日只保留一篇：若换 slug 重发，清理旧 slug
            if meta["kind"] == "rss":
                for r in store.cards(date):
                    if r["slug"] != meta["slug"] and r.get("kind") == "rss" and r.get("source") == meta.get("source"):
                        store.delete(date, r["slug"])
                        for p_old in (os.path.join(ROOT, "articles", date, r["slug"] + ".html"),
                                      os.path.join(ROOT, "md", date, r["slug"] + ".md")):
                            try:
                                if os.path.exists(p_old):
                                    os.remove(p_old)
                            except Exception:
                                pass
            pt = a.get("pool_theme")
            if not pt and isinstance(a.get("pool"), dict):
                pt = a["pool"].get("theme")
            metas.append({**meta, "pool_theme": pt})
            ok_n += 1
            results.append({"ok": True, "slug": meta["slug"], "date": date,
                            "url": f"/articles/{date}/{meta['slug']}.html"})
        except Exception as e:
            results.append({"ok": False, "slug": (a or {}).get("slug") if isinstance(a, dict) else None,
                            "error": str(e), "trace": traceback.format_exc()[-600:]})
    if metas:
        update_learning_log(metas[0]["date"], metas)
    return json_resp({"ok": ok_n == len(arts), "date": body_date, "written": ok_n,
                      "total": len(arts), "results": results}, 200 if ok_n else 422)


@app.route("/api/articles/<date>/<slug>", methods=["DELETE"])
def api_articles_delete(date, slug):
    if not authorized():
        return json_resp({"ok": False, "error": "unauthorized: 需要 token"}, 401)
    store.delete(date, slug)
    for p in (os.path.join(ROOT, "articles", date, slug + ".html"), os.path.join(ROOT, "md", date, slug + ".md")):
        try:
            if os.path.exists(p):
                os.remove(p)
        except Exception:
            pass
    return json_resp({"ok": True, "deleted": f"{date}/{slug}"})


if __name__ == "__main__":
    store.init_db()
    port = int(os.environ.get("PORT", "3000"))
    app.run(host="0.0.0.0", port=port, threaded=True, debug=False)

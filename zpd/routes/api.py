"""External automation & ingestion API routes (100% compatible with v5.3 contract)."""
from __future__ import annotations

import json
import os
import re

from flask import Blueprint, request

from zpd import config, db
from zpd.auth import json_resp, require_auth
from zpd.services import articles, blacklist, crawler, learning_log, themes

api_bp = Blueprint("api", __name__, url_prefix="/api")


@api_bp.route("/health")
def api_health():
    ds = db.list_dates()
    return json_resp({
        "ok": True,
        "dates": len(ds),
        "articles": db.article_count(),
        "latest": ds[-1]["date"] if ds else None,
    })


@api_bp.route("/blacklist")
def api_blacklist():
    bl = blacklist.load()
    return json_resp({
        "ok": True,
        "version": bl.get("version"),
        "fields": bl.get("fields"),
        "categories": blacklist.labels(),
    })


@api_bp.route("/candidates")
@require_auth
def api_candidates():
    payload, status = crawler.fetch_candidates()
    return json_resp(payload, status)


@api_bp.route("/context", methods=["GET", "POST"])
@require_auth
def api_context():
    date = request.args.get("date") or config.today_str()
    seen_db = []
    for d in db.list_dates():
        for c in db.cards(d["date"]):
            if c.get("kind") in ("rss", "jd") and c.get("src_url"):
                seen_db.append(c["src_url"])
    seen = list(dict.fromkeys(seen_db + learning_log.extract_seen_urls()))
    pool = themes.unused_pool_for_context()
    sources = crawler.load_sources_config()

    dates = db.list_dates()
    today_exists = any(d["date"] == date for d in dates)
    today_cards = db.cards(date) if today_exists else []
    jd_today = [
        {
            "slug": c["slug"],
            "title": c.get("title"),
            "source": c.get("source"),
            "domain": c.get("domain"),
            "src_url": c.get("src_url"),
        }
        for c in today_cards
        if c.get("kind") == "jd"
    ]
    lit_today = [
        {
            "slug": c["slug"],
            "title": c.get("title"),
            "subtype": c.get("subtype"),
            "writer": c.get("author"),
            "work": c.get("work"),
            "period": c.get("period"),
        }
        for c in today_cards
        if c.get("kind") == "lit"
    ]
    done_slugs = {c["slug"] for d in dates for c in db.cards(d["date"]) if c.get("kind") == "lit"}
    lit_plan = []
    plan_path = os.path.join(config.ROOT, "data", "lit-plan.json")
    if os.path.exists(plan_path):
        with open(plan_path, encoding="utf-8") as fh:
            plan_doc = json.load(fh)
        for t in plan_doc.get("tasks", []):
            lit_plan.append({**t, "done": t.get("slug") in done_slugs})
    lit_pending = [t for t in lit_plan if not t["done"]]

    bw_today = [
        {"slug": c["slug"], "title": c.get("title"), "author": c.get("author"), "work": c.get("work")}
        for c in today_cards
        if c.get("kind") == "bookwall"
    ]
    bw_plan_path = os.path.join(config.ROOT, "data", "bookwall-plan.json")
    bw_books_path = os.path.join(config.ROOT, "data", "bookwall-books.json")
    bw_plan = {}
    if os.path.exists(bw_plan_path):
        with open(bw_plan_path, encoding="utf-8") as fh:
            bw_plan = json.load(fh)
    bw_books = []
    if os.path.exists(bw_books_path):
        with open(bw_books_path, encoding="utf-8") as fh:
            bw_books = json.load(fh)
    bw_done = set(bw_plan.get("done") or [])
    bw_skip = set(bw_plan.get("skipped") or [])
    for d in dates:
        for c in db.cards(d["date"]):
            if c.get("kind") == "bookwall":
                m = re.match(r"^bw-(\d+)-", c["slug"])
                if m:
                    bw_done.add(int(m.group(1)))
    bw_pending = [b for b in bw_books if b["index"] not in bw_done and b["index"] not in bw_skip]
    return json_resp({
        "ok": True,
        "today": date,
        "latest_date": dates[-1]["date"] if dates else None,
        "day_count": len(dates),
        "day": db.day_of(date),
        "today_exists": today_exists,
        "mode": "lit+bookwall",
        "daily_rule": "每天 20 篇：俄国文学深读 10 篇（data/lit-plan.json 40 项打散清单顺序）+ 书墙精读 10 篇（data/bookwall-books.json 1467 本顺序，联网检索书评/内容/解析/百科，搜不到或命中黑名单则跳过并顺延）",
        "lit_count": len(lit_today),
        "lit_today": lit_today,
        "lit_plan": lit_plan,
        "lit_next": lit_pending[0] if lit_pending else None,
        "bookwall_count": len(bw_today),
        "bookwall_today": bw_today,
        "bookwall_total": len(bw_books),
        "bookwall_done": len(bw_done),
        "bookwall_skipped": len(bw_skip),
        "bookwall_quota": int(bw_plan.get("daily_quota") or 10),
        "bookwall_next": bw_pending[:10],
        "jd_count": len(jd_today),
        "jd_today": jd_today,
        "existing_count": next((d["count"] for d in dates if d["date"] == date), 0),
        "unused_themes": pool,
        "rss_seen": seen,
        "sources": sources,
        "blacklist": blacklist.labels(),
    })


@api_bp.route("/fulltext")
@require_auth
def api_fulltext():
    payload, status = crawler.fetch_fulltext(request.args.get("url") or "")
    return json_resp(payload, status)


@api_bp.route("/articles", methods=["POST"])
@require_auth
def api_articles_post():
    try:
        body = request.get_json(force=True, silent=True)
    except Exception:
        body = None
    if body is None:
        return json_resp({"ok": False, "error": "body 需为 JSON"}, 400)

    default_date = config.today_str()
    if isinstance(body, list):
        arts, body_date = body, default_date
    elif isinstance(body, dict) and "articles" in body:
        arts, body_date = body["articles"], body.get("date") or default_date
    else:
        arts, body_date = [body], body.get("date") or default_date

    if not isinstance(arts, list) or not arts:
        return json_resp({"ok": False, "error": "没有可写入的文章"}, 400)

    payload, status = articles.ingest_articles(arts, body_date=body_date, strict_quotes=True)
    return json_resp(payload, status)


@api_bp.route("/articles/<date>/<slug>", methods=["DELETE"])
@require_auth
def api_articles_delete(date: str, slug: str):
    articles.delete_article_everywhere(date, slug)
    return json_resp({"ok": True, "deleted": f"{date}/{slug}"})

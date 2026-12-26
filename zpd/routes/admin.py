"""Admin dashboard UI and management REST API (articles, content themes, blacklist, visual themes)."""
from __future__ import annotations

import json

from flask import Blueprint, render_template, request

from zpd import config, db
from zpd.auth import json_resp, require_auth
from zpd.renderers import jd as jd_renderer
from zpd.services import articles, blacklist, crawler, prompts, themes

admin_bp = Blueprint("admin", __name__)


@admin_bp.route("/admin")
@admin_bp.route("/admin/")
def admin_index():
    return render_template("admin.html", site_name=config.SITE_NAME)


# ============================ Auth & Overview ============================

@admin_bp.route("/api/admin/auth/verify")
@require_auth
def admin_verify():
    return json_resp({"ok": True, "authenticated": True})


@admin_bp.route("/api/admin/overview")
@require_auth
def admin_overview():
    dates = db.list_dates()
    all_themes = themes.list_content_themes()
    unused_themes = [t for t in all_themes if t["status"] == "unused"]
    used_themes = [t for t in all_themes if t["status"] == "used"]
    bl_cats = blacklist.labels()
    bl_kw_count = sum(len(c.get("keywords") or []) for c in bl_cats)

    sources_cfg = crawler.load_sources_config()
    enabled_sources = 0
    total_sources = 0
    for cat in sources_cfg.get("categories", []):
        for src in cat.get("sources", []):
            total_sources += 1
            if src.get("enabled") is not False:
                enabled_sources += 1

    return json_resp({
        "ok": True,
        "stats": {
            "articles_total": db.article_count(),
            "days_total": len(dates),
            "latest_date": dates[-1]["date"] if dates else None,
            "themes_total": len(all_themes),
            "themes_unused": len(unused_themes),
            "themes_used": len(used_themes),
            "blacklist_categories": len(bl_cats),
            "blacklist_keywords": bl_kw_count,
            "sources_enabled": enabled_sources,
            "sources_total": total_sources,
        },
        "domains": config.DEFAULT_DOMAINS,
        "dates": list(reversed(dates)),
        "visual_theme": themes.get_visual_theme(),
    })


# ============================ Articles Management ============================

@admin_bp.route("/api/admin/articles", methods=["GET"])
@require_auth
def admin_articles_list():
    date = (request.args.get("date") or "").strip() or None
    domain = (request.args.get("domain") or "").strip() or None
    kind = (request.args.get("kind") or "").strip() or None
    q = (request.args.get("q") or "").strip() or None
    limit = min(int(request.args.get("limit") or 100), 500)
    offset = max(int(request.args.get("offset") or 0), 0)
    items, total = db.list_articles(date=date, domain=domain, kind=kind, q=q, limit=limit, offset=offset)
    return json_resp({
        "ok": True,
        "items": items,
        "total": total,
        "dates": list(reversed(db.list_dates())),
        "domains": config.DEFAULT_DOMAINS,
    })


@admin_bp.route("/api/admin/articles/<date>/<slug>", methods=["GET"])
@require_auth
def admin_article_detail(date: str, slug: str):
    row = db.get_article(date, slug)
    if not row:
        return json_resp({"ok": False, "error": "文章不存在"}, 404)
    meta = json.loads(row["meta"])
    md_body = ""
    if isinstance(meta.get("prose"), list) and meta["prose"]:
        md_body = jd_renderer.blocks_md(meta["prose"]).strip()
    elif isinstance(meta.get("secs"), list) and meta["secs"]:
        md_body = jd_renderer.body_md(meta["secs"]).strip()
    else:
        md_body = row.get("md") or ""
    return json_resp({
        "ok": True,
        "article": {
            "date": row["date"],
            "slug": row["slug"],
            "seq": row["seq"],
            "kind": row["kind"],
            "page_title": row["page_title"],
            "meta": meta,
            "md": row["md"],
            "md_body": md_body,
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        },
    })


@admin_bp.route("/api/admin/articles", methods=["POST"])
@require_auth
def admin_article_save():
    payload = request.get_json(force=True, silent=True)
    if not isinstance(payload, dict):
        return json_resp({"ok": False, "error": "body 需为 JSON 对象"}, 400)
    try:
        saved = articles.save_admin_article(payload)
        meta = json.loads(saved["meta"]) if saved.get("meta") else {}
        return json_resp({"ok": True, "article": meta})
    except ValueError as exc:
        return json_resp({"ok": False, "error": str(exc)}, 400)
    except Exception as exc:
        return json_resp({"ok": False, "error": f"保存失败: {exc}"}, 500)


@admin_bp.route("/api/admin/articles/<date>/<slug>", methods=["DELETE"])
@require_auth
def admin_article_delete(date: str, slug: str):
    deleted = articles.delete_article_everywhere(date, slug)
    return json_resp({"ok": True, "deleted": deleted, "target": f"{date}/{slug}"})


@admin_bp.route("/api/admin/articles/sync-disk", methods=["POST"])
@require_auth
def admin_articles_sync_disk():
    body = request.get_json(force=True, silent=True) or {}
    overwrite = bool(body.get("overwrite", False))
    result = articles.sync_from_disk(overwrite=overwrite)
    return json_resp({"ok": True, **result})


# ============================ Content Themes Management ============================

@admin_bp.route("/api/admin/themes", methods=["GET"])
@require_auth
def admin_themes_list():
    domain = (request.args.get("domain") or "").strip() or None
    status = (request.args.get("status") or "").strip() or None
    q = (request.args.get("q") or "").strip() or None
    items = themes.list_content_themes(domain=domain, status=status, q=q)
    return json_resp({"ok": True, "items": items, "domains": config.DEFAULT_DOMAINS})


@admin_bp.route("/api/admin/themes", methods=["POST"])
@require_auth
def admin_theme_create():
    payload = request.get_json(force=True, silent=True)
    if not isinstance(payload, dict):
        return json_resp({"ok": False, "error": "body 需为 JSON 对象"}, 400)
    try:
        item = themes.create_content_theme(payload)
        return json_resp({"ok": True, "theme": item}, 201)
    except ValueError as exc:
        return json_resp({"ok": False, "error": str(exc)}, 400)


@admin_bp.route("/api/admin/themes/<int:theme_id>", methods=["PUT"])
@require_auth
def admin_theme_update(theme_id: int):
    payload = request.get_json(force=True, silent=True)
    if not isinstance(payload, dict):
        return json_resp({"ok": False, "error": "body 需为 JSON 对象"}, 400)
    try:
        item = themes.update_content_theme(theme_id, payload)
        if not item:
            return json_resp({"ok": False, "error": "主题不存在"}, 404)
        return json_resp({"ok": True, "theme": item})
    except ValueError as exc:
        return json_resp({"ok": False, "error": str(exc)}, 400)


@admin_bp.route("/api/admin/themes/<int:theme_id>", methods=["DELETE"])
@require_auth
def admin_theme_delete(theme_id: int):
    ok = themes.delete_content_theme(theme_id)
    if not ok:
        return json_resp({"ok": False, "error": "主题不存在"}, 404)
    return json_resp({"ok": True, "deleted": theme_id})


# ============================ Blacklist Management ============================

@admin_bp.route("/api/admin/blacklist", methods=["GET"])
@require_auth
def admin_blacklist_get():
    data = blacklist.load()
    return json_resp({
        "ok": True,
        "version": data.get("version"),
        "updated": data.get("updated"),
        "categories": blacklist.labels(),
    })


@admin_bp.route("/api/admin/blacklist", methods=["POST"])
@require_auth
def admin_blacklist_upsert():
    payload = request.get_json(force=True, silent=True)
    if not isinstance(payload, dict):
        return json_resp({"ok": False, "error": "body 需为 JSON 对象"}, 400)
    kws = payload.get("keywords") or []
    if isinstance(kws, str):
        kws = [k.strip() for k in kws.replace("，", ",").splitlines() for k in k.split(",") if k.strip()]
    try:
        cat = blacklist.upsert_category(payload.get("id", ""), payload.get("name", ""), kws)
        return json_resp({"ok": True, "category": cat})
    except ValueError as exc:
        return json_resp({"ok": False, "error": str(exc)}, 400)


@admin_bp.route("/api/admin/blacklist/<cat_id>", methods=["DELETE"])
@require_auth
def admin_blacklist_delete(cat_id: str):
    ok = blacklist.delete_category(cat_id)
    if not ok:
        return json_resp({"ok": False, "error": "分类不存在"}, 404)
    return json_resp({"ok": True, "deleted": cat_id})


# ============================ Visual Site Theme Management ============================

@admin_bp.route("/api/admin/visual-theme", methods=["GET"])
@require_auth
def admin_visual_theme_get():
    return json_resp({
        "ok": True,
        "current": themes.get_visual_theme(),
        "presets": themes.VISUAL_THEME_PRESETS,
        "allowed_vars": sorted(themes.ALLOWED_CSS_VARS),
    })


@admin_bp.route("/api/admin/visual-theme", methods=["PUT"])
@require_auth
def admin_visual_theme_put():
    payload = request.get_json(force=True, silent=True)
    if not isinstance(payload, dict):
        return json_resp({"ok": False, "error": "body 需为 JSON 对象"}, 400)
    try:
        saved = themes.save_visual_theme(payload)
        return json_resp({"ok": True, "current": saved})
    except ValueError as exc:
        return json_resp({"ok": False, "error": str(exc)}, 400)


# ============================ Prompt Management ============================

@admin_bp.route("/api/admin/prompts", methods=["GET"])
@require_auth
def admin_prompts_list():
    return json_resp({"ok": True, "items": prompts.list_prompts()})


@admin_bp.route("/api/admin/prompts/<prompt_id>", methods=["PUT"])
@require_auth
def admin_prompt_update(prompt_id: str):
    payload = request.get_json(force=True, silent=True)
    if not isinstance(payload, dict):
        return json_resp({"ok": False, "error": "body 需为 JSON 对象"}, 400)
    try:
        saved = prompts.save_prompt(prompt_id, payload.get("content") or "")
        return json_resp({"ok": True, "prompt": saved})
    except ValueError as exc:
        return json_resp({"ok": False, "error": str(exc)}, 400)

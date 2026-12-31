"""Public site routes (homepage, archive, articles, markdown, static assets, dynamic theme CSS)."""
from __future__ import annotations

import html
import os
import re

from flask import Blueprint, Response, abort, request, send_from_directory

from zpd import config, db
from zpd.renderers.common import inject_theme_css
from zpd.renderers.pages import render_archive, render_index
from zpd.services import prompts, themes

pages_bp = Blueprint("pages", __name__)


@pages_bp.route("/")
@pages_bp.route("/index.html")
def route_index():
    date = db.latest_date()
    if not date:
        return Response(
            "<h1>暂无内容</h1><p><a href='/admin'>前往管理后台</a></p>",
            status=200,
            mimetype="text/html; charset=utf-8",
        )
    html_text = render_index(date)
    return Response(html_text or "<h1>暂无内容</h1>", mimetype="text/html; charset=utf-8")


@pages_bp.route("/archive.html")
def route_archive():
    return Response(render_archive(), mimetype="text/html; charset=utf-8")


@pages_bp.route("/bookwall.html")
def route_bookwall():
    fp = os.path.join(config.ROOT, "bookwall.html")
    if not os.path.exists(fp):
        abort(404)
    with open(fp, encoding="utf-8") as fh:
        return Response(fh.read(), mimetype="text/html; charset=utf-8")


@pages_bp.route("/articles/<date>/<slug>.html")
def route_article(date: str, slug: str):
    row = db.get_article(date, slug)
    if row and row.get("page_html"):
        return Response(inject_theme_css(row["page_html"]), mimetype="text/html; charset=utf-8")
    fp = os.path.join(config.ARTICLES_DIR, date, slug + ".html")
    if os.path.exists(fp):
        with open(fp, encoding="utf-8") as fh:
            return Response(inject_theme_css(fh.read()), mimetype="text/html; charset=utf-8")
    abort(404)


@pages_bp.route("/md/<date>/<slug>.md")
def route_md(date: str, slug: str):
    row = db.get_article(date, slug)
    text = row["md"] if row and row.get("md") else None
    if text is None:
        fp = os.path.join(config.MD_DIR, date, slug + ".md")
        if os.path.exists(fp):
            with open(fp, encoding="utf-8") as fh:
                text = fh.read()
    if text is None:
        abort(404)
    return Response(text, mimetype="text/markdown; charset=utf-8")


@pages_bp.route("/prompt.html")
@pages_bp.route("/about.html")
def route_static_pages():
    name = request.path.lstrip("/")
    fp = os.path.join(config.ROOT, name)
    if not os.path.exists(fp):
        abort(404)
    with open(fp, encoding="utf-8") as fh:
        content = fh.read()
    if name == "prompt.html":
        live_prompt = prompts.get_prompt("daily-editor")
        if live_prompt and live_prompt.get("content"):
            escaped = html.escape(live_prompt["content"].strip(), quote=False)
            content = re.sub(
                r'(<div class="prompt-text">).*?(</div>)',
                lambda m: m.group(1) + escaped + m.group(2),
                content,
                count=1,
                flags=re.S,
            )
    return Response(inject_theme_css(content), mimetype="text/html; charset=utf-8")


@pages_bp.route("/assets/theme.css")
def route_theme_css():
    resp = Response(themes.render_theme_css(), mimetype="text/css; charset=utf-8")
    resp.headers["Cache-Control"] = "no-cache, max-age=0"
    return resp


@pages_bp.route("/assets/<path:filename>")
def route_assets(filename: str):
    return send_from_directory(config.ASSETS_DIR, filename)

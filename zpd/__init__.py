"""ZPD·DAILY Flask application factory."""
from __future__ import annotations

import os

from flask import Flask

from zpd import db
from zpd.routes.admin import admin_bp
from zpd.routes.api import api_bp
from zpd.routes.pages import pages_bp
from zpd.services import articles, themes


def create_app(bootstrap_disk: bool = True) -> Flask:
    """Create and configure the ZPD·DAILY Flask application."""
    tpl_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "templates")
    app = Flask(__name__, template_folder=tpl_dir)

    db.init_db()
    if bootstrap_disk and db.article_count() == 0:
        articles.sync_from_disk(overwrite=False)
    themes.bootstrap_themes()

    app.register_blueprint(pages_bp)
    app.register_blueprint(api_bp)
    app.register_blueprint(admin_bp)
    return app

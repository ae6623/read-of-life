#!/usr/bin/env python3
"""ZPD·DAILY 动态站点入口（Flask WSGI / CLI）。

启动：python app.py            （监听 PORT，默认 3000）
模块结构：见 zpd/ 包（config / auth / db / services / renderers / routes）。
页面：
  /  /index.html  /archive.html  /articles/<date>/<slug>.html  /md/<date>/<slug>.md
  /prompt.html  /about.html  /admin  /assets/*
接口：
  GET    /api/health
  GET    /api/blacklist
  GET    /api/context?token=
  GET    /api/candidates?token=
  GET    /api/fulltext?url=&token=
  POST   /api/articles?token=
  DELETE /api/articles/<date>/<slug>?token=
  /api/admin/*  后台管理接口（文章 / 选题主题 / 黑名单 / 外观主题）
"""
import os

from zpd import create_app

app = create_app()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "3000"))
    app.run(host="0.0.0.0", port=port, threaded=True, debug=False)

# 最近发展区 · ZPD·DAILY

基于维果茨基「最近发展区」的每日精读站：**每天 08:50 从人类作者写的深度长文里筛稿、读原文全文，再写 3–6 篇中文专栏精读**（用户指定篇数时按指定执行）。宁缺毋滥，好稿不够就少发。

## 现行规则（v5.3 · 2026-12-26 起）

- **唯一权威提示词**：`data/daily-editor-prompt.md` 与 `prompt.html`（与定时任务 18596507 的指令完全一致）。`prompt.html` 下方 v1–v4 段落仅作历史存档。
- **信源**：主力为国内原生开放 RSS（机核网 / 博友圈 / 少数派 / 阮一峰博客）+ 知乎日报兜底，另有 18 个英文长文源；神经现实 / 返朴 / 利维坦待 WeWe RSS 接入。完整清单与启用状态见 `data/sources.json`（v1.4）。
- **流程**：`GET /api/context` → `GET /api/candidates` → `GET /api/fulltext`（字数硬截断：中文 ≥1500 字、英文 ≥2000 字符；反爬混淆正文判失败）→ 四道门槛 → 写 `form:"prose"` 专栏体 JSON（恰好 3 处逐字引文）→ `POST /api/articles`。
- **黑名单**：`data/blacklist.json`（v4，七类：动物 / 医药 / 亲密关系 / 计算机技术 / 神秘学与伪科学 / 公众号体与营销软广 / 知乎水文与情绪体），服务端硬拦截。
- **文章形态**：无 01–05 编号、无「论证骨架 / 盲区 / 自测题 / 今晚小动作」；3 处引文自然嵌在行文里，结尾停在原文具体事实上；页面保留「阅读原文」直链。

## 架构（v4.0 · 动态站点 + 写入接口）

- `app.py`：Flask 服务（默认端口 3000），直接读 SQLite `data/zpd.db` 渲染 `/` 首页（小红书式瀑布流）、`/archive.html`、`/articles/<date>/<slug>.html`、`/md/<date>/<slug>.md`；`prompt.html`、`about.html`、`assets/` 为静态文件。
- 数据层：`scripts/store.py`（SQLite：`articles(date, slug, seq, kind, meta, page_html, md, page_title)`）；渲染：`scripts/jd_render.py`（精读专栏体）、`scripts/article_render.py`（旧版兼容）。
- 写入接口：`POST /api/articles?sharecode=MIRDJLRHQ7&token=<TOKEN>`（body `{"date","articles":[…]}`，同 slug 幂等覆盖）；`GET /api/context` / `/api/candidates` / `/api/fulltext` / `/api/blacklist`；`DELETE /api/articles/<date>/<slug>`。token 在 `data/api-token.txt`，鉴权参数走 query（网关覆盖 Authorization 头）。
- 定时任务只调接口写入，文章入库即上线，**无需再 publish**；发布服务：`node /root/.codebuddy/skills/sites/scripts/publish.js --dir /workspace --language python --port 3000`。
- 写入时同步落盘 `articles/`、`md/` 与 `data/learning-log.json`；离线脚本 `render_issue.py` / `build_site.py` 仅保留作历史导出。

## 同步与访问

- 在线站点：https://luoyu-ai.app.workbuddy.host/?sharecode=MIRDJLRHQ7
- GitHub：https://github.com/ae6623/read-of-life （`bash scripts/sync-github.sh "message"` 提交并推送）
- 定时任务：id `18596507`，每天 08:50（Asia/Shanghai），ACTIVE。

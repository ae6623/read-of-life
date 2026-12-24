# 最近发展区 · ZPD·DAILY

基于维果茨基「最近发展区」（ZPD）的每日高维认知网站：**每天 08:50 更新 24–25 篇、两个系列**：系列一「每日六问」（六板块 × 36 个根本问题，每天每板块 1 篇）+ 系列二「每日十八源」（18 个 RSS 订阅，每个订阅每天 1 篇）——时间与宇宙、生命与自我、文化与思维、文明与未来、心灵与关系、思想与方法。每篇只回答一个根本问题：不写公式、不写代码，用具体案例、反问与跨学科互照，把「已掌握」推到「经引导可达」，并在文末用 3 道具体可回答的自测题检验理解。


## 架构（v4.0 · 动态站点 + 写入接口）

- `app.py`：Flask 服务（默认端口 3000），直接读 SQLite `data/zpd.db` 渲染 `/` 首页（小红书式瀑布流）、`/archive.html`、`/articles/<date>/<slug>.html`、`/md/<date>/<slug>.md`；`prompt.html`、`about.html`、`assets/` 为静态文件。
- 数据层：`scripts/store.py`（SQLite：`articles(date, slug, seq, kind, meta, page_html, md, page_title)`）；渲染：`scripts/article_render.py`（复用 `scripts/render_issue.py` 模板）。
- 写入接口：`POST /api/articles?sharecode=MIRDJLRHQ7&token=<TOKEN>`（body `{"date","articles":[…]}`，同 slug 幂等覆盖）；上下文 `GET /api/context`；候选源 `GET /api/candidates`；鉴权 token 在 `data/api-token.txt`。
- 定时任务只调接口写入，文章入库后站点立刻生效，**无需再 publish**；发布服务：`node /root/.codebuddy/skills/sites/scripts/publish.js --dir /workspace --language python --port 3000`。
- 兼容：写入时仍同步落盘 `articles/`、`md/` 与 `data/learning-log.json`，原有静态脚本 `render_issue.py` / `build_site.py` 保留作导出与 GitHub 归档。

- 在线站点：<https://luoyu-ai.app.workbuddy.host/?sharecode=MIRDJLRHQ7>
- 提示词页（后续产出必读）：`prompt.html`
- 今日刊：`index.html`（系列一 `#s36` + 系列二 `#rss` 两个分区）；往期：`archive.html`；单篇：`articles/YYYY-MM-DD/<slug>.html`（`s36-0N` / `rss-NN-<source>`）；Markdown 版：`md/YYYY-MM-DD/<slug>.md`
- 信源配置：`data/sources.json`（18 个 RSS）；抓取缓存：`data/rss/`；日内容源：`data/issues/YYYY-MM-DD/*.json`
- 方法说明：`about.html`
- 数据：`data/learning-log.json`（主题池 / 已写主题 / 去重词 / 候选）、`data/profile.md`、`data/generator-guide.md`、`data/article-template.html`
- 样式与脚本：`assets/style.css`（暗色墨绿主题）、`assets/app.js`（阅读进度条）

## 每日流程

1. 读取 `prompt.html` → `data/generator-guide.md` → `data/profile.md` → `data/learning-log.json`。
2. `python3 scripts/fetch_rss.py` 抓 18 个 RSS；从 `theme_pool` 选六板块各 1 个未用主题（6 篇）+ 每源最新未用文章各写 1 篇（18 篇），当日 JSON 写入 `data/issues/<TODAY>/`。
3. `python3 scripts/render_issue.py <TODAY>` 渲染 `articles/<TODAY>/` 与 `md/<TODAY>/`；`python3 scripts/build_site.py <TODAY>` 生成 `index.html` 与 `archive.html`。
4. 校验结构与来源链接；发布站点并推送仓库：
   ```bash
   node /root/.codebuddy/skills/sites/scripts/publish.js --dir /workspace
   bash /workspace/scripts/sync-github.sh "daily: YYYY-MM-DD (5 pieces)"
   ```

## 内容红线

- 不写数学公式、不写代码与技术开发/架构/运维/产品方案、不出现工程项目案例。
- 所有关键事实、年份、数字、引文必须挂真实可核实来源（原始论文 DOI、SEP/IEP、经典原著、权威百科/官方数据）；不编造链接、DOI 或引文。
- 每篇 3 道题必须具体、可回答、非开放性，答案要点讲清因果。

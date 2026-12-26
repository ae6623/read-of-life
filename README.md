# 最近发展区 · ZPD·DAILY

基于维果茨基「最近发展区」的每日精读站：**每天 08:50 从人类作者写的深度长文里筛稿、读原文全文，再写 3–6 篇中文专栏精读**（用户指定篇数时按指定执行）。宁缺毋滥，好稿不够就少发。

## 现行编辑规则（v6.0 · 2026-12-26 升级）

- **唯一权威提示词**：`data/daily-editor-prompt.md`（v6.0，公开页 `/prompt.html` 实时同步读取本文件；配套二轮去 AI 味终审提示词见 `data/prompt-humanize-gemini.md`，均可在管理后台 `/admin` 在线微调与复制）。`prompt.html` 下方 v1–v4 段落仅作历史存档。
- **信源与多样性**：主力为国内原生开放 RSS（机核网 / 博友圈 / 少数派 / 阮一峰博客）+ 知乎日报兜底，另有 18 个英文长文源；常规每日生产**同一信源最多入选 1 篇**。完整清单与启用状态见 `data/sources.json`（v1.4）。
- **采编与四维评分流程**：`GET /api/context` → `GET /api/candidates` → `GET /api/fulltext`（字数硬截断：中文 ≥1500 字、英文 ≥2000 字符；反爬混淆正文判失败）→ **四维打分（认知增量 / 论证锐度 / 证据硬度 / 引文与思辨空间，总分 ≥ 7.5/10 才入选）** → 内部精读拆解卡 → 写 `form:"prose"` 专栏体 JSON（恰好 3 处高密度逐字引文）→ `POST /api/articles`。
- **黑名单与低质样本淘汰**：`data/blacklist.json`（v4.1，八类服务端硬拦截，含「恐怖与遗骸」），并明确硬淘汰轻心理自助、个人读书报账/年度总结流水账、纯名言抒情散文。
- **文章形态**：问题驱动、拆解机制、倒数第 1–2 段自然写入批判边界；禁用「他先说了 / 他又举了」复述腔、「是全文的支点 / 把 X 改写成 Y」套话批注及「作者没站台 / 留着分寸」软结尾；页面保留「阅读原文」直链。

## 模块化架构（v5.4）

服务端已从单文件 `app.py` 重构为清晰的模块化包 `zpd/`，数据层、业务服务、渲染器与路由分层解耦；`app.py` 与 `scripts/*.py` 保持向后兼容。

```text
read-of-life/
├── app.py                      # 轻量入口（调用 zpd.create_app()，默认端口 3000）
├── requirements.txt            # Python 依赖清单
├── zpd/                        # 核心应用包
│   ├── __init__.py             # Flask 应用工厂（初始化 DB、首次启动自动导入磁盘文章、注册蓝图）
│   ├── config.py               # 路径、时区、六大板块与环境变量配置
│   ├── auth.py                 # Token 读写与鉴权装饰器（兼容 query / X-ZPD-Token / Bearer）
│   ├── db.py                   # SQLite 存储层（articles / themes / settings 三表 CRUD）
│   ├── services/               # 业务逻辑层
│   │   ├── articles.py         # 文章入库、后台编辑重渲染、双写落盘、磁盘历史文章自动同步
│   │   ├── themes.py           # 选题主题池管理 + 站点外观主题预设与动态 CSS 变量生成
│   │   ├── blacklist.py        # 主题黑名单加载、校验与增删改
│   │   ├── prompts.py          # 提示词文档读取与在线编辑管理
│   │   ├── crawler.py          # RSS 候选抓取、跳转还原、全文抽取与缓存
│   │   └── learning_log.py     # data/learning-log.json 同步工具
│   ├── renderers/              # 视图与模板渲染层
│   │   ├── common.py           # 公共页头/页脚、转义、瀑布流卡片、动态主题 CSS 注入
│   │   ├── jd.py               # 每日精读（prose / sections）HTML + Markdown 渲染器
│   │   ├── legacy.py           # 兼容旧版 s36 / rss 文章渲染器
│   │   └── pages.py            # 动态首页（小红书式瀑布流）与往期归档渲染器
│   ├── routes/                 # Flask Blueprints
│   │   ├── pages.py            # 公开页面（/, /archive.html, /articles/*, /md/*, /assets/theme.css）
│   │   ├── api.py              # 自动化采编接口（/api/health, /api/context, /api/candidates 等）
│   │   └── admin.py            # 管理后台页面（/admin）与后台管理 REST API（/api/admin/*）
│   └── templates/
│       └── admin.html          # 管理后台页面模板
├── assets/                     # 前端静态资源
│   ├── style.css               # 主站纸感编辑风样式（全站颜色走 CSS 变量）
│   ├── app.js / feed.js        # 阅读进度条、延迟反馈模拟器、首页频道筛选
│   └── admin.css / admin.js    # 管理后台独立样式与交互逻辑（零构建纯原生 JS）
├── scripts/                    # 向后兼容的 CLI 工具与同步脚本（委托至 zpd 包）
├── tests/                      # 自动化测试套件（unittest + Flask test_client）
├── data/                       # 配置文件、提示词、信源清单、黑名单、SQLite 库（忽略入库）
├── articles/                   # 落盘 HTML 文章归档（按 YYYY-MM-DD 分目录）
└── md/                         # 落盘 Markdown 文章归档（按 YYYY-MM-DD 分目录）
```

## 管理后台（`/admin`）

访问 `/admin`（或在主站顶部导航点击「管理后台」）即可进入后台控制台，使用 `data/api-token.txt` 或环境变量 `ZPD_API_TOKEN` 中的令牌登录（也支持直接访问 `/admin?token=<TOKEN>`）：

- **仪表盘概览**：查看已发布文章数、收录天数、选题池状态、黑名单词数、启用信源数与按日期归档；支持一键**「从磁盘同步文章到数据库」**（克隆仓库或新环境部署后可秒级导入 `articles/` 与 `md/` 历史文章）。
- **文章管理**：按关键词、日期、六大板块、类型（`jd` / `s36` / `rss`）检索；支持在线**新建与编辑文章**（Markdown 段落 + 引文块自动渲染为精读 HTML 与 MD，并同步更新 SQLite、磁盘文件与 `learning-log.json`）、一键预览网页版/Markdown、删除文章。
- **选题主题池**：按六大板块管理选题主题（新建、编辑、调整优先级、标记 `unused` 待写 / `used` 已写 / `archived` 已归档、删除），自动同步至 `/api/context` 的 `unused_themes` 与 `data/learning-log.json`。
- **主题黑名单**：可视化查看并编辑各拦截分类及关键词，支持新增或删除分类，保存后立即对采编接口生效。
- **提示词管理**：直接查看、微调、保存与一键复制 `daily-editor-prompt.md`（v6.0）、`prompt-humanize-gemini.md`（二轮去 AI 味润色）与 `profile.md`，保存后 `/prompt.html` 自动同步。
- **站点外观主题**：内置 4 套编辑风格配色预设（**墨绿夜色纸感 [默认]** / **宣纸晨光 [浅色]** / **靛蓝书房** / **赭石古籍**），支持可视化自定义核心 CSS 变量与首页导语，通过 `/assets/theme.css` 动态下发并即时生效于全站页面。

## 接口速查

鉴权令牌位于 `data/api-token.txt`（可通过 `ZPD_API_TOKEN` 覆盖），支持 `?token=<TOKEN>`（兼容网关覆盖 `Authorization` 头）或 `X-ZPD-Token` 请求头。

### 公开与自动化采编接口

| 方法 | 路径 | 鉴权 | 说明 |
| --- | --- | --- | --- |
| `GET` | `/api/health` | 否 | 健康检查（返回收录天数、文章数与最新日期） |
| `GET` | `/api/blacklist` | 否 | 获取现行主题黑名单规则 |
| `GET` / `POST` | `/api/context` | 是 | 今日上下文（未用主题池、已见链接、信源配置、天数） |
| `GET` | `/api/candidates` | 是 | 并发抓取启用信源最新条目并过滤已见/黑名单 |
| `GET` | `/api/fulltext?url=` | 是 | 抓取原文并抽取正文（含缓存、字数门槛与反爬检测） |
| `POST` | `/api/articles` | 是 | 批量写入文章（`{"date","articles":[…]}`，同 slug 幂等覆盖） |
| `DELETE` | `/api/articles/<date>/<slug>` | 是 | 删除指定文章（同步移除 DB 与磁盘文件） |

### 后台管理接口（`/api/admin/*`，均需鉴权）

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `GET` | `/api/admin/auth/verify` | 验证后台登录 Token |
| `GET` | `/api/admin/overview` | 仪表盘统计、日期汇总与当前视觉主题 |
| `GET` / `POST` | `/api/admin/articles` | 检索文章列表 / 创建或更新文章并重渲染 |
| `GET` / `DELETE` | `/api/admin/articles/<date>/<slug>` | 获取单篇详情（含可编辑正文）/ 删除文章 |
| `POST` | `/api/admin/articles/sync-disk` | 将磁盘 `articles/` 与 `md/` 历史文章导入 SQLite |
| `GET` / `POST` | `/api/admin/themes` | 获取选题主题池 / 新增选题主题 |
| `PUT` / `DELETE` | `/api/admin/themes/<id>` | 更新主题内容或状态 / 删除主题 |
| `GET` / `POST` | `/api/admin/blacklist` | 获取黑名单 / 新增或更新拦截分类 |
| `DELETE` | `/api/admin/blacklist/<cat_id>` | 删除指定黑名单分类 |
| `GET` / `PUT` | `/api/admin/visual-theme` | 获取或更新站点外观主题预设与自定义 CSS 变量 |
| `GET` / `PUT` | `/api/admin/prompts` / `/api/admin/prompts/<id>` | 查看或在线保存提示词文档（保存后 `/prompt.html` 实时同步） |

## 本地运行与测试

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 启动动态站点（默认监听 3000 端口，首次启动自动从 articles/ 导入历史文章）
python app.py

# 3. 运行自动化测试
python -m unittest discover -s tests -v
```

常用环境变量：
- `PORT`：监听端口（默认 `3000`）
- `ZPD_API_TOKEN`：覆盖 `data/api-token.txt` 中的 API/后台令牌
- `ZPD_DB`：自定义 SQLite 数据库路径（默认 `data/zpd.db`）
- `ZPD_LOG`：自定义学习档案路径（默认 `data/learning-log.json`）
- `ZPD_BLACKLIST`：自定义黑名单文件路径（默认 `data/blacklist.json`）

## 同步与线上部署

- 在线站点：https://luoyu-ai.app.workbuddy.host/?sharecode=MIRDJLRHQ7
- 定时任务：id `18596507`，每天 08:50（Asia/Shanghai），ACTIVE（仅调接口写入，文章入库即上线，**无需再 publish**）。
- 发布服务：`node /root/.codebuddy/skills/sites/scripts/publish.js --dir /workspace --language python --port 3000`
- GitHub：https://github.com/ae6623/read-of-life （`bash scripts/sync-github.sh "message"` 提交并推送）

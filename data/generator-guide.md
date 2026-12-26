# 每日生成指南 · generator-guide（v2.1 · 历史存档，已废止）

> **本文件已停止执行（v5.3 起）。** 现行唯一权威提示词见 `data/daily-editor-prompt.md` 与 `prompt.html`（与自动任务 18596507 同步）。v5 起不再按「每天 5 篇 / 24 篇」配额生产，改为从原文全文筛稿写 3–6 篇专栏体精读。以下 v2.1 内容仅作历史参考。

---

# 每日生成指南 · generator-guide（v2.1 · 2026-12-23）

每天 08:50（Asia/Shanghai）的定时任务按本指南生产 **5 篇**高维认知文章（人文 × 科学：时间、宇宙、人生、命运、生死、记忆、语言、文化、文明、未来……），并更新站点。
**所有文件都在 `/workspace`。** 读取顺序：`prompt.html` → 本文件 → `data/profile.md` → `data/learning-log.json` → `index.html` 与 `data/article-template.html`。规则冲突时以 `prompt.html` 为准。

> **方向红线（每一篇都适用）**
> 不写任何数学公式、不写代码/技术开发/架构/运维/产品方案、不出现工程项目案例；科学只做「硬事实 + 白话解释 + 诚实的比喻边界」，落点始终是人的处境与活法。不使用 `.sim` / 互动模拟器 / 内联脚本。

---

---

## v3.0（2026-12-23 起）两系列结构与脚本流程（优先于下文 v2 步骤）

- **系列一 · 每日六问**：从 `data/learning-log.json` 的 `theme_pool`（status=unused）里按六个板块各选 1 个主题，每天 6 篇；写入 `data/issues/<TODAY>/s36-0N.json`（seq 1..6）。
- **系列二 · 每日十八源**：`python3 scripts/fetch_rss.py` 抓取 `data/sources.json` 的 18 个 RSS；读 `data/rss/<id>.json` 取最新且未在 `learning-log.json` 的 `rss_seen` 里出现过的条目（跳过则取次新），每源 1 篇；写入 `data/issues/<TODAY>/rss-NN-<id>.json`（seq 7 起，`kind:"rss"`，带 `source/src_title/src_url`）。
- **渲染与成站**：`python3 scripts/render_issue.py <TODAY>` 生成 `articles/<TODAY>/<slug>.html` 与 `md/<TODAY>/<slug>.md`；`python3 scripts/build_site.py <TODAY>` 生成 `index.html`（两系列分区）与 `archive.html`。
- **学习档案**：`data/learning-log.json` 追加 `topics`（s36）、`rss_topics`（18 条）、`rss_seen`，标记 `theme_pool` used，`day_count/updated` 更新。
- **单篇 JSON 字段**：`slug, seq, kind, source, src_title, src_url, domain, theme, title, subtitle, lead, read, zpd[3], note, core, secs[{no,t,blocks:[{p}|{h3}|{q}|{case}|{box}|{bridge}]}], quiz[[qno,(qtitle),stem,ans]x3], refs[[text,url,kind]], tags[]`。示例见 `data/issues/2026-12-23/*.json`。
- 单篇质量要求不变：≥1 `.case`、≥2 `.keyquote`（或至少 1）、1 `.keybox`、1 `.bridge`（≥3 领域）、#quiz 恰 3 题、≥4 条可核实来源；不写公式/代码/工程案例。


## 0. 幂等检查（先做）

运行 `date +%F` 得到 `TODAY`。若 `data/learning-log.json` 的 `topics` 里已有 **5 条** `date == TODAY` 的记录，**说明今天已产出，直接结束**，只报告「今日已存在，跳过」。

## 1. 选题：5 篇 · 5 个方向 · 都在最近发展区（ZPD）里

- 读 `learning-log.json` 的 `theme_pool`（6 板块 × 6 主题），只选 `status == "unused"` 的主题。
- **每天选 5 个不同主题**：尽量分属 5 个不同板块（至少 4 个）；同一板块同一天不超过 2 篇；相邻两天不重复同一主题；避开 `avoid_keywords`（换皮也算重复）。
- 优先使用 `next_candidates` 中的方向；不合适可替换，但必须来自未用主题或新增主题。
- 若某板块未用主题不足 2 个，补 1 个真正的新主题（新问题，不是换名字），写回 `theme_pool`。
- 每篇只回答一个根本问题，用一个有画面、有悬念的标题把它问出来（例：记忆与自我 → 你，是你记得的那个人吗？）。
- **难度层级**：默认 **L2（引导可达）**。
  - 连续 2 天 L2 且 `mastery` 均 ≥ 3 → 次日升 **L3**：思辨密度更高，引入对立观点、做正反辨析。
  - 上一批 `mastery` ≤ 1 → 留 L2 或降 **L1**：更叙事、更多故事与画面、更少抽象概念。
  - L1 / L2 / L3 都必须在 ZPD 内：从读者日常经验与好奇进入，经案例、反问、跨学科互照可读懂；不选纯专业前沿，也不炒冷饭。
- **螺旋复现**：旧主题 `mastery` ≤ 1 或为空且已过 ≥ 4 天，可换更深/更生活的入口重写，`spiral: true`，关键词标注「复现」。

## 2. 写作：单篇硬性质量清单（每篇都要满足）

字数 **1800–2800 中文字**；简体中文；`<title>` 格式：`0X · {{标题}} · 最近发展区 ZPD·DAILY 第 {{NNN}} 天`。

**必须包含（缺一不可）：**
1. `.lead` 导语：以一个具体场景 / 故事 / 问题开头（不要以标点或数字开头），直接抛出一个让人想读下去的「傻问题」。
2. **5 个编号章节**：`<h2 id="s1"><span class="no">01</span>标题</h2>`，编号两位连续（s1–s4 推进论证，s5 为「那么，怎么活」）。
3. 至少 1 个 `.case`（`.tag` 写领域：文学 / 历史 / 科学实验 / 人物 / 人类学…），要具体：人名、情节、年份或数据，可核实。
4. 至少 2 个 `.keyquote` 反问（放在转折处，真能让人停顿）。
5. 1 个 `.keybox`「核心命题」：**纯文字**（可带 `<strong>`），把全篇洞见压成两三句可以带走的话；**不得放公式 / 算式 / 代码**。
6. 1 个 `.bridge`「跨学科联想」：≥3 个领域（如 物理 × 文学 × 哲学 × 宗教 × 艺术），彼此**互相对照**（不是简单并列）。
7. 最后一节 `s5` 收束到「**那么，怎么活**」：1–3 个姿态或行动，落回日常。
8. `#quiz` 章节（`id="quiz"`，`s6` 编号）+ `.quiz` 容器里**恰好 3 道题**：每题结构 `.q` → `.qno`（`Q1 · 概念辨析` / `Q2 · 原理应用` / `Q3 · 迁移与辨析`）→ `.qtitle` → `<p>` 题干 → `<textarea>` → `<details><summary>对照参考要点</summary><div class="ans">…</div></details>`。三题必须**具体、可回答、非开放性**，有可核对答案、能判对错；答案要点写明「为什么」，讲清因果；三题合起来检验本篇核心原理。
9. `.logstrip` 学习档案条：今日覆盖主题、难度、今日第 X / 5 篇、今日累计主题 5 个、今日自测题 15 道、明日候选、tags。
10. `.refs` 参考文献 **≥ 6 条**（建议 8–10 条），**全部真实可核实**；文中 `[n]` 角标与 `id="refN"` 一一对应；`target="_blank" rel="noopener"`。
11. `.issue-nav` 底部导航：上一篇 / 第 0X / 05 篇 / 下一篇（或回到今日目录）。

**文风**：有画面、有节奏、有思想密度；短段落；可用第二人称；比喻新鲜且说清边界（“这只是比喻，物理上并非如此”）；不堆术语、不喊口号、不写鸡汤句式；每节都要推进论证，而不是换着说法重复。

## 3. 事实与来源（硬性）

- 只写能核实的事实与观点。关键论断（人物、年份、实验结论、比例数字、经典引文）必须挂来源。
- 来源优先级：**原始论文 DOI**（`https://doi.org/…`）、**SEP / IEP**、**经典原著**（Perseus、ctext.org、Gutenberg、Standard Ebooks）、**权威著作与百科**、NASA/ESA 等官方数据；少用普通网页。
- 中文古籍引文要准确：篇名、原句核对（可对照 ctext.org）；西文引文注明作者、年份、出处。
- 写作前用 WebSearch / WebFetch 核实最关键的 1–3 条来源与数字；不确定的数字宁可删掉，改定性表述。**绝不编造链接、DOI、引文或数据。**
- 参考条目格式：`作者 (年份). <em>标题</em>. 出处. <a href="…" target="_blank" rel="noopener">链接</a> <span class="src-type">原始论文|哲学百科|古典原著|著作|权威百科</span>`。

## 4. 文件更新步骤（按顺序）

先记下：`TODAY=$(date +%F)`；`D=$(python3 -c "import json;d=json.load(open('/workspace/data/learning-log.json'));print(d['day_count'])")`；`N=$((D+1))`；`NNN` 三位补零（第 001 天 → 第 002 天写作 `002`）。

1. **写 5 个单篇页面**：`/workspace/articles/${TODAY}/01.html` … `05.html`（文章按日期建目录 `articles/YYYY-MM-DD/`），按 `data/article-template.html` 骨架：
   - 资源路径用 `../../assets/…`；站内导航用 `../../index.html` 等；同日上下篇链接写同目录文件名（如 `02.html`）；页眉 `DAY {{NNN}} · DATE`；`meta-row` 含「第 NNN 天 · 0X/05」。
   - masthead 的 kicker：`ZPD·DAILY — 第 {{NNN}} 天 · 第 0X 篇 / 共 5 篇`；`h1` 可拆行并带 `<span class="accent">`。
   - 每个文章含 `zpd-card`（已掌握 / 今日可达 / 暂不要求 + note）、`toc`（s1–s5 与 quiz 锚点一一对应）、正文、quiz、`.logstrip`、`.issue-nav`、`.refs`、footer（含 GitHub 仓库链接）、`../../assets/app.js`。
2. **重写 `/workspace/index.html`** 为今日刊：
   - masthead：kicker「每天 5 篇，五个方向，各走半步」、h1、subtitle、meta-row（第 NNN 天 / 日期 / 今日 5 篇 / 合计约 X 分钟）。
   - `zpd-card`：写「5 篇合读」的已掌握 / 今日可达 / 暂不要求 + 一句 note。
   - `issue-grid`：5 张 `<a class="piece" href="articles/${TODAY}/0X.html">`，01 加 `featured`；每张含 `.piece-no`（0X / 05）、`.piece-tag`（板块）、`<h2>` 标题、`.p-question` 一句话问题、`.p-core` 核心命题、`.piece-tags` 3–5 个标签、`.piece-read`（约 X 分钟 · 阅读 →）。
   - `daily-note`：今日怎么读 / 为什么是这五篇 / 明天 08:50 的候选（链接 `prompt.html`、`about.html`、`archive.html`、GitHub）。
3. **更新 `/workspace/archive.html`**：在 `<ol class="entries" id="entries">` 顶部插入今日日期分组 `<div class="issue-head"><h2>YYYY.MM.DD · 第 NNN 天</h2><span class="mono">5 PIECES · ZPD Lx · 方向关键词</span></div>` 与 5 条 `.entry`（`<div class="d">0X / 05<small>板块</small></div>`、标题链接、摘要、标签、阅读 →）；更新顶栏 `#archiveCount` 为 `共 N 天 · 5N 篇`；更新 `.empty-note` 下一期提示。
4. **更新 `data/learning-log.json`**（合法 JSON，UTF-8，2 空格缩进）：
   - `day_count` +1、`streak` +1、`updated` = TODAY。
   - `topics` 追加 5 条：`{"day": N, "date": TODAY, "slot": 1–5, "title": "…", "theme": "…", "domain": "…", "keywords": [10–15 个], "level": "L2", "mastery": null, "file": "articles/TODAY/0X.html", "quiz_count": 3, "sources_count": M, "spiral": false}`。
   - 把本日使用的 5 个 `theme_pool` 条目标 `"status": "used"`, `"date": TODAY`, `"file": "…"`；某板块不足 2 个未用主题时补 1 个新条目 `"status":"unused"`。
   - 新关键词并入 `avoid_keywords`（去重）；`next_candidates` 换成新的 5–6 条（来自未用主题）。
   - 不改旧条目的 `mastery`（除非读者明确反馈了自测结果）。
5. **生成 Markdown 备份**：运行 `python3 /workspace/scripts/html2md.py ${TODAY}`，读取 `learning-log.json` 当日 5 条 topics，把 5 篇写入 `/workspace/md/${TODAY}/01.md` … `05.md`（按日期分目录，与 `articles/${TODAY}/` 一一对应）。
6. `about.html` / `prompt.html` 通常不改；`prompt.html` 仅在规则升级时修改并更新版本号、日期，同时改本文件。
7. **同步线上与仓库（尽力而为）**：
   - 发布：`node /root/.codebuddy/skills/sites/scripts/publish.js --dir /workspace`
   - 仓库：`bash /workspace/scripts/sync-github.sh "daily: ${TODAY} (5 pieces)"`
   - 任一步失败都不影响本地页面，但要在汇报中写明失败原因。

## 5. 校验（结束前必跑）

```bash
cd /workspace
python3 -m json.tool data/learning-log.json > /dev/null && echo JSON_OK
python3 scripts/html2md.py "$(date +%F)"
for f in articles/$(date +%F)/0*.html; do
  echo "$f q=$(grep -c 'class=\"q\"' "$f") refs=$(grep -c 'id=\"ref' "$f") ph=$(grep -c '{{' "$f") sim=$(grep -c 'class=\"sim\"' "$f")"
done
grep -c 'class=\"piece' index.html       # 期望 5（featured 也算 .piece）
grep -c '{{' index.html                  # 期望 0
ls -l articles/$(date +%F)/
ls -l md/$(date +%F)/
```

再确认：5 篇均为 `../../assets/…`、`index.html` 为 `assets/…`；`md/${TODAY}/01–05.md` 存在且非空；`class="q"` 每篇恰为 3；`id="ref` 每篇 ≥ 7（含 `id="refs"`，即 ≥6 条）；无 `.sim` / 内联脚本；index 5 个 `.piece` 链接指向存在文件；archive 第一条指向今日文件；文中角标与 `refN` 一一对应、无孤立编号；抽查 2–3 条关键来源（DOI / SEP / ctext）可达。

## 6. 汇报

简体中文 8–14 行：第几天 / 5 篇标题与对应板块、难度层级 / 核心命题一句话（可只列 2–3 篇）/ 更新的文件 / 参考来源总条数 / 线上与仓库同步结果。不贴全文、不寒暄；若幂等跳过，只说明原因。

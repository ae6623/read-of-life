按照日期，与 `articles/` 一一对应，每篇一个文件

- `md/YYYY-MM-DD/s36-01.md` … `s36-06.md`：系列一「每日六问」，六板块每板块一篇，与 `articles/YYYY-MM-DD/s36-0N.html` 对应；旧 5 篇已并入（`s36-01`–`s36-05`，故 2026-12-23 为 `s36-01..07.md`）。
- `md/YYYY-MM-DD/rss-01-aeon.md` … `rss-18-lesswrong.md`：系列二「每日十八源」，18 个 RSS 每个一篇，与同名 html 对应。
- 由 `scripts/render_issue.py <日期>` 与 HTML 同步产出（不是事后转换）。
- 文件内含标题、ZPD 坐标、正文（案例/反问/核心命题/跨学科联想）、三道自测题与折叠答案要点、学习档案、参考文献；RSS 篇在正文前有溯源条指向信源原文链接。

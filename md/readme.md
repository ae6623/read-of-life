按照日期，对应每篇文章

- `md/YYYY-MM-DD/01.md` … `05.md`：与 `articles/YYYY-MM-DD/01.html` … 一一对应，每篇一个文件。
- 由 `scripts/html2md.py` 从当日 HTML 自动转换（每日产出 HTML 后运行 `python3 scripts/html2md.py <日期>`）。
- 文件内含标题、ZPD 坐标、正文（案例/反问/核心命题/跨学科联想）、三道自测题与折叠答案要点、学习档案、参考文献。

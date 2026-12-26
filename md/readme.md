按照日期，与 `articles/` 一一对应，每篇一个文件

- `md/YYYY-MM-DD/jd-NN-<source-id>.md`：每日精读专栏（v5.3 现行），与 `articles/YYYY-MM-DD/jd-NN-<source-id>.html` 同名对应。
- 内容由 `scripts/jd_render.py` 在接口入库时同步产出：标题、核心刺点、编辑导读（若有）、专栏正文（含恰好 3 处引文与直译）、原文与出处直链、标签；无自测题、无 ZPD 卡。
- 历史存档：`md/YYYY-MM-DD/s36-NN.md`、`rss-NN-<source>.md` 属 v3/v4 旧版（自测题 + 核心命题 + 跨学科联想），仅存于 `.backup-20261225-v50/`。

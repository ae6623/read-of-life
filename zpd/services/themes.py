"""Content theme pool management and visual site appearance theme presets."""
from __future__ import annotations

import re
from typing import Any

from zpd import config, db
from zpd.services import blacklist, learning_log

VISUAL_THEME_SETTING_KEY = "visual_theme"

VISUAL_THEME_PRESETS: list[dict[str, Any]] = [
    {
        "id": "forest-night",
        "name": "墨绿夜色纸感（默认）",
        "description": "原站经典深色纸感：墨绿底色配暖米文字与青碧强调色，护眼沉静。",
        "scheme": "dark",
        "vars": {
            "--paper": "#121613",
            "--paper-2": "#1a201b",
            "--card": "#1b211c",
            "--ink": "#ece6d8",
            "--ink-2": "#d3ccbb",
            "--muted": "#9aa394",
            "--line": "#303a32",
            "--line-strong": "#4b564b",
            "--accent": "#86cfbf",
            "--accent-2": "#a9e0d4",
            "--accent-soft": "#1a322e",
            "--amber": "#e6a474",
            "--amber-soft": "#33241b",
        },
    },
    {
        "id": "paper-daylight",
        "name": "宣纸晨光（浅色）",
        "description": "杂志印刷感浅色主题：温润米白纸面、深墨正文与松石绿点缀，适合白天长文精读。",
        "scheme": "light",
        "vars": {
            "--paper": "#f6f2e9",
            "--paper-2": "#ede7da",
            "--card": "#fbf8f2",
            "--ink": "#1f2421",
            "--ink-2": "#3b423d",
            "--muted": "#6e756d",
            "--line": "#dcd4c5",
            "--line-strong": "#bfb5a2",
            "--accent": "#0e6b5e",
            "--accent-2": "#178778",
            "--accent-soft": "#e1f0ec",
            "--amber": "#b35c24",
            "--amber-soft": "#f7eadf",
        },
    },
    {
        "id": "midnight-indigo",
        "name": "靛蓝书房（深蓝）",
        "description": "沉稳深靛夜读主题：蓝灰背景与柔和天青高亮，适合夜间沉浸阅读。",
        "scheme": "dark",
        "vars": {
            "--paper": "#10151f",
            "--paper-2": "#171e2c",
            "--card": "#192232",
            "--ink": "#e8edf5",
            "--ink-2": "#c6d0e0",
            "--muted": "#8b98ae",
            "--line": "#2a354b",
            "--line-strong": "#404f6d",
            "--accent": "#7db8f0",
            "--accent-2": "#a5d0f8",
            "--accent-soft": "#192d47",
            "--amber": "#e8ad6d",
            "--amber-soft": "#332518",
        },
    },
    {
        "id": "warm-sepia",
        "name": "赭石古籍（暖褐）",
        "description": "古典精装书风格：深胡桃木底色与羊皮纸金棕点缀，温厚耐看。",
        "scheme": "dark",
        "vars": {
            "--paper": "#191512",
            "--paper-2": "#231d18",
            "--card": "#26201a",
            "--ink": "#f0e6d6",
            "--ink-2": "#d6c8b4",
            "--muted": "#a39382",
            "--line": "#3d332a",
            "--line-strong": "#5a4c3e",
            "--accent": "#d9a466",
            "--accent-2": "#ebc08c",
            "--accent-soft": "#332619",
            "--amber": "#e08762",
            "--amber-soft": "#382219",
        },
    },
]

ALLOWED_CSS_VARS = {
    "--paper",
    "--paper-2",
    "--card",
    "--ink",
    "--ink-2",
    "--muted",
    "--line",
    "--line-strong",
    "--accent",
    "--accent-2",
    "--accent-soft",
    "--amber",
    "--amber-soft",
}

DEFAULT_SEED_THEMES: list[tuple[str, str, str]] = [
    ("时间与宇宙", "时间的流逝", "时间是流动的河，还是已经画完的画？"),
    ("时间与宇宙", "熵与时间之箭", "为什么记忆只指向过去，而不指向未来？"),
    ("生命与自我", "记忆与自我", "如果记忆会被改写，那个贯穿一生的「我」住在哪里？"),
    ("生命与自我", "意识从哪里来", "物质如何生出主观体验？"),
    ("文化与思维", "语言与思维", "我们说的语言，如何悄悄划定了能想到的边界？"),
    ("文化与思维", "历史如何被记忆", "每一代人重写历史时，都在回答当下的焦虑。"),
    ("文明与未来", "技术与人的处境", "工具改变效率之前，先改变了人的尺度。"),
    ("文明与未来", "城市与陌生人", "高密度陌生人社会如何维系信任与礼貌？"),
    ("心灵与关系", "孤独与独处", "在随时在线的时代，为什么独处变得如此昂贵？"),
    ("心灵与关系", "宽恕与遗忘", "放下不是抹掉过去，而是停止替过去付利息。"),
    ("思想与方法", "偶然与秩序", "复杂系统里，秩序如何从局部互动中涌现？"),
    ("思想与方法", "概率与命运", "不确定世界里，怎样区分坏决策与坏运气？"),
]


# ============================ Content Themes ============================

def bootstrap_themes() -> int:
    """Import theme_pool from learning-log.json or seed default themes if DB is empty."""
    existing = db.list_themes()
    if existing:
        return 0
    log = learning_log.load_log()
    pool = log.get("theme_pool") or []
    inserted = 0
    if pool:
        for it in pool:
            domain = (it.get("domain") or "").strip() or config.DEFAULT_DOMAINS[0]
            title = (it.get("theme") or it.get("title") or "").strip()
            if not title:
                continue
            db.upsert_theme(
                domain=domain,
                title=title,
                description=it.get("description", ""),
                status=it.get("status") or "unused",
                priority=int(it.get("priority") or 0),
                used_date=it.get("date") or "",
                article_file=it.get("file") or "",
                tags=it.get("tags") or [],
            )
            inserted += 1
    else:
        for domain, title, desc in DEFAULT_SEED_THEMES:
            db.upsert_theme(domain=domain, title=title, description=desc, status="unused")
            inserted += 1
    return inserted


def list_content_themes(
    domain: str | None = None,
    status: str | None = None,
    q: str | None = None,
) -> list[dict[str, Any]]:
    bootstrap_themes()
    return db.list_themes(domain=domain, status=status, q=q)


def create_content_theme(payload: dict[str, Any]) -> dict[str, Any]:
    domain = (payload.get("domain") or "").strip()
    title = (payload.get("title") or payload.get("theme") or "").strip()
    if not domain or not title:
        raise ValueError("板块（domain）和主题标题（title）不能为空")
    hit = blacklist.check_text(f"{domain} {title} {payload.get('description', '')}")
    if hit and not payload.get("force"):
        raise ValueError(f"命中黑名单「{hit['name']}:{hit['keyword']}」")
    tags = payload.get("tags") or []
    if isinstance(tags, str):
        tags = [t.strip() for t in re.split(r"[,，\s]+", tags) if t.strip()]
    status = payload.get("status") or "unused"
    if status not in ("unused", "used", "archived"):
        raise ValueError("status 必须为 unused / used / archived")
    item = db.upsert_theme(
        domain=domain,
        title=title,
        description=(payload.get("description") or "").strip(),
        status=status,
        priority=int(payload.get("priority") or 0),
        used_date=(payload.get("used_date") or "").strip(),
        article_file=(payload.get("article_file") or "").strip(),
        tags=tags,
    )
    learning_log.sync_theme_pool_to_log(db.list_themes())
    return item


def update_content_theme(theme_id: int, payload: dict[str, Any]) -> dict[str, Any] | None:
    fields = dict(payload)
    if "tags" in fields and isinstance(fields["tags"], str):
        fields["tags"] = [t.strip() for t in re.split(r"[,，\s]+", fields["tags"]) if t.strip()]
    if "status" in fields and fields["status"] not in ("unused", "used", "archived"):
        raise ValueError("status 必须为 unused / used / archived")
    updated = db.update_theme(theme_id, fields)
    if updated:
        learning_log.sync_theme_pool_to_log(db.list_themes())
    return updated


def delete_content_theme(theme_id: int) -> bool:
    ok = db.delete_theme(theme_id)
    if ok:
        learning_log.sync_theme_pool_to_log(db.list_themes())
    return ok


def unused_pool_for_context() -> list[dict[str, Any]]:
    """Return active unused themes filtered against DB articles and blacklist."""
    bootstrap_themes()
    used_db_themes: set[tuple[str | None, str]] = set()
    for d in db.list_dates():
        for c in db.cards(d["date"]):
            used_db_themes.add((c.get("domain"), c.get("theme") or ""))
            if c.get("pool_theme"):
                used_db_themes.add((c.get("domain"), c.get("pool_theme") or ""))
    out = []
    for item in db.list_themes(status="unused"):
        key = (item["domain"], item["title"])
        if key in used_db_themes:
            continue
        if blacklist.check_text(f"{item['title']} {item['domain']}"):
            continue
        out.append({"domain": item["domain"], "theme": item["title"], "description": item["description"]})
    return out


# ============================ Visual Site Themes ============================

def _sanitize_css_color(value: str) -> str:
    val = (value or "").strip()
    if re.fullmatch(r"#[0-9a-fA-F]{3,8}", val):
        return val
    if re.fullmatch(r"(rgb|rgba|hsl|hsla)\([0-9.,%\s/]+\)", val):
        return val
    raise ValueError(f"非法颜色值: {val}")


def get_visual_theme() -> dict[str, Any]:
    saved = db.get_setting(VISUAL_THEME_SETTING_KEY)
    default_preset = VISUAL_THEME_PRESETS[0]
    if not isinstance(saved, dict):
        return {
            "active_preset": default_preset["id"],
            "scheme": default_preset["scheme"],
            "vars": dict(default_preset["vars"]),
            "site_title": config.SITE_NAME,
            "site_tagline": "19 世纪俄国文学深读：8 位作家、16 部作品单篇拆解 + 4 篇横向专题。先核史实，再讲故事，不写鸡汤。",
        }
    return {
        "active_preset": saved.get("active_preset", default_preset["id"]),
        "scheme": saved.get("scheme", default_preset["scheme"]),
        "vars": {**default_preset["vars"], **(saved.get("vars") or {})},
        "site_title": saved.get("site_title") or config.SITE_NAME,
        "site_tagline": saved.get("site_tagline")
        or "每天从六板块对应的人类长文站点里，只挑值得的 3–6 篇。先读原文，再写中文精读。宁缺毋滥。",
    }


def save_visual_theme(payload: dict[str, Any]) -> dict[str, Any]:
    preset_id = (payload.get("active_preset") or "custom").strip()
    preset_map = {p["id"]: p for p in VISUAL_THEME_PRESETS}
    base = preset_map.get(preset_id, VISUAL_THEME_PRESETS[0])
    scheme = payload.get("scheme") or base["scheme"]
    if scheme not in ("dark", "light"):
        scheme = "dark"

    merged_vars = dict(base["vars"])
    custom_vars = payload.get("vars")
    if isinstance(custom_vars, dict):
        for k, v in custom_vars.items():
            if k in ALLOWED_CSS_VARS and v:
                merged_vars[k] = _sanitize_css_color(str(v))

    current = get_visual_theme()
    new_cfg = {
        "active_preset": preset_id,
        "scheme": scheme,
        "vars": merged_vars,
        "site_title": (payload.get("site_title") or current["site_title"]).strip(),
        "site_tagline": (payload.get("site_tagline") or current["site_tagline"]).strip(),
    }
    db.set_setting(VISUAL_THEME_SETTING_KEY, new_cfg)
    return new_cfg


def render_theme_css() -> str:
    """Generate dynamic CSS variable overrides served at /assets/theme.css."""
    theme = get_visual_theme()
    lines = [":root {"]
    for key, val in theme["vars"].items():
        if key in ALLOWED_CSS_VARS:
            lines.append(f"  {key}: {val};")
    lines.append(f"  color-scheme: {theme['scheme']};")
    lines.append("}")
    if theme["scheme"] == "light":
        lines.append(":root { --shadow: 0 1px 0 rgba(0,0,0,.06), 0 18px 36px -22px rgba(24,28,24,.18); }")
        lines.append(".chip.on, .chip.on em { color: #ffffff; }")
    return "\n".join(lines) + "\n"

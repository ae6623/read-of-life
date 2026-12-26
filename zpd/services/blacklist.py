"""Topic blacklist service: load, match, and manage blocked categories/keywords."""
from __future__ import annotations

import json
import os
import re
from typing import Any

from zpd import config

_CACHE: dict[str, Any] = {"path": None, "mtime": None, "data": None}


def load() -> dict[str, Any]:
    path = config.blacklist_path()
    try:
        mtime = os.path.getmtime(path)
    except OSError:
        return {"version": "v4", "fields": [], "categories": []}
    if _CACHE["data"] is None or _CACHE["mtime"] != mtime or _CACHE["path"] != path:
        with open(path, encoding="utf-8") as fh:
            _CACHE["data"] = json.load(fh)
        _CACHE["mtime"] = mtime
        _CACHE["path"] = path
    return _CACHE["data"]


def save(data: dict[str, Any]) -> dict[str, Any]:
    path = config.blacklist_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    data = dict(data)
    data["updated"] = config.today_str()
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
    _CACHE["data"] = data
    _CACHE["path"] = path
    _CACHE["mtime"] = os.path.getmtime(path)
    return data


def _norm(text: Any) -> str:
    return (str(text) if text is not None else "").lower()


def _hit(text: str, categories: list[dict[str, Any]]) -> dict[str, Any] | None:
    t = _norm(text)
    if not t:
        return None
    for cat in categories:
        for kw in cat.get("keywords", []):
            k = _norm(kw)
            if not k:
                continue
            if re.fullmatch(r"[a-z0-9\s'&.-]+", k):
                if re.search(r"(?<![a-z0-9])" + re.escape(k) + r"(?![a-z0-9])", t):
                    return {"category": cat.get("id"), "name": cat.get("name"), "keyword": kw}
            elif k in t:
                return {"category": cat.get("id"), "name": cat.get("name"), "keyword": kw}
    return None


def check_text(text: str) -> dict[str, Any] | None:
    """Check arbitrary text against blacklist categories."""
    return _hit(text, load().get("categories", []))


def article_fields(article: dict[str, Any]) -> list[str]:
    """Extract article metadata fields screened by blacklist."""
    if not isinstance(article, dict):
        return []
    parts: list[Any] = [
        article.get("title"),
        article.get("subtitle"),
        article.get("theme"),
        article.get("claim"),
        article.get("question"),
    ]
    tags = article.get("tags") or []
    if isinstance(tags, list):
        parts.append(" ".join(str(x) for x in tags))
    parts.append(article.get("pool_theme"))
    return [p for p in parts if isinstance(p, str) and p.strip()]


def check_article(article: dict[str, Any]) -> dict[str, Any] | None:
    """Return first blacklist hit for an article dict, or None."""
    cats = load().get("categories", [])
    for field_val in article_fields(article):
        hit = _hit(field_val, cats)
        if hit:
            hit["field"] = field_val[:60]
            return hit
    return None


def labels() -> list[dict[str, Any]]:
    return [
        {"id": c.get("id"), "name": c.get("name"), "keywords": list(c.get("keywords", []))}
        for c in load().get("categories", [])
    ]


def upsert_category(cat_id: str, name: str, keywords: list[str]) -> dict[str, Any]:
    """Create or update a blacklist category."""
    cat_id = cat_id.strip()
    name = name.strip()
    if not cat_id or not name:
        raise ValueError("分类 id 与名称不能为空")
    clean_kws = list(dict.fromkeys(k.strip() for k in keywords if str(k).strip()))
    data = json.loads(json.dumps(load(), ensure_ascii=False))
    cats = data.setdefault("categories", [])
    for cat in cats:
        if cat.get("id") == cat_id:
            cat["name"] = name
            cat["keywords"] = clean_kws
            save(data)
            return cat
    new_cat = {"id": cat_id, "name": name, "keywords": clean_kws}
    cats.append(new_cat)
    save(data)
    return new_cat


def delete_category(cat_id: str) -> bool:
    data = json.loads(json.dumps(load(), ensure_ascii=False))
    cats = data.get("categories", [])
    before = len(cats)
    data["categories"] = [c for c in cats if c.get("id") != cat_id]
    if len(data["categories"]) == before:
        return False
    save(data)
    return True

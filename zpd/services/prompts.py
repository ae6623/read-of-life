"""Prompt document management (read/update authoritative prompt markdown files)."""
from __future__ import annotations

import os
from typing import Any

from zpd import config

PROMPT_REGISTRY: list[dict[str, str]] = [
    {
        "id": "daily-editor",
        "name": "每日主编提示词（v6.0 现行权威）",
        "file": "daily-editor-prompt.md",
        "description": "驱动每日 08:50 筛稿、四维评分、拆解与专栏体精读 JSON 生成的主提示词。",
    },
    {
        "id": "humanize-review",
        "name": "精读终审与去 AI 味润色提示词（v6.0）",
        "file": "prompt-humanize-gemini.md",
        "description": "用于对精读初稿做二轮审校与去转述腔/套话批注打磨。",
    },
    {
        "id": "profile",
        "name": "读者画像（参考存档）",
        "file": "profile.md",
        "description": "目标读者的认知偏好、选题领域与红线定义。",
    },
]


def _prompt_path(filename: str) -> str:
    return os.path.join(config.DATA_DIR, filename)


def list_prompts() -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for meta in PROMPT_REGISTRY:
        fp = _prompt_path(meta["file"])
        content = ""
        if os.path.exists(fp):
            with open(fp, encoding="utf-8") as fh:
                content = fh.read()
        items.append({
            **meta,
            "path": f"data/{meta['file']}",
            "chars": len(content),
            "content": content,
        })
    return items


def get_prompt(prompt_id: str) -> dict[str, Any] | None:
    for item in list_prompts():
        if item["id"] == prompt_id:
            return item
    return None


def save_prompt(prompt_id: str, content: str) -> dict[str, Any]:
    meta = next((m for m in PROMPT_REGISTRY if m["id"] == prompt_id), None)
    if not meta:
        raise ValueError(f"未知提示词 ID: {prompt_id}")
    text = (content or "").strip()
    if not text:
        raise ValueError("提示词内容不能为空")
    fp = _prompt_path(meta["file"])
    os.makedirs(os.path.dirname(fp), exist_ok=True)
    with open(fp, "w", encoding="utf-8") as fh:
        fh.write(text + "\n")
    return {
        **meta,
        "path": f"data/{meta['file']}",
        "chars": len(text) + 1,
        "content": text + "\n",
    }

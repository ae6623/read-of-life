"""Authentication and JSON response helpers."""
from __future__ import annotations

import functools
import json
import os
import secrets
from typing import Any, Callable

from flask import Response, request

from zpd import config


def json_resp(obj: Any, status: int = 200) -> Response:
    return Response(
        json.dumps(obj, ensure_ascii=False),
        status=status,
        mimetype="application/json; charset=utf-8",
    )


def api_token() -> str:
    """Read or lazily generate the API / Admin token."""
    env = os.environ.get("ZPD_API_TOKEN")
    if env and env.strip():
        return env.strip()
    tp = config.token_path()
    if os.path.exists(tp):
        with open(tp, encoding="utf-8") as fh:
            token = fh.read().strip()
        if token:
            return token
    token = secrets.token_urlsafe(24)
    os.makedirs(os.path.dirname(tp), exist_ok=True)
    with open(tp, "w", encoding="utf-8") as fh:
        fh.write(token + "\n")
    return token


def extract_request_token() -> list[str]:
    """Collect candidate tokens from query string, custom header, and Bearer header."""
    candidates: list[str] = []
    q_tok = (request.args.get("token") or "").strip()
    if q_tok:
        candidates.append(q_tok)
    h_tok = (request.headers.get("X-ZPD-Token") or "").strip()
    if h_tok:
        candidates.append(h_tok)
    auth_h = request.headers.get("Authorization", "")
    if auth_h.lower().startswith("bearer "):
        b_tok = auth_h[7:].strip()
        if b_tok:
            candidates.append(b_tok)
    return candidates


def is_authorized() -> bool:
    want = api_token()
    return any(secrets.compare_digest(c, want) for c in extract_request_token())


def require_auth(fn: Callable) -> Callable:
    """Flask route decorator enforcing token authentication."""

    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        if not is_authorized():
            return json_resp({"ok": False, "error": "unauthorized: 需要 token"}, 401)
        return fn(*args, **kwargs)

    return wrapper

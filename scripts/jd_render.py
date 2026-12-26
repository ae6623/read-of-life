#!/usr/bin/env python3
"""向后兼容封装：委托给 zpd.renderers.jd。"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from zpd.renderers.jd import (  # noqa: E402
    TOTAL_JD,
    blocks_html,
    blocks_md,
    body_html,
    body_md,
    count_quotes,
    count_quotes_blocks,
    inline,
    render_article,
    validate,
)
from zpd.renderers.common import esc  # noqa: E402

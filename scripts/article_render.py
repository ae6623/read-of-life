#!/usr/bin/env python3
"""向后兼容封装：委托给 zpd.renderers.legacy。"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from zpd.renderers.legacy import render_article  # noqa: E402

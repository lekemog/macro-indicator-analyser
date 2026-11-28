"""Shared entry point: fetch everything and build the dashboard (with an in-memory cache)."""
from __future__ import annotations

import time

from .analytics import build_dashboard, ids_needed
from .fred import fetch_many

_cache: tuple[float, dict] | None = None
TTL = 1800


def dashboard(use_cache: bool = True) -> dict:
    global _cache
    if use_cache and _cache and time.time() - _cache[0] < TTL:
        return _cache[1]
    data, errors = fetch_many(ids_needed(), use_cache=use_cache)
    d = build_dashboard(data, errors)
    _cache = (time.time(), d)
    return d

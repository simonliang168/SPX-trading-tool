"""Simple in-process rate limit keyed by viewer id."""

from __future__ import annotations

import time

_HITS: dict[str, list[float]] = {}


def allow(key: str, *, limit: int = 30, window_s: float = 60.0) -> bool:
    now = time.monotonic()
    recent = [stamp for stamp in _HITS.get(key, []) if now - stamp < window_s]
    if len(recent) >= limit:
        _HITS[key] = recent
        return False
    recent.append(now)
    _HITS[key] = recent
    return True

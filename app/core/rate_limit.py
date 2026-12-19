"""In-memory login rate limiter (no new dependency).

Policy (audit pacote 3, item 2): after ``LOGIN_MAX_FAILURES`` failed
logins (default 10) for the same ``(IP, email)`` pair inside a sliding
``LOGIN_WINDOW_SECONDS`` window (default 300s), further attempts get
HTTP 429 until the oldest failure leaves the window. A successful
login clears the pair's failures.

Limits: state is per-process (a multi-worker deploy would need a
shared store such as Redis); the single-instance Render deploy makes
the in-memory version effective. The map is pruned on every access
and capped so it cannot grow unbounded under a spray attack.
"""
from __future__ import annotations

import threading
import time
from collections import deque

from app.core.config import settings

_lock = threading.Lock()
_failures: dict[tuple[str, str], deque[float]] = {}
_MAX_TRACKED_KEYS = 10_000


def _key(ip: str, email: str) -> tuple[str, str]:
    return (ip or "unknown", (email or "").strip().lower())


def _prune(now: float) -> None:
    window = settings.LOGIN_WINDOW_SECONDS
    stale = [k for k, dq in _failures.items() if not dq or now - dq[-1] > window]
    for k in stale:
        _failures.pop(k, None)


def retry_after_seconds(ip: str, email: str) -> int:
    """0 when the attempt may proceed; otherwise seconds to wait."""
    now = time.monotonic()
    window = settings.LOGIN_WINDOW_SECONDS
    with _lock:
        dq = _failures.get(_key(ip, email))
        if not dq:
            return 0
        while dq and now - dq[0] > window:
            dq.popleft()
        if len(dq) < settings.LOGIN_MAX_FAILURES:
            return 0
        return max(1, int(window - (now - dq[0])) + 1)


def record_failure(ip: str, email: str) -> None:
    now = time.monotonic()
    with _lock:
        if len(_failures) >= _MAX_TRACKED_KEYS:
            _prune(now)
            if len(_failures) >= _MAX_TRACKED_KEYS:
                # Still full of fresh keys: drop the oldest-tracked key
                # rather than growing without bound.
                _failures.pop(next(iter(_failures)), None)
        _failures.setdefault(_key(ip, email), deque()).append(now)


def record_success(ip: str, email: str) -> None:
    with _lock:
        _failures.pop(_key(ip, email), None)


def clear_all() -> None:
    """Test hook: forget every tracked failure."""
    with _lock:
        _failures.clear()

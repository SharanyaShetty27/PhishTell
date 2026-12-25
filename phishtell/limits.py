"""A small rate limiter kept in memory. With several server processes, each keeps its own count."""

from __future__ import annotations

import threading
import time
from collections import deque


class RateLimiter:
    def __init__(self, per_minute: int, max_visitors: int = 10_000):
        self.per_minute = per_minute
        self.max_visitors = max_visitors
        self._visits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def allow(self, visitor: str, now: float | None = None) -> bool:
        now = time.monotonic() if now is None else now
        with self._lock:
            if visitor not in self._visits and len(self._visits) >= self.max_visitors:
                self._forget_old(now)
            times = self._visits.setdefault(visitor, deque())
            while times and now - times[0] >= 60:
                times.popleft()
            if len(times) >= self.per_minute:
                return False
            times.append(now)
            return True

    def _forget_old(self, now: float) -> None:
        for visitor in [v for v, t in self._visits.items() if not t or now - t[-1] >= 60]:
            del self._visits[visitor]
        if len(self._visits) >= self.max_visitors:
            self._visits.clear()

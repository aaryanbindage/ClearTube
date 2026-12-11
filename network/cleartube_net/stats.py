"""Counters shared by the DNS server, proxy, and dashboard."""
from __future__ import annotations

import threading
import time
from collections import Counter


class Stats:
    def __init__(self):
        self._lock = threading.Lock()
        self._c: Counter[str] = Counter()
        self._top: Counter[str] = Counter()
        self.started = time.time()

    def add(self, key: str, n: int = 1, domain: str | None = None):
        with self._lock:
            self._c[key] += n
            if domain:
                self._top[domain] += n

    def snapshot(self) -> dict:
        with self._lock:
            return {
                "uptime": int(time.time() - self.started),
                "counts": dict(self._c),
                "top_blocked": self._top.most_common(10),
            }


STATS = Stats()

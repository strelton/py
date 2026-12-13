from __future__ import annotations

import time
import tracemalloc
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Optional


class AccountingError(ValueError):
    pass


@dataclass(frozen=True)
class RequestAccount:
    cpu_ms: float
    wall_ms: float
    allocated_bytes: int
    peak_bytes: int

    def as_dict(self) -> dict[str, float | int]:
        return {
            "cpu_ms": self.cpu_ms,
            "wall_ms": self.wall_ms,
            "allocated_bytes": self.allocated_bytes,
            "peak_bytes": self.peak_bytes,
        }


class RequestAccounting:
    def __init__(self, *, enable_tracemalloc: bool = False) -> None:
        self.enable_tracemalloc = enable_tracemalloc
        self._started = False
        self._cpu = 0.0
        self._wall = 0.0
        self._base = 0
        self._tracing_started = False
        self.result: Optional[RequestAccount] = None

    def start(self) -> RequestAccounting:
        if self._started:
            raise AccountingError("request accounting is already running")
        self._started = True
        self._cpu = time.process_time()
        self._wall = time.perf_counter()
        if self.enable_tracemalloc:
            if not tracemalloc.is_tracing():
                tracemalloc.start()
                self._tracing_started = True
            self._base = tracemalloc.get_traced_memory()[0]
            tracemalloc.reset_peak()
        return self

    def stop(self) -> RequestAccount:
        if not self._started:
            raise AccountingError("request accounting is not running")
        cpu = time.process_time() - self._cpu
        wall = time.perf_counter() - self._wall
        allocated = 0
        peak = 0
        if self.enable_tracemalloc:
            current, peak = tracemalloc.get_traced_memory()
            allocated = max(0, current - self._base)
            peak = max(0, peak - self._base)
            if self._tracing_started:
                tracemalloc.stop()
        self._started = False
        self.result = RequestAccount(
            cpu_ms=round(cpu * 1000.0, 3),
            wall_ms=round(wall * 1000.0, 3),
            allocated_bytes=allocated,
            peak_bytes=peak,
        )
        return self.result


@contextmanager
def accounting(*, enable_tracemalloc: bool = False) -> Iterator[RequestAccounting]:
    tracker = RequestAccounting(enable_tracemalloc=enable_tracemalloc).start()
    try:
        yield tracker
    finally:
        tracker.stop()


__all__ = [
    "AccountingError",
    "RequestAccount",
    "RequestAccounting",
    "accounting",
]

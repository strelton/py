import threading
import time
from collections import deque
from dataclasses import dataclass
from typing import Any, Optional


@dataclass(frozen=True)
class SLODefinition:
    name: str
    target: float = 0.99
    latency_threshold_ms: float = 1000.0
    window_seconds: float = 300.0

    def __post_init__(self) -> None:
        if not self.name:
            raise ValueError("SLO name is required")
        if not 0.0 < float(self.target) <= 1.0:
            raise ValueError("SLO target must be between zero and one")
        if float(self.latency_threshold_ms) <= 0:
            raise ValueError("latency threshold must be positive")
        if float(self.window_seconds) <= 0:
            raise ValueError("window must be positive")


class SLO:
    def __init__(self, definition: SLODefinition) -> None:
        self.definition = definition
        self._events: deque[tuple[float, bool, float]] = deque()
        self._lock = threading.Lock()

    def record(self, *, success: bool = True, latency_ms: float = 0.0) -> None:
        now = time.monotonic()
        with self._lock:
            self._events.append((now, bool(success), max(0.0, float(latency_ms))))
            self._trim(now)

    def snapshot(self, *, now: Optional[float] = None) -> dict[str, Any]:
        current = time.monotonic() if now is None else now
        with self._lock:
            self._trim(current)
            events = list(self._events)
        total = len(events)
        good = sum(
            1
            for _, success, latency in events
            if success and latency <= self.definition.latency_threshold_ms
        )
        ratio = good / total if total else 1.0
        budget = max(1e-9, 1.0 - self.definition.target)
        burn = (1.0 - ratio) / budget if total else 0.0
        if ratio >= self.definition.target:
            status = "ok"
        elif ratio > 0.0:
            status = "burning"
        else:
            status = "exhausted"
        return {
            "name": self.definition.name,
            "total": total,
            "good": good,
            "success_ratio": round(ratio, 6),
            "latency_ratio": round(
                sum(
                    1
                    for _, success, latency in events
                    if success and latency <= self.definition.latency_threshold_ms
                )
                / total,
                6,
            )
            if total
            else 1.0,
            "error_budget_remaining": round(max(0.0, 1.0 - burn), 6),
            "burn_rate": round(burn, 6),
            "status": status,
        }

    def _trim(self, now: float) -> None:
        cutoff = now - self.definition.window_seconds
        while self._events and self._events[0][0] < cutoff:
            self._events.popleft()


__all__ = ["SLO", "SLODefinition"]

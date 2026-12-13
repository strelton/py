import threading
from typing import Any


class Telemetry:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._counters: dict[str, int] = {}
        self._drops: dict[str, int] = {}

    def increment(self, name: str, amount: int = 1) -> None:
        if amount <= 0:
            return
        with self._lock:
            self._counters[name] = self._counters.get(name, 0) + amount

    def drop(self, reason: str, amount: int = 1) -> None:
        if amount <= 0:
            return
        with self._lock:
            self._drops[reason] = self._drops.get(reason, 0) + amount

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "counters": dict(sorted(self._counters.items())),
                "drops": dict(sorted(self._drops.items())),
                "dropped_total": sum(self._drops.values()),
            }

    def reset(self) -> None:
        with self._lock:
            self._counters.clear()
            self._drops.clear()


TELEMETRY = Telemetry()


def snapshot() -> dict[str, Any]:
    return TELEMETRY.snapshot()


def reset() -> None:
    TELEMETRY.reset()


__all__ = ["TELEMETRY", "Telemetry", "reset", "snapshot"]

import hashlib
import threading
import time
from collections import deque
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any, Optional


def _is_error(event: dict[str, Any]) -> bool:
    if event.get("type") == "exception":
        return True
    if event.get("level") in {"error", "fatal", "critical"}:
        return True
    status = event.get("status")
    return status == "error" or event.get("status_code", 0) >= 500


def _trace_id(event: dict[str, Any]) -> str:
    trace_id = event.get("trace_id")
    if isinstance(trace_id, str) and trace_id:
        return trace_id
    return str(event.get("event_id", ""))


@dataclass(frozen=True)
class TailDecision:
    keep: bool
    reason: str
    buffered: bool = False


class TailSampler:
    def __init__(
        self,
        *,
        max_events: int = 500,
        base_rate: float = 0.1,
        window_seconds: float = 5.0,
        clock: Optional[Callable[[], float]] = None,
    ) -> None:
        if max_events < 1:
            raise ValueError("max_events must be positive")
        if not 0.0 <= base_rate <= 1.0:
            raise ValueError("base_rate must be between 0 and 1")
        if window_seconds < 0:
            raise ValueError("window_seconds must not be negative")
        self.max_events = int(max_events)
        self.base_rate = float(base_rate)
        self.window_seconds = float(window_seconds)
        self._clock = clock or time.monotonic
        self._buffer: deque[tuple[float, dict[str, Any]]] = deque()
        self._evicted = 0
        self._lock = threading.Lock()

    def consider(
        self,
        event: dict[str, Any],
        *,
        sampled: Optional[bool] = None,
    ) -> TailDecision:
        if _is_error(event):
            return TailDecision(True, "error")
        if sampled is True:
            return TailDecision(True, "head_sampled")
        with self._lock:
            self._buffer.append((self._clock(), event))
            while len(self._buffer) > self.max_events:
                self._buffer.popleft()
                self._evicted += 1
        return TailDecision(False, "buffered", buffered=True)

    def flush(self, *, now: Optional[float] = None) -> list[dict[str, Any]]:
        current = self._clock() if now is None else now
        with self._lock:
            pending = list(self._buffer)
            self._buffer.clear()
        kept: list[dict[str, Any]] = []
        for enqueued, event in pending:
            if _is_error(event):
                kept.append(event)
                continue
            if current - enqueued >= self.window_seconds and self._keep(event):
                kept.append(event)
        return kept

    def drain(self) -> list[dict[str, Any]]:
        with self._lock:
            pending = list(self._buffer)
            self._buffer.clear()
        return [event for _, event in pending]

    def _keep(self, event: dict[str, Any]) -> bool:
        if self.base_rate >= 1.0:
            return True
        if self.base_rate <= 0.0:
            return False
        digest = hashlib.sha256(_trace_id(event).encode("utf-8", "replace")).digest()
        value = int.from_bytes(digest[:8], "big") / float(1 << 64)
        return value < self.base_rate

    def stats(self) -> dict[str, int]:
        with self._lock:
            return {
                "buffered": len(self._buffer),
                "evicted": self._evicted,
                "max_events": self.max_events,
            }

    def clear(self) -> None:
        with self._lock:
            self._buffer.clear()


def sample_errors(
    events: Iterable[dict[str, Any]],
    *,
    base_rate: float = 0.1,
) -> list[dict[str, Any]]:
    sampler = TailSampler(base_rate=base_rate, window_seconds=0.0)
    kept: list[dict[str, Any]] = []
    for event in events:
        decision = sampler.consider(event)
        if decision.keep:
            kept.append(event)
    kept.extend(sampler.flush(now=float("inf")))
    return kept


__all__ = ["TailDecision", "TailSampler", "sample_errors"]

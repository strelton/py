import hashlib
import threading
import time
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Optional

DEFAULT_WINDOW_SECONDS = 60.0
DEFAULT_MAX_ENTRIES = 1000


@dataclass(frozen=True)
class DedupeResult:
    suppressed: bool
    suppressed_count: int
    fingerprint: str


@dataclass
class _Record:
    first_seen: float
    suppressed: int = 0


class Deduplicator:
    def __init__(
        self,
        window_seconds: float = DEFAULT_WINDOW_SECONDS,
        max_entries: int = DEFAULT_MAX_ENTRIES,
        *,
        clock: Optional[Callable[[], float]] = None,
    ) -> None:
        if window_seconds < 0:
            raise ValueError("window_seconds must not be negative")
        if max_entries < 1:
            raise ValueError("max_entries must be positive")
        self.window_seconds = float(window_seconds)
        self.max_entries = int(max_entries)
        self._clock = clock or time.monotonic
        self._records: OrderedDict[str, _Record] = OrderedDict()
        self._lock = threading.Lock()

    def check(
        self,
        fingerprint: str,
        *,
        now: Optional[float] = None,
    ) -> DedupeResult:
        if not fingerprint or self.window_seconds <= 0:
            return DedupeResult(False, 0, fingerprint)
        current = self._clock() if now is None else now
        with self._lock:
            record = self._records.get(fingerprint)
            if record is not None and current - record.first_seen < self.window_seconds:
                record.suppressed += 1
                self._records.move_to_end(fingerprint)
                return DedupeResult(True, record.suppressed, fingerprint)
            suppressed = record.suppressed if record is not None else 0
            self._records[fingerprint] = _Record(current)
            self._records.move_to_end(fingerprint)
            self._evict()
            return DedupeResult(False, suppressed, fingerprint)

    def stats(self) -> dict[str, dict[str, Any]]:
        current = self._clock()
        with self._lock:
            return {
                fingerprint: {
                    "suppressed": record.suppressed,
                    "age_seconds": round(current - record.first_seen, 3),
                }
                for fingerprint, record in self._records.items()
            }

    def clear(self) -> None:
        with self._lock:
            self._records.clear()

    def _evict(self) -> None:
        while len(self._records) > self.max_entries:
            self._records.popitem(last=False)


def event_fingerprint(event: dict[str, Any]) -> str:
    explicit = event.get("fingerprint")
    if isinstance(explicit, str) and explicit:
        return explicit
    digest = hashlib.sha256()
    digest.update(str(event.get("type", "")).encode("utf-8", "replace"))
    digest.update(b"\0")
    message = event.get("message")
    if isinstance(message, str):
        digest.update(message.encode("utf-8", "replace")[:2048])
    digest.update(b"\0")
    frames = event.get("frames")
    if isinstance(frames, list):
        selected = [
            frame
            for frame in frames
            if isinstance(frame, dict) and frame.get("in_app") is True
        ][:3]
        if not selected:
            selected = [frame for frame in frames if isinstance(frame, dict)][:3]
        for frame in selected:
            digest.update(str(frame.get("module", "")).encode("utf-8", "replace"))
            digest.update(b".")
            digest.update(str(frame.get("function", "")).encode("utf-8", "replace"))
            digest.update(b"\0")
    return digest.hexdigest()


__all__ = [
    "DEFAULT_MAX_ENTRIES",
    "DEFAULT_WINDOW_SECONDS",
    "DedupeResult",
    "Deduplicator",
    "event_fingerprint",
]

from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import dataclass
from typing import Any, Optional

from strelton.integrations.db import sanitize_statement, statement_fingerprint

_SUGGESTIONS = {
    "django": "use select_related or prefetch_related for the repeated relation",
    "sqlalchemy": "use joinedload or selectinload for the repeated relation",
    "asyncpg": "batch the repeated query or fetch related rows in one statement",
    "psycopg": "batch the repeated query or fetch related rows in one statement",
    "mysql": "batch the repeated query or fetch related rows in one statement",
}
_DEFAULT_SUGGESTION = "batch the repeated query or eager-load the related rows"


@dataclass(frozen=True)
class NPlusOneFinding:
    statement: str
    fingerprint: str
    system: str
    count: int
    total_duration: float
    average_duration: float
    frames: tuple[str, ...]
    suggestion: str


class NPlusOneDetector:
    def __init__(
        self,
        *,
        threshold: int = 3,
        window: float = 60.0,
        max_keys: int = 100,
    ) -> None:
        self.threshold = max(2, int(threshold))
        self.window = max(0.0, float(window))
        self.max_keys = max(1, int(max_keys))
        self._lock = threading.Lock()
        self._entries: dict[str, dict[str, Any]] = {}

    def observe(
        self,
        statement: str,
        *,
        duration: float = 0.0,
        system: str = "",
        frames: Optional[list[str]] = None,
        timestamp: Optional[float] = None,
    ) -> Optional[NPlusOneFinding]:
        sanitized = sanitize_statement(statement)
        fingerprint = statement_fingerprint(sanitized)
        now = time.monotonic() if timestamp is None else float(timestamp)
        labels = tuple(str(item)[:200] for item in (frames or [])[:10])
        with self._lock:
            entry = self._entries.get(fingerprint)
            if entry is None:
                if len(self._entries) >= self.max_keys:
                    self._entries.pop(next(iter(self._entries)))
                entry = {
                    "statement": sanitized,
                    "system": str(system),
                    "count": 0,
                    "total": 0.0,
                    "frames": labels,
                    "times": deque(),
                }
                self._entries[fingerprint] = entry
            entry["count"] += 1
            entry["total"] += max(0.0, float(duration))
            entry["times"].append(now)
            self._expire(entry, now)
            if entry["count"] < self.threshold:
                return None
            return self._finding(fingerprint, entry)

    def snapshot(self) -> tuple[NPlusOneFinding, ...]:
        with self._lock:
            return tuple(
                self._finding(fingerprint, entry)
                for fingerprint, entry in self._entries.items()
                if entry["count"] >= self.threshold
            )

    def reset(self) -> None:
        with self._lock:
            self._entries.clear()

    def _expire(self, entry: dict[str, Any], now: float) -> None:
        times = entry["times"]
        while times and now - times[0] > self.window:
            times.popleft()
        if not times:
            entry["count"] = 0
            entry["total"] = 0.0

    def _finding(self, fingerprint: str, entry: dict[str, Any]) -> NPlusOneFinding:
        count = int(entry["count"])
        total = float(entry["total"])
        system = str(entry["system"]).lower()
        return NPlusOneFinding(
            statement=str(entry["statement"]),
            fingerprint=fingerprint,
            system=system,
            count=count,
            total_duration=total,
            average_duration=total / count if count else 0.0,
            frames=tuple(entry["frames"]),
            suggestion=_SUGGESTIONS.get(system, _DEFAULT_SUGGESTION),
        )


def detect_n_plus_one(
    spans: list[dict[str, Any]],
    *,
    threshold: int = 3,
    max_findings: int = 20,
) -> list[NPlusOneFinding]:
    grouped: dict[str, dict[str, Any]] = {}
    for span in spans:
        if span.get("op") != "db":
            continue
        attributes = span.get("attributes")
        if not isinstance(attributes, dict):
            continue
        statement = attributes.get("db.statement")
        if not isinstance(statement, str) or not statement:
            continue
        fingerprint = str(
            attributes.get("db.statement.fingerprint")
            or statement_fingerprint(statement)
        )
        entry = grouped.setdefault(
            fingerprint,
            {
                "statement": statement,
                "system": str(attributes.get("db.system", "")),
                "count": 0,
                "total": 0.0,
                "frames": (),
            },
        )
        entry["count"] += 1
        duration = span.get("duration", 0.0)
        if isinstance(duration, (int, float)):
            entry["total"] += max(0.0, float(duration))
        if not entry["frames"]:
            entry["frames"] = _frames(span)
    findings = [
        NPlusOneFinding(
            statement=entry["statement"],
            fingerprint=fingerprint,
            system=str(entry["system"]).lower(),
            count=int(entry["count"]),
            total_duration=float(entry["total"]),
            average_duration=(
                float(entry["total"]) / int(entry["count"])
                if entry["count"]
                else 0.0
            ),
            frames=tuple(entry["frames"]),
            suggestion=_SUGGESTIONS.get(
                str(entry["system"]).lower(),
                _DEFAULT_SUGGESTION,
            ),
        )
        for fingerprint, entry in grouped.items()
        if int(entry["count"]) >= max(2, int(threshold))
    ]
    findings.sort(key=lambda item: (-item.count, -item.total_duration))
    return findings[: max(1, int(max_findings))]


def enrich_slow_span(
    span: dict[str, Any],
    *,
    threshold: float = 0.5,
) -> dict[str, Any]:
    enriched = dict(span)
    duration = span.get("duration", 0.0)
    seconds = float(duration) if isinstance(duration, (int, float)) else 0.0
    enriched["slow"] = seconds >= float(threshold)
    enriched["slow_threshold"] = float(threshold)
    return enriched


def _frames(span: dict[str, Any]) -> tuple[str, ...]:
    frames = span.get("frames")
    if not isinstance(frames, list):
        return ()
    labels = []
    for frame in frames[:10]:
        if not isinstance(frame, dict):
            continue
        function = frame.get("function", "")
        filename = frame.get("filename", "")
        lineno = frame.get("lineno", "")
        label = f"{function} ({filename}:{lineno})"
        labels.append(label[:200])
    return tuple(labels)


__all__ = [
    "NPlusOneDetector",
    "NPlusOneFinding",
    "detect_n_plus_one",
    "enrich_slow_span",
]

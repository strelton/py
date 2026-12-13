import importlib
import re
import sys
import time
from dataclasses import dataclass, field
from typing import Any, Optional

_PHASES = frozenset(
    {
        "process_start",
        "sdk_init",
        "app_init",
        "first_event",
        "first_request",
    }
)
_IMPORT_RE = re.compile(
    r"^import time:\s+(\d+)\s+\|\s+(\d+)\s+\|\s+(.+?)\s*$"
)


class ColdStartError(ValueError):
    pass


@dataclass(frozen=True)
class ColdPhase:
    name: str
    duration: float
    started_at: float
    ended_at: float

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "duration_ms": round(self.duration * 1000.0, 3),
        }


@dataclass
class ColdStartTracker:
    started_at: float = field(default_factory=time.perf_counter)
    phases: list[ColdPhase] = field(default_factory=list)
    _last: float = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self._last = self.started_at

    def mark(self, name: str, *, at: Optional[float] = None) -> ColdPhase:
        if name not in _PHASES:
            raise ColdStartError(f"unsupported cold-start phase: {name}")
        ended = time.perf_counter() if at is None else float(at)
        if ended < self._last:
            raise ColdStartError("cold-start marks must move forward")
        phase = ColdPhase(name, ended - self._last, self._last, ended)
        self.phases.append(phase)
        self._last = ended
        return phase

    def summary(self, *, at: Optional[float] = None) -> dict[str, Any]:
        ended = time.perf_counter() if at is None else float(at)
        if ended < self.started_at:
            raise ColdStartError("cold-start summary ends before the start")
        phases = [phase.as_dict() for phase in self.phases]
        first_event = next(
            (
                phase.duration * 1000.0
                for phase in self.phases
                if phase.name == "first_event"
            ),
            None,
        )
        return {
            "total_ms": round((ended - self.started_at) * 1000.0, 3),
            "phases": phases,
            "first_event_ms": round(first_event, 3)
            if first_event is not None
            else None,
        }


def capture_importtime(
    module: str,
    *,
    limit: int = 20,
    timeout: float = 60.0,
) -> dict[str, Any]:
    if not isinstance(module, str) or not re.fullmatch(
        r"[A-Za-z_][A-Za-z0-9_.]*",
        module,
    ):
        raise ColdStartError("module name is invalid")
    subprocess = importlib.import_module("subprocess")
    result = subprocess.run(
        [sys.executable, "-X", "importtime", "-c", f"import {module}"],
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
    if result.returncode != 0:
        raise ColdStartError("module import failed")
    return analyze_importtime(result.stderr, limit=limit)


def analyze_importtime(text: str, *, limit: int = 20) -> dict[str, Any]:
    if not isinstance(text, str):
        raise ColdStartError("importtime input must be text")
    entries: list[dict[str, Any]] = []
    for line in text.splitlines():
        match = _IMPORT_RE.match(line)
        if match is None:
            continue
        self_us = int(match.group(1))
        cumulative_us = int(match.group(2))
        module = match.group(3).strip()
        if not module:
            continue
        entries.append(
            {
                "module": module,
                "self_ms": round(self_us / 1000.0, 3),
                "cumulative_ms": round(cumulative_us / 1000.0, 3),
            }
        )
    if not entries:
        raise ColdStartError("no import time records found")
    bound = max(1, int(limit))
    slowest_self = sorted(
        entries,
        key=lambda entry: entry["self_ms"],
        reverse=True,
    )[:bound]
    slowest_cumulative = sorted(
        entries,
        key=lambda entry: entry["cumulative_ms"],
        reverse=True,
    )[:bound]
    return {
        "entries": len(entries),
        "total_self_ms": round(sum(entry["self_ms"] for entry in entries), 3),
        "slowest_self": slowest_self,
        "slowest_cumulative": slowest_cumulative,
    }


def cold_start_report(
    tracker: Optional[ColdStartTracker] = None,
    *,
    importtime_text: Optional[str] = None,
    budget_ms: float = 1000.0,
    limit: int = 20,
    at: Optional[float] = None,
) -> dict[str, Any]:
    if tracker is None and importtime_text is None:
        raise ColdStartError("a tracker or importtime text is required")
    summary = tracker.summary(at=at) if tracker is not None else None
    imports = (
        analyze_importtime(importtime_text, limit=limit)
        if importtime_text is not None
        else None
    )
    if summary is not None:
        total = summary["total_ms"]
    elif imports is not None:
        total = imports["total_self_ms"]
    else:
        raise ColdStartError("no cold-start measurement available")
    return {
        "ok": total <= float(budget_ms),
        "budget_ms": float(budget_ms),
        "total_ms": total,
        "phases": summary["phases"] if summary is not None else [],
        "imports": imports,
    }


__all__ = [
    "ColdPhase",
    "ColdStartError",
    "ColdStartTracker",
    "analyze_importtime",
    "capture_importtime",
    "cold_start_report",
]

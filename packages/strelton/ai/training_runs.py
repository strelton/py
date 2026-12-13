from __future__ import annotations

import time
from collections import Counter
from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

_FAILURE_CAUSES = frozenset(
    {"oom", "nan", "timeout", "data", "checkpoint", "restart", "other"}
)
_STATUSES = frozenset({"running", "ok", "error", "aborted"})


@dataclass
class TrainingRunSummary:
    run_id: str
    framework: str
    steps: int = 0
    samples: int = 0
    total_step_ms: float = 0.0
    last_step_ms: float = 0.0
    min_step_ms: Optional[float] = None
    max_step_ms: float = 0.0
    checkpoints: int = 0
    checkpoint_ms: float = 0.0
    failures: int = 0
    restarts: int = 0
    last_failure_cause: Optional[str] = None
    status: str = "running"
    started: float = field(default_factory=time.perf_counter, repr=False)

    def step(self, duration_ms: float, *, samples: int = 0) -> None:
        _duration("duration_ms", duration_ms)
        _count("samples", samples)
        self.steps += 1
        self.samples += samples
        self.total_step_ms += float(duration_ms)
        self.last_step_ms = float(duration_ms)
        self.min_step_ms = (
            float(duration_ms)
            if self.min_step_ms is None
            else min(self.min_step_ms, float(duration_ms))
        )
        self.max_step_ms = max(self.max_step_ms, float(duration_ms))

    def checkpoint(self, duration_ms: float) -> None:
        _duration("duration_ms", duration_ms)
        self.checkpoints += 1
        self.checkpoint_ms += float(duration_ms)

    def failure(self, cause: str = "other") -> None:
        self.failures += 1
        self.last_failure_cause = (
            cause if isinstance(cause, str) and cause in _FAILURE_CAUSES else "other"
        )
        self.status = "error"

    def restart(self) -> None:
        self.restarts += 1
        self.status = "running"

    def finish(self, status: str = "ok") -> None:
        if status not in _STATUSES or status == "running":
            raise ValueError("finish status must be ok, error or aborted")
        self.status = status

    def as_dict(self) -> dict[str, Any]:
        average = self.total_step_ms / self.steps if self.steps else 0.0
        seconds = self.total_step_ms / 1000.0
        return {
            "run_id": self.run_id,
            "framework": self.framework,
            "steps": self.steps,
            "samples": self.samples,
            "total_step_ms": round(self.total_step_ms, 3),
            "average_step_ms": round(average, 3),
            "last_step_ms": round(self.last_step_ms, 3),
            "min_step_ms": round(self.min_step_ms, 3) if self.min_step_ms is not None else None,
            "max_step_ms": round(self.max_step_ms, 3),
            "throughput": round(self.samples / seconds, 3) if seconds > 0 else 0.0,
            "checkpoints": self.checkpoints,
            "checkpoint_ms": round(self.checkpoint_ms, 3),
            "failures": self.failures,
            "restarts": self.restarts,
            "last_failure_cause": self.last_failure_cause,
            "status": self.status,
            "duration_ms": round((time.perf_counter() - self.started) * 1000.0, 3),
        }


class TrainingRunMonitor:
    def __init__(
        self,
        *,
        max_runs: int = 32,
        handler: Optional[Callable[[dict[str, Any]], Any]] = None,
    ) -> None:
        if max_runs < 1:
            raise ValueError("max_runs must be positive")
        self.max_runs = int(max_runs)
        self.handler = handler
        self._runs: dict[str, TrainingRunSummary] = {}

    def start(self, run_id: str, framework: str = "") -> TrainingRunSummary:
        name = _text("run_id", run_id)
        if name not in self._runs and len(self._runs) >= self.max_runs:
            self._runs.pop(next(iter(self._runs)))
        run = TrainingRunSummary(
            run_id=name,
            framework=_text("framework", framework).lower() if framework else "",
        )
        self._runs[name] = run
        if self.handler is not None:
            self.handler({"type": "training_run", **run.as_dict()})
        return run

    def get(self, run_id: str) -> Optional[TrainingRunSummary]:
        return self._runs.get(run_id)

    def step(self, run_id: str, duration_ms: float, *, samples: int = 0) -> None:
        run = self._require(run_id)
        run.step(duration_ms, samples=samples)
        self._emit(run)

    def checkpoint(self, run_id: str, duration_ms: float) -> None:
        run = self._require(run_id)
        run.checkpoint(duration_ms)
        self._emit(run)

    def failure(self, run_id: str, cause: str = "other") -> None:
        run = self._require(run_id)
        run.failure(cause)
        self._emit(run)

    def restart(self, run_id: str) -> None:
        run = self._require(run_id)
        run.restart()
        self._emit(run)

    def finish(self, run_id: str, status: str = "ok") -> None:
        run = self._require(run_id)
        run.finish(status)
        self._emit(run)

    def summary(self) -> dict[str, Any]:
        runs = list(self._runs.values())
        steps = sum(run.steps for run in runs)
        total = sum(run.total_step_ms for run in runs)
        samples = sum(run.samples for run in runs)
        seconds = total / 1000.0
        return {
            "runs": len(runs),
            "steps": steps,
            "samples": samples,
            "total_step_ms": round(total, 3),
            "average_step_ms": round(total / steps, 3) if steps else 0.0,
            "throughput": round(samples / seconds, 3) if seconds > 0 else 0.0,
            "checkpoints": sum(run.checkpoints for run in runs),
            "checkpoint_ms": round(sum(run.checkpoint_ms for run in runs), 3),
            "failures": sum(run.failures for run in runs),
            "restarts": sum(run.restarts for run in runs),
            "statuses": dict(Counter(run.status for run in runs)),
            "max_runs": self.max_runs,
            "details": [run.as_dict() for run in runs],
        }

    def event(self) -> dict[str, Any]:
        event = {"type": "training_runs", **self.summary()}
        if self.handler is not None:
            self.handler(event)
        return event

    def reset(self) -> None:
        self._runs.clear()

    def _require(self, run_id: str) -> TrainingRunSummary:
        run = self._runs.get(run_id)
        if run is None:
            raise ValueError("unknown training run")
        return run

    def _emit(self, run: TrainingRunSummary) -> None:
        if self.handler is not None:
            self.handler({"type": "training_run", **run.as_dict()})


@contextmanager
def track_training_run(
    run_id: str,
    framework: str = "",
    *,
    monitor: Optional[TrainingRunMonitor] = None,
    handler: Optional[Callable[[dict[str, Any]], Any]] = None,
) -> Iterator[TrainingRunSummary]:
    active = monitor if monitor is not None else TrainingRunMonitor(handler=handler)
    run = active.start(run_id, framework)
    try:
        yield run
    except Exception:
        run.failure("other")
        raise
    finally:
        if run.status == "running":
            run.finish()
        if handler is not None:
            handler({"type": "training_run", **run.as_dict()})


def training_run(
    run_id: str,
    framework: str = "",
    *,
    monitor: Optional[TrainingRunMonitor] = None,
    handler: Optional[Callable[[dict[str, Any]], Any]] = None,
) -> AbstractContextManager[TrainingRunSummary]:
    return track_training_run(
        run_id,
        framework,
        monitor=monitor,
        handler=handler,
    )


def _text(label: str, value: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} is required")
    return value.strip()[:128]


def _duration(label: str, value: float) -> None:
    if isinstance(value, bool):
        raise ValueError(f"{label} must be non-negative")
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{label} must be non-negative") from exc
    if number != number or abs(number) == float("inf") or number < 0:
        raise ValueError(f"{label} must be non-negative")


def _count(label: str, value: int) -> None:
    if type(value) is not int or value < 0:
        raise ValueError(f"{label} must be a non-negative integer")


__all__ = [
    "TrainingRunMonitor",
    "TrainingRunSummary",
    "track_training_run",
    "training_run",
]

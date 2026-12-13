from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Callable, Optional


@dataclass(frozen=True)
class DataLoadingObservation:
    source: str
    gpu_idle_ms: float
    input_wait_ms: float
    batches: int
    workers: int
    starvation_events: int
    gpu_idle_ratio: float
    bottleneck: bool
    starvation_hint: bool
    status: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "gpu_idle_ms": self.gpu_idle_ms,
            "input_wait_ms": self.input_wait_ms,
            "batches": self.batches,
            "workers": self.workers,
            "starvation_events": self.starvation_events,
            "gpu_idle_ratio": self.gpu_idle_ratio,
            "bottleneck": self.bottleneck,
            "starvation_hint": self.starvation_hint,
            "status": self.status,
        }


class DataLoadingMonitor:
    def __init__(
        self,
        *,
        bottleneck_ratio: float = 0.5,
        min_workers: int = 2,
        max_sources: int = 128,
        handler: Optional[Callable[[dict[str, Any]], Any]] = None,
    ) -> None:
        if not 0.0 <= bottleneck_ratio <= 1.0:
            raise ValueError("bottleneck_ratio must be between zero and one")
        if type(min_workers) is not int or min_workers < 1:
            raise ValueError("min_workers must be positive")
        if max_sources < 1:
            raise ValueError("max_sources must be positive")
        self.bottleneck_ratio = float(bottleneck_ratio)
        self.min_workers = min_workers
        self.max_sources = int(max_sources)
        self.handler = handler
        self._observations: dict[str, DataLoadingObservation] = {}
        self._started = time.perf_counter()

    def record(
        self,
        source: str,
        *,
        gpu_idle_ms: float,
        input_wait_ms: float,
        batches: int,
        workers: int,
        starvation_events: int = 0,
    ) -> DataLoadingObservation:
        name = _source(source)
        _duration("gpu_idle_ms", gpu_idle_ms)
        _duration("input_wait_ms", input_wait_ms)
        _count("batches", batches)
        _count("workers", workers)
        _count("starvation_events", starvation_events)
        total = float(gpu_idle_ms) + float(input_wait_ms)
        ratio = float(gpu_idle_ms) / total if total > 0 else 0.0
        bottleneck = ratio >= self.bottleneck_ratio and gpu_idle_ms > 0
        starvation = starvation_events > 0 or workers < self.min_workers
        observation = DataLoadingObservation(
            source=name,
            gpu_idle_ms=round(float(gpu_idle_ms), 3),
            input_wait_ms=round(float(input_wait_ms), 3),
            batches=batches,
            workers=workers,
            starvation_events=starvation_events,
            gpu_idle_ratio=round(ratio, 4),
            bottleneck=bottleneck,
            starvation_hint=starvation,
            status="bottleneck" if bottleneck or starvation else "ok",
        )
        if name not in self._observations and len(self._observations) >= self.max_sources:
            self._observations.pop(next(iter(self._observations)))
        self._observations[name] = observation
        if self.handler is not None:
            self.handler({"type": "data_loading", **observation.as_dict()})
        return observation

    def summary(self) -> dict[str, Any]:
        observations = list(self._observations.values())
        idle = sum(item.gpu_idle_ms for item in observations)
        wait = sum(item.input_wait_ms for item in observations)
        total = idle + wait
        return {
            "sources": len(observations),
            "bottlenecks": sum(1 for item in observations if item.bottleneck),
            "starvation_hints": sum(1 for item in observations if item.starvation_hint),
            "gpu_idle_ms": round(idle, 3),
            "input_wait_ms": round(wait, 3),
            "gpu_idle_ratio": round(idle / total, 4) if total > 0 else 0.0,
            "batches": sum(item.batches for item in observations),
            "workers": sum(item.workers for item in observations),
            "starvation_events": sum(item.starvation_events for item in observations),
            "min_workers": self.min_workers,
            "bottleneck_ratio": self.bottleneck_ratio,
            "max_sources": self.max_sources,
            "details": [item.as_dict() for item in observations],
        }

    def event(self) -> dict[str, Any]:
        event = {
            "type": "data_loading",
            "duration_ms": round((time.perf_counter() - self._started) * 1000.0, 3),
            **self.summary(),
        }
        if self.handler is not None:
            self.handler(event)
        return event

    def reset(self) -> None:
        self._observations.clear()


def data_loading_event(observation: DataLoadingObservation) -> dict[str, Any]:
    return {"type": "data_loading", **observation.as_dict()}


def _source(value: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("source is required")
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
    "DataLoadingMonitor",
    "DataLoadingObservation",
    "data_loading_event",
]

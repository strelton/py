from __future__ import annotations

import asyncio
import sys
import threading
import tracemalloc
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from types import FrameType
from typing import Any, Optional

from .tracing import current_span


class ProfilingError(ValueError):
    pass


@dataclass(frozen=True)
class StackSample:
    module: str
    function: str
    line: int

    def as_dict(self) -> dict[str, Any]:
        return {
            "module": self.module,
            "function": self.function,
            "line": self.line,
        }


@dataclass
class SamplingProfiler:
    interval: float = 0.01
    limit: int = 500
    depth: int = 4
    _samples: Counter[StackSample] = field(
        default_factory=Counter,
        init=False,
        repr=False,
    )
    _thread: Optional[threading.Thread] = field(
        default=None,
        init=False,
        repr=False,
    )
    _stop: threading.Event = field(
        default_factory=threading.Event,
        init=False,
        repr=False,
    )
    _target: Optional[int] = field(default=None, init=False, repr=False)
    linker: Optional[ProfileLinker] = field(default=None, repr=False)
    observer: Optional[Callable[[StackSample], None]] = field(default=None, repr=False)

    def __post_init__(self) -> None:
        if self.interval <= 0 or self.limit < 1 or self.depth < 1:
            raise ProfilingError("profiler settings must be positive")

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    @property
    def active(self) -> bool:
        return self.running

    def start(self, target: Optional[int] = None) -> SamplingProfiler:
        if self._thread is not None and self._thread.is_alive():
            return self
        self._target = threading.get_ident() if target is None else int(target)
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._run,
            name="strelton-sampling-profiler",
            daemon=True,
        )
        self._thread.start()
        return self

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(max(1.0, self.interval * 4))
            self._thread = None

    def samples(self) -> list[StackSample]:
        return [sample for sample, _ in self._samples.most_common()]

    def summary(self) -> dict[str, Any]:
        total = sum(self._samples.values())
        return {
            "samples": total,
            "unique": len(self._samples),
            "top": [
                {**sample.as_dict(), "count": count}
                for sample, count in self._samples.most_common(10)
            ],
        }

    def _run(self) -> None:
        while not self._stop.wait(self.interval):
            frame = sys._current_frames().get(self._target or 0)
            sample = _sample_frame(frame, self.depth)
            if sample is not None:
                if len(self._samples) >= self.limit and sample not in self._samples:
                    continue
                self._samples[sample] += 1
                if self.linker is not None:
                    self.linker.observe(sample)
                if self.observer is not None:
                    self.observer(sample)


class ProfileLinker:
    def __init__(self, max_spans: int = 100, max_stacks: int = 20) -> None:
        if max_spans < 1 or max_stacks < 1:
            raise ProfilingError("link limits must be positive")
        self.max_spans = int(max_spans)
        self.max_stacks = int(max_stacks)
        self._links: dict[str, Counter[StackSample]] = {}
        self._bound: Optional[str] = None
        self._lock = threading.Lock()

    def bind(self, span_id: str) -> None:
        self._bound = str(span_id)

    def unbind(self) -> None:
        self._bound = None

    def observe(self, sample: StackSample) -> None:
        span = current_span()
        span_id = span.span_id if span is not None else self._bound
        if span_id is None:
            return
        with self._lock:
            counter = self._links.get(span_id)
            if counter is None:
                if len(self._links) >= self.max_spans:
                    self._links.pop(next(iter(self._links)))
                counter = Counter()
                self._links[span_id] = counter
            counter[sample] += 1

    def stacks(self, span_id: str) -> list[dict[str, Any]]:
        with self._lock:
            counter = self._links.get(str(span_id))
            if counter is None:
                return []
            return [
                {**sample.as_dict(), "count": count}
                for sample, count in counter.most_common(self.max_stacks)
            ]

    def summary(self) -> dict[str, int]:
        with self._lock:
            return {"linked_spans": len(self._links)}


class AsyncProfiler:
    def __init__(self, max_stacks: int = 10) -> None:
        self.max_stacks = max(1, int(max_stacks))
        self._samples: Counter[tuple[str, str, int]] = Counter()

    def sample(self) -> list[dict[str, Any]]:
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return []
        tasks = asyncio.all_tasks(loop)
        rows: list[dict[str, Any]] = []
        for task in tasks:
            name = task.get_name()
            for frame in task.get_stack(limit=self.max_stacks):
                code = frame.f_code
                key = (
                    str(frame.f_globals.get("__name__", "")),
                    str(code.co_name),
                    int(frame.f_lineno),
                )
                self._samples[key] += 1
                rows.append(
                    {
                        "task": name,
                        "module": key[0],
                        "function": key[1],
                        "line": key[2],
                    }
                )
        return rows

    def summary(self) -> dict[str, Any]:
        return {
            "samples": sum(self._samples.values()),
            "top": [
                {"module": key[0], "function": key[1], "line": key[2], "count": count}
                for key, count in self._samples.most_common(10)
            ],
        }


class AllocationProfiler:
    def __init__(self, *, max_bytes: int = 8 * 1024 * 1024, frames: int = 5) -> None:
        self.max_bytes = max(1, int(max_bytes))
        self.frames = max(1, int(frames))
        self._active = False

    def start(self) -> AllocationProfiler:
        if not tracemalloc.is_tracing():
            tracemalloc.start(self.frames)
        self._active = True
        return self

    def stop(self) -> None:
        if self._active and tracemalloc.is_tracing():
            tracemalloc.stop()
        self._active = False

    def summary(self) -> dict[str, Any]:
        if not self._active or not tracemalloc.is_tracing():
            return {"active": False, "total_bytes": 0, "top": [], "disabled": False}
        snapshot = tracemalloc.take_snapshot()
        stats = snapshot.statistics("lineno")
        total = sum(item.size for item in stats)
        disabled = total > self.max_bytes
        top = []
        for item in stats[:10]:
            frame = item.traceback[0] if item.traceback else None
            top.append(
                {
                    "file": frame.filename if frame is not None else "",
                    "line": frame.lineno if frame is not None else 0,
                    "size_bytes": int(item.size),
                    "count": int(item.count),
                }
            )
        if disabled:
            self.stop()
        return {
            "active": not disabled,
            "total_bytes": int(total),
            "top": top,
            "disabled": disabled,
        }


class LockAnalyzer:
    def __init__(self) -> None:
        self._states: Counter[str] = Counter()

    def observe(self, state: str) -> None:
        self._states[str(state)] += 1

    def summary(self) -> dict[str, Any]:
        total = sum(self._states.values())
        waiting = self._states.get("lock", 0) + self._states.get("gil", 0)
        return {
            "samples": total,
            "states": dict(self._states),
            "waiting_ratio": round(waiting / total, 4) if total else 0.0,
        }


class MonitoringProfiler:
    def __init__(self, tool_id: int = 5) -> None:
        self.tool_id = int(tool_id)
        self._active = False
        self._counts: Counter[tuple[str, str]] = Counter()
        self._monitoring: Any = None

    def start(self) -> MonitoringProfiler:
        if self._active or not hasattr(sys, "monitoring"):
            return self
        monitoring = getattr(sys, "monitoring", None)
        if monitoring is None:
            return self
        try:
            monitoring.use_tool_id(self.tool_id, "strelton-profiler")
            monitoring.register_callback(
                self.tool_id,
                monitoring.events.PY_START,
                self._on_start,
            )
            monitoring.set_events(self.tool_id, monitoring.events.PY_START)
        except (ValueError, RuntimeError) as exc:
            raise ProfilingError("sys.monitoring tool id is unavailable") from exc
        self._monitoring = monitoring
        self._active = True
        return self

    def stop(self) -> None:
        if not self._active:
            return
        monitoring = self._monitoring
        if monitoring is not None:
            monitoring.set_events(self.tool_id, 0)
            monitoring.register_callback(self.tool_id, monitoring.events.PY_START, None)
            monitoring.free_tool_id(self.tool_id)
        self._active = False

    def summary(self) -> dict[str, Any]:
        return {
            "available": hasattr(sys, "monitoring"),
            "active": self._active,
            "events": sum(self._counts.values()),
            "top": [
                {"module": key[0], "function": key[1], "count": count}
                for key, count in self._counts.most_common(10)
            ],
        }

    def _on_start(self, code: Any, offset: int) -> None:
        self._counts[(str(code.co_filename), str(code.co_name))] += 1


class MonitoringCounter:
    def __init__(self, tool_id: int = 4) -> None:
        self.tool_id = int(tool_id)
        self._active = False
        self._count = 0
        self._monitoring: Any = None

    @property
    def available(self) -> bool:
        return hasattr(sys, "monitoring")

    def start(self) -> MonitoringCounter:
        if self._active:
            return self
        if not self.available:
            return self
        monitoring = getattr(sys, "monitoring", None)
        if monitoring is None:
            return self
        try:
            monitoring.use_tool_id(self.tool_id, "strelton")
            monitoring.register_callback(
                self.tool_id,
                monitoring.events.PY_START,
                self._on_start,
            )
            monitoring.set_events(self.tool_id, monitoring.events.PY_START)
        except (ValueError, RuntimeError) as exc:
            raise ProfilingError("sys.monitoring tool id is unavailable") from exc
        self._monitoring = monitoring
        self._active = True
        return self

    def stop(self) -> None:
        if not self._active:
            return
        monitoring = self._monitoring
        if monitoring is not None:
            monitoring.set_events(self.tool_id, 0)
            monitoring.register_callback(self.tool_id, monitoring.events.PY_START, None)
            monitoring.free_tool_id(self.tool_id)
        self._active = False

    def summary(self) -> dict[str, Any]:
        return {
            "available": self.available,
            "active": self._active,
            "events": self._count,
        }

    def _on_start(self, code: Any, offset: int) -> None:
        self._count += 1


def _sample_frame(frame: Optional[FrameType], depth: int) -> Optional[StackSample]:
    if frame is None:
        return None
    for _ in range(max(0, depth)):
        if frame.f_back is None:
            break
        frame = frame.f_back
    code = frame.f_code
    return StackSample(
        module=str(frame.f_globals.get("__name__", "")),
        function=str(code.co_name),
        line=int(frame.f_lineno),
    )


__all__ = [
    "AllocationProfiler",
    "AsyncProfiler",
    "LockAnalyzer",
    "MonitoringCounter",
    "MonitoringProfiler",
    "ProfileLinker",
    "ProfilingError",
    "SamplingProfiler",
    "StackSample",
]

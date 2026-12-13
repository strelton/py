import sys
import threading
from collections import Counter
from dataclasses import dataclass, field
from types import FrameType
from typing import Any, Optional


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

    def __post_init__(self) -> None:
        if self.interval <= 0 or self.limit < 1 or self.depth < 1:
            raise ProfilingError("profiler settings must be positive")

    def start(self, target: Optional[int] = None) -> "SamplingProfiler":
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


class MonitoringCounter:
    def __init__(self, tool_id: int = 4) -> None:
        self.tool_id = int(tool_id)
        self._active = False
        self._count = 0
        self._monitoring: Any = None

    @property
    def available(self) -> bool:
        return hasattr(sys, "monitoring")

    def start(self) -> "MonitoringCounter":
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
    "MonitoringCounter",
    "ProfilingError",
    "SamplingProfiler",
    "StackSample",
]

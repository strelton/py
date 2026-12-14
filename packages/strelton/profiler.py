from __future__ import annotations

from typing import Any

from .observability.profiling import (
    AllocationProfiler,
    AsyncProfiler,
    LockAnalyzer,
    MonitoringCounter,
    MonitoringProfiler,
    ProfileLinker,
    ProfilingError,
    SamplingProfiler,
    StackSample,
)

__all__ = [
    "DEFAULT_SAMPLING_FREQUENCY",
    "MAX_STACK_DEPTH",
    "AllocationProfiler",
    "AsyncProfiler",
    "LockAnalyzer",
    "MonitoringCounter",
    "MonitoringProfiler",
    "ProfileLinker",
    "ProfilingError",
    "SamplingProfiler",
    "StackSample",
    "current_profiler",
    "start_profiler",
    "stop_profiler",
]

DEFAULT_SAMPLING_FREQUENCY = 101
MAX_STACK_DEPTH = 128

_PROFILER = SamplingProfiler()


def start_profiler(**options: Any) -> None:
    _PROFILER.start()


def stop_profiler() -> None:
    _PROFILER.stop()


def current_profiler() -> SamplingProfiler:
    return _PROFILER

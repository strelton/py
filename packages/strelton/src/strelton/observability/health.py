import asyncio
import contextlib
import gc
import os
import platform
import sys
import sysconfig
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

_HISTOGRAM_BUCKETS_MS = (1, 5, 10, 25, 50, 100, 250, 500, 1000)
_MAX_EXTENSIONS = 100


@dataclass
class GCMonitor:
    _active: bool = False
    _start_stats: list[dict[str, int]] = field(default_factory=list)
    _pauses: list[float] = field(default_factory=list)
    _starts: dict[int, float] = field(default_factory=dict)
    _collected: list[int] = field(default_factory=list)
    _uncollectable: list[int] = field(default_factory=list)

    def __enter__(self) -> "GCMonitor":
        self.start()
        return self

    def __exit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        self.stop()

    def start(self) -> None:
        if self._active:
            return
        self._active = True
        self._start_stats = gc.get_stats()
        self._pauses = []
        self._starts = {}
        self._collected = []
        self._uncollectable = []
        gc.callbacks.append(self._callback)

    def stop(self) -> None:
        if not self._active:
            return
        self._active = False
        with contextlib.suppress(ValueError):
            gc.callbacks.remove(self._callback)
        current = gc.get_stats()
        for index, stats in enumerate(current):
            if index < len(self._start_stats):
                start = self._start_stats[index]
                self._collected.append(
                    int(stats.get("collected", 0))
                    - int(start.get("collected", 0))
                )
                self._uncollectable.append(
                    int(stats.get("uncollectable", 0))
                    - int(start.get("uncollectable", 0))
                )

    def snapshot(self) -> dict[str, Any]:
        current = gc.get_stats()
        pauses = [round(value, 3) for value in self._pauses[-100:]]
        return {
            "collections": [
                int(stats.get("collections", 0))
                for stats in current
            ],
            "collected": list(self._collected),
            "uncollectable": list(self._uncollectable),
            "pauses_ms": pauses,
            "max_pause_ms": round(max(self._pauses), 3) if self._pauses else 0.0,
            "total_pause_ms": round(sum(self._pauses), 3),
        }

    def _callback(self, phase: str, info: dict[str, int]) -> None:
        generation = int(info.get("generation", 0))
        if phase == "start":
            self._starts[generation] = time.monotonic()
        elif phase == "stop":
            started = self._starts.pop(generation, None)
            if started is not None:
                self._pauses.append((time.monotonic() - started) * 1000.0)


@dataclass
class LoopLagMonitor:
    interval: float = 1.0
    _task: Optional[Any] = None
    _stopped: bool = False
    _deadline: float = 0.0
    _count: int = 0
    _max_ms: float = 0.0
    _buckets: list[int] = field(
        default_factory=lambda: [0] * (len(_HISTOGRAM_BUCKETS_MS) + 1)
    )

    def start(self) -> "LoopLagMonitor":
        if self._task is not None:
            return self
        loop = asyncio.get_running_loop()
        self._stopped = False
        self._deadline = loop.time() + max(0.001, self.interval)
        self._task = loop.create_task(self._run(loop))
        return self

    async def stop(self) -> dict[str, Any]:
        self._stopped = True
        task = self._task
        self._task = None
        if task is not None:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task
        return self.snapshot()

    def snapshot(self) -> dict[str, Any]:
        return {
            "count": self._count,
            "max_ms": round(self._max_ms, 3),
            "buckets": list(self._buckets),
            "bucket_ms": list(_HISTOGRAM_BUCKETS_MS),
        }

    async def _run(self, loop: asyncio.AbstractEventLoop) -> None:
        while not self._stopped:
            await asyncio.sleep(max(0.0, self._deadline - loop.time()))
            now = loop.time()
            lag_ms = max(0.0, (now - self._deadline) * 1000.0)
            self._record(lag_ms)
            self._deadline += max(0.001, self.interval)
            if now > self._deadline:
                self._deadline = now + max(0.001, self.interval)

    def _record(self, lag_ms: float) -> None:
        self._count += 1
        self._max_ms = max(self._max_ms, lag_ms)
        for index, bucket in enumerate(_HISTOGRAM_BUCKETS_MS):
            if lag_ms <= bucket:
                self._buckets[index] += 1
                return
        self._buckets[-1] += 1


def snapshot() -> dict[str, Any]:
    return {
        "interpreter": interpreter_facts(),
        "memory": memory_facts(),
        "cgroup": cgroup_facts(),
        "gc": gc_stats(),
    }


def interpreter_facts() -> dict[str, Any]:
    free_threaded = False
    gil_enabled = getattr(sys, "_is_gil_enabled", None)
    if callable(gil_enabled):
        with contextlib.suppress(Exception):
            free_threaded = gil_enabled() is False
    if not free_threaded:
        free_threaded = bool(sysconfig.get_config_var("Py_GIL_DISABLED"))
    jit = getattr(sys, "_jit", None)
    return {
        "implementation": platform.python_implementation(),
        "version": platform.python_version(),
        "free_threaded": free_threaded,
        "jit": bool(jit) if jit is not None else None,
        "extensions": _extensions(),
    }


def memory_facts() -> dict[str, Any]:
    status = _proc_status()
    return {
        "rss_bytes": status.get("VmRSS"),
        "peak_rss_bytes": status.get("VmHWM"),
        "threads": status.get("Threads"),
        "file_descriptors": _descriptor_count(),
        "sockets": _socket_count(),
    }


def cgroup_facts() -> dict[str, Any]:
    v2 = Path("/sys/fs/cgroup")
    memory_max = _read_int(v2 / "memory.max")
    memory_current = _read_int(v2 / "memory.current")
    cpu_max = _read_text(v2 / "cpu.max")
    cpu_quota: Optional[int] = None
    cpu_period: Optional[int] = None
    if cpu_max:
        parts = cpu_max.split()
        if len(parts) >= 2 and parts[0] != "max":
            cpu_quota = _to_int(parts[0])
            cpu_period = _to_int(parts[1])
    cpu_stat = _cpu_stat(v2 / "cpu.stat")
    if memory_max is None:
        memory_max = _read_int(v2 / "memory" / "memory.limit_in_bytes")
        memory_current = _read_int(v2 / "memory" / "memory.usage_in_bytes")
        cpu_quota = _read_int(v2 / "cpu" / "cpu.cfs_quota_us")
        cpu_period = _read_int(v2 / "cpu" / "cpu.cfs_period_us")
        cpu_stat = _cpu_stat(v2 / "cpu" / "cpu.stat")
    headroom = None
    if memory_max is not None and memory_current is not None:
        headroom = max(0, memory_max - memory_current)
    return {
        "version": 2 if (v2 / "cgroup.controllers").exists() else 1,
        "memory_limit_bytes": memory_max,
        "memory_current_bytes": memory_current,
        "memory_headroom_bytes": headroom,
        "cpu_quota_us": cpu_quota,
        "cpu_period_us": cpu_period,
        "cpu_periods": cpu_stat.get("nr_periods"),
        "cpu_throttled_periods": cpu_stat.get("nr_throttled"),
        "cpu_throttled_us": cpu_stat.get("throttled_usec"),
    }


def gc_stats() -> dict[str, Any]:
    return {
        "count": list(gc.get_count()),
        "stats": [dict(stats) for stats in gc.get_stats()],
    }


def _proc_status() -> dict[str, int]:
    result: dict[str, int] = {}
    try:
        text = Path("/proc/self/status").read_text(
            encoding="utf-8", errors="replace"
        )
    except OSError:
        return result
    for line in text.splitlines():
        key, _, value = line.partition(":")
        if key not in {"VmRSS", "VmHWM", "Threads"}:
            continue
        number = value.strip().split()
        if not number:
            continue
        value_int = _to_int(number[0])
        if value_int is None:
            continue
        if key != "Threads":
            value_int *= 1024
        result[key] = value_int
    return result


def _descriptor_count() -> Optional[int]:
    try:
        return sum(1 for _ in os.scandir("/proc/self/fd"))
    except OSError:
        return None


def _socket_count() -> Optional[int]:
    count = 0
    try:
        entries = list(os.scandir("/proc/self/fd"))
    except OSError:
        return None
    for entry in entries:
        try:
            target = os.readlink(entry.path)
        except OSError:
            continue
        if target.startswith("socket:["):
            count += 1
    return count


def _extensions() -> list[str]:
    names: list[str] = []
    for name, module in list(sys.modules.items()):
        if len(names) >= _MAX_EXTENSIONS:
            break
        filename = getattr(module, "__file__", None)
        if isinstance(filename, str) and filename.endswith((".so", ".pyd")):
            names.append(name)
    return sorted(names)


def _read_text(path: Path) -> str:
    try:
        if not path.is_file() or path.stat().st_size > 4096:
            return ""
        return path.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return ""


def _read_int(path: Path) -> Optional[int]:
    return _to_int(_read_text(path))


def _to_int(value: object) -> Optional[int]:
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return None


def _cpu_stat(path: Path) -> dict[str, int]:
    result: dict[str, int] = {}
    for line in _read_text(path).splitlines():
        key, _, value = line.partition(" ")
        parsed = _to_int(value)
        if parsed is not None:
            result[key] = parsed
    return result


__all__ = [
    "GCMonitor",
    "LoopLagMonitor",
    "cgroup_facts",
    "gc_stats",
    "interpreter_facts",
    "memory_facts",
    "snapshot",
]

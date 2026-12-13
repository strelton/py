import gc
import time
import tracemalloc
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional


class MemoryMonitorError(ValueError):
    pass


@dataclass(frozen=True)
class MemorySample:
    timestamp: float
    rss_bytes: int
    traced_current: int = 0
    traced_peak: int = 0
    gc_objects: int = 0

    def as_dict(self) -> dict[str, Any]:
        return {
            "timestamp": self.timestamp,
            "rss_bytes": self.rss_bytes,
            "traced_current": self.traced_current,
            "traced_peak": self.traced_peak,
            "gc_objects": self.gc_objects,
        }


@dataclass
class MemoryMonitor:
    limit: int = 100
    memory_limit: Optional[int] = None
    detect_limit: bool = False
    _samples: deque[MemorySample] = field(
        default_factory=deque,
        init=False,
        repr=False,
    )

    def __post_init__(self) -> None:
        if self.memory_limit is None and self.detect_limit:
            self.memory_limit = read_cgroup_limit()
        if self.limit < 1:
            raise MemoryMonitorError("limit must be at least one")
        if self.memory_limit is not None and self.memory_limit <= 0:
            raise MemoryMonitorError("memory limit must be positive")
        self._samples = deque(maxlen=self.limit)

    def sample(
        self,
        *,
        rss_bytes: Optional[int] = None,
        at: Optional[float] = None,
    ) -> MemorySample:
        current = 0
        peak = 0
        if tracemalloc.is_tracing():
            current, peak = tracemalloc.get_traced_memory()
        sample = MemorySample(
            timestamp=time.monotonic() if at is None else float(at),
            rss_bytes=read_rss() if rss_bytes is None else int(rss_bytes),
            traced_current=current,
            traced_peak=peak,
            gc_objects=len(gc.get_objects()),
        )
        if sample.rss_bytes < 0:
            raise MemoryMonitorError("rss must not be negative")
        self._samples.append(sample)
        return sample

    def latest(self) -> Optional[MemorySample]:
        return self._samples[-1] if self._samples else None

    def samples(self) -> list[MemorySample]:
        return list(self._samples)

    def growth(self) -> dict[str, Any]:
        samples = self.samples()
        if len(samples) < 2:
            return {
                "samples": len(samples),
                "growth_bytes": 0,
                "growth_rate": 0.0,
            }
        first = samples[0]
        last = samples[-1]
        elapsed = max(1e-9, last.timestamp - first.timestamp)
        growth = last.rss_bytes - first.rss_bytes
        return {
            "samples": len(samples),
            "growth_bytes": growth,
            "growth_rate": round(growth / elapsed, 3),
        }

    def predict_oom(self, limit_bytes: Optional[int] = None) -> dict[str, Any]:
        limit = self.memory_limit if limit_bytes is None else int(limit_bytes)
        latest = self.latest()
        if latest is None:
            return {
                "risk": "unknown",
                "usage_ratio": None,
                "seconds_to_limit": None,
            }
        if limit is None or limit <= 0:
            return {
                "risk": "unknown",
                "usage_ratio": None,
                "seconds_to_limit": None,
            }
        ratio = latest.rss_bytes / limit
        growth_rate = self.growth()["growth_rate"]
        seconds = (
            max(0.0, (limit - latest.rss_bytes) / growth_rate)
            if growth_rate > 0
            else None
        )
        if ratio >= 0.9 or (seconds is not None and seconds <= 60):
            risk = "high"
        elif ratio >= 0.7 or (seconds is not None and seconds <= 300):
            risk = "medium"
        else:
            risk = "low"
        return {
            "risk": risk,
            "usage_ratio": round(ratio, 4),
            "seconds_to_limit": round(seconds, 3) if seconds is not None else None,
        }

    def snapshot(self, *, event: str = "health") -> dict[str, Any]:
        latest = self.latest()
        return {
            "event": event,
            "latest": latest.as_dict() if latest is not None else None,
            "growth": self.growth(),
            "oom": self.predict_oom(),
            "samples": len(self._samples),
        }

    def clear(self) -> None:
        self._samples.clear()


def read_rss() -> int:
    try:
        status = Path("/proc/self/status").read_text(encoding="utf-8")
    except OSError:
        return 0
    for line in status.splitlines():
        if line.startswith("VmRSS:"):
            parts = line.split()
            if len(parts) >= 2:
                return int(parts[1]) * 1024
    return 0


def read_cgroup_limit() -> Optional[int]:
    for path in (
        "/sys/fs/cgroup/memory.max",
        "/sys/fs/cgroup/memory/memory.limit_in_bytes",
    ):
        try:
            raw = Path(path).read_text(encoding="ascii").strip()
        except OSError:
            continue
        if raw == "max":
            continue
        try:
            value = int(raw)
        except ValueError:
            continue
        if 0 < value < 1 << 60:
            return value
    return None


__all__ = [
    "MemoryMonitor",
    "MemoryMonitorError",
    "MemorySample",
    "read_cgroup_limit",
    "read_rss",
]

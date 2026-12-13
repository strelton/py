import asyncio
import contextlib
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Optional


class LoopWatchError(ValueError):
    pass


@dataclass(frozen=True)
class Stall:
    started_at: float
    duration: float

    def as_dict(self) -> dict[str, float]:
        return {
            "started_at": self.started_at,
            "duration_ms": round(self.duration * 1000.0, 3),
        }


@dataclass
class LoopStallSampler:
    threshold: float = 0.1
    limit: int = 100
    interval: float = 0.05
    started_at: Optional[float] = None
    _last: float = field(init=False, repr=False)
    _stalls: deque[Stall] = field(
        default_factory=deque,
        init=False,
        repr=False,
    )
    _stop: threading.Event = field(
        default_factory=threading.Event,
        init=False,
        repr=False,
    )
    _thread: Optional[threading.Thread] = field(
        default=None,
        init=False,
        repr=False,
    )
    _task: Optional[asyncio.Task[None]] = field(
        default=None,
        init=False,
        repr=False,
    )

    def __post_init__(self) -> None:
        if self.threshold <= 0:
            raise LoopWatchError("threshold must be positive")
        if self.limit < 1:
            raise LoopWatchError("limit must be at least one")
        if self.interval <= 0:
            raise LoopWatchError("interval must be positive")
        self._last = (
            time.monotonic() if self.started_at is None else float(self.started_at)
        )
        self._stalls = deque(maxlen=self.limit)

    def beat(self, at: Optional[float] = None) -> float:
        now = time.monotonic() if at is None else float(at)
        if now < self._last:
            raise LoopWatchError("beats must move forward")
        gap = now - self._last
        self._last = now
        if gap >= self.threshold:
            self._stalls.append(Stall(now - gap, gap))
        return gap

    def start(self) -> "LoopStallSampler":
        if self._thread is not None and self._thread.is_alive():
            return self
        self._stop.clear()
        self._last = time.monotonic()
        self._thread = threading.Thread(
            target=self._run,
            name="strelton-loop-stall",
            daemon=True,
        )
        self._thread.start()
        return self

    async def _run_async(self) -> None:
        while not self._stop.is_set():
            self.beat()
            await asyncio.sleep(self.interval)

    def start_async(self) -> asyncio.Task[None]:
        self._stop.clear()
        self._task = asyncio.get_running_loop().create_task(self._run_async())
        return self._task

    async def stop_async(self) -> None:
        self._stop.set()
        task = self._task
        self._task = None
        if task is not None:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(max(1.0, self.interval * 4))
            self._thread = None

    def stalls(self) -> list[Stall]:
        return list(self._stalls)

    def summary(self) -> dict[str, Any]:
        stalls = self.stalls()
        return {
            "count": len(stalls),
            "maximum_ms": round(
                max((stall.duration for stall in stalls), default=0.0) * 1000.0,
                3,
            ),
            "total_ms": round(
                sum(stall.duration for stall in stalls) * 1000.0,
                3,
            ),
            "threshold_ms": round(self.threshold * 1000.0, 3),
        }

    def reset(self) -> None:
        self._stalls.clear()
        self._last = time.monotonic()

    def _run(self) -> None:
        while not self._stop.wait(self.interval):
            self.beat()


__all__ = ["LoopStallSampler", "LoopWatchError", "Stall"]

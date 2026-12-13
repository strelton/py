from __future__ import annotations

import time
from collections import Counter, deque
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Optional

from .profiling import SamplingProfiler, StackSample


class ContinuousProfileError(ValueError):
    pass


@dataclass(frozen=True)
class ProfileWindow:
    started_at: float
    ended_at: float
    counts: Counter[StackSample]
    dropped: int = 0

    def as_dict(self, top_n: int = 10) -> dict[str, Any]:
        total = sum(self.counts.values())
        return {
            "started_at": self.started_at,
            "ended_at": self.ended_at,
            "samples": total,
            "unique": len(self.counts),
            "dropped": self.dropped,
            "top": [
                {**sample.as_dict(), "count": count}
                for sample, count in self.counts.most_common(top_n)
            ],
        }


class ContinuousProfile:
    def __init__(
        self,
        *,
        window_seconds: float = 60.0,
        max_windows: int = 6,
        max_stacks: int = 100,
        top_n: int = 10,
        clock: Optional[Callable[[], float]] = None,
    ) -> None:
        if window_seconds <= 0 or max_windows < 1 or max_stacks < 1 or top_n < 1:
            raise ContinuousProfileError("continuous profile settings must be positive")
        self.window_seconds = float(window_seconds)
        self.max_windows = int(max_windows)
        self.max_stacks = int(max_stacks)
        self.top_n = int(top_n)
        self._clock = time.monotonic if clock is None else clock
        self._windows: deque[ProfileWindow] = deque(maxlen=self.max_windows)
        self._current: Counter[StackSample] = Counter()
        self._current_started = float(self._clock())
        self._dropped = 0

    def observe(self, sample: StackSample) -> None:
        self._roll()
        if len(self._current) >= self.max_stacks and sample not in self._current:
            self._dropped += 1
            return
        self._current[sample] += 1

    def tick(self, now: Optional[float] = None) -> tuple[ProfileWindow, ...]:
        self._roll(now)
        return self.windows()

    def windows(self) -> tuple[ProfileWindow, ...]:
        return tuple(self._windows)

    def summary(self, now: Optional[float] = None) -> dict[str, Any]:
        self._roll(now)
        counts: Counter[StackSample] = Counter()
        for window in self._windows:
            counts.update(window.counts)
        counts.update(self._current)
        total = sum(counts.values())
        return {
            "window_seconds": self.window_seconds,
            "windows": len(self._windows),
            "samples": total,
            "unique": len(counts),
            "dropped": self._dropped,
            "top": [
                {**sample.as_dict(), "count": count}
                for sample, count in counts.most_common(self.top_n)
            ],
        }

    def reset(self) -> None:
        self._windows.clear()
        self._current.clear()
        self._current_started = float(self._clock())
        self._dropped = 0

    def _roll(self, now: Optional[float] = None) -> None:
        current = float(self._clock() if now is None else now)
        if current - self._current_started < self.window_seconds:
            return
        self._windows.append(
            ProfileWindow(
                started_at=self._current_started,
                ended_at=current,
                counts=Counter(self._current),
                dropped=self._dropped,
            )
        )
        self._current.clear()
        self._dropped = 0
        while current - self._current_started >= self.window_seconds:
            self._current_started += self.window_seconds


class ContinuousProfiler:
    def __init__(
        self,
        *,
        interval: float = 0.01,
        depth: int = 4,
        window_seconds: float = 60.0,
        max_windows: int = 6,
        max_stacks: int = 100,
        top_n: int = 10,
        clock: Optional[Callable[[], float]] = None,
    ) -> None:
        self.profile = ContinuousProfile(
            window_seconds=window_seconds,
            max_windows=max_windows,
            max_stacks=max_stacks,
            top_n=top_n,
            clock=clock,
        )
        self.sampler = SamplingProfiler(
            interval=interval,
            limit=max_stacks,
            depth=depth,
            observer=self.profile.observe,
        )

    def start(self, target: Optional[int] = None) -> ContinuousProfiler:
        self.sampler.start(target)
        return self

    def stop(self) -> ContinuousProfiler:
        self.sampler.stop()
        self.profile.tick()
        return self

    def summary(self) -> dict[str, Any]:
        return self.profile.summary()


def continuous_profile_event(
    profile: ContinuousProfile,
    *,
    handler: Optional[Callable[[dict[str, Any]], Any]] = None,
) -> dict[str, Any]:
    event = {"type": "continuous_profile", **profile.summary()}
    if handler is not None:
        handler(event)
    return event


__all__ = [
    "ContinuousProfile",
    "ContinuousProfileError",
    "ContinuousProfiler",
    "ProfileWindow",
    "continuous_profile_event",
]

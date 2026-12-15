import functools
import inspect
import math
import re
import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Optional

from strelton.core.safe_value import format_attribute, sanitize

_OVERFLOW = "__overflow__"
_MAX_EXEMPLARS = 10
_METRIC_NAME = re.compile(r"[^a-zA-Z0-9_\-.]+")
_METRIC_UNIT = re.compile(r"[^a-zA-Z0-9_]+")
_METRIC_TAG_KEY = re.compile(r"[^a-zA-Z0-9_\-./]+")


@dataclass
class Exemplar:
    value: float
    timestamp: float
    trace_id: str = ""
    span_id: str = ""

    def snapshot(self) -> dict[str, Any]:
        result: dict[str, Any] = {
            "value": self.value,
            "timestamp": self.timestamp,
        }
        if self.trace_id and self.span_id:
            result["trace_id"] = self.trace_id
            result["span_id"] = self.span_id
        return result


class ExponentialHistogram:
    def __init__(self, scale: int = 2) -> None:
        if scale < 0 or scale > 8:
            raise ValueError("scale must be between 0 and 8")
        self.scale = scale
        self.base = 2.0 ** (2.0 ** -scale)
        self.count = 0
        self.sum = 0.0
        self.min: Optional[float] = None
        self.max: Optional[float] = None
        self.zero_count = 0
        self.buckets: dict[int, int] = {}
        self.exemplars: list[Exemplar] = []
        self._lock = threading.Lock()

    def observe(
        self,
        value: float,
        exemplar: Optional[Exemplar] = None,
    ) -> None:
        number = float(value)
        if number < 0:
            raise ValueError("histogram values must be non-negative")
        with self._lock:
            self.count += 1
            self.sum += number
            self.min = number if self.min is None else min(self.min, number)
            self.max = number if self.max is None else max(self.max, number)
            if number == 0:
                self.zero_count += 1
            else:
                index = math.floor(math.log(number) / math.log(self.base))
                self.buckets[index] = self.buckets.get(index, 0) + 1
            if exemplar is not None:
                self.exemplars.append(exemplar)
                del self.exemplars[:-_MAX_EXEMPLARS]

    def merge(self, other: "ExponentialHistogram") -> None:
        if self.scale != other.scale:
            raise ValueError("histograms must use the same scale")
        with self._lock:
            self.count += other.count
            self.sum += other.sum
            if other.min is not None:
                self.min = other.min if self.min is None else min(self.min, other.min)
            if other.max is not None:
                self.max = other.max if self.max is None else max(self.max, other.max)
            self.zero_count += other.zero_count
            for index, count in other.buckets.items():
                self.buckets[index] = self.buckets.get(index, 0) + count
            self.exemplars.extend(other.exemplars)
            del self.exemplars[:-_MAX_EXEMPLARS]

    def quantile(self, q: float) -> Optional[float]:
        if self.count == 0:
            return None
        if q <= 0:
            return self.min
        if q >= 1:
            return self.max
        target = q * self.count
        if target <= self.zero_count:
            return 0.0
        seen = self.zero_count
        for index in sorted(self.buckets):
            seen += self.buckets[index]
            if seen >= target:
                lower = self.base ** index
                upper = lower * self.base
                fraction = (target - (seen - self.buckets[index])) / self.buckets[index]
                return float(lower + fraction * (upper - lower))
        return self.max

    def snapshot(self) -> dict[str, Any]:
        return {
            "scale": self.scale,
            "count": self.count,
            "sum": self.sum,
            "min": self.min,
            "max": self.max,
            "zero_count": self.zero_count,
            "buckets": [
                {
                    "index": index,
                    "lower": self.base ** index,
                    "upper": self.base ** (index + 1),
                    "count": self.buckets[index],
                }
                for index in sorted(self.buckets)
            ],
            "exemplars": [exemplar.snapshot() for exemplar in self.exemplars],
        }


class CardinalityGuard:
    def __init__(self, max_values: int = 100) -> None:
        self.max_values = max(0, int(max_values))
        self._values: dict[tuple[str, str], set[str]] = {}
        self._overflow: dict[tuple[str, str], int] = {}
        self._lock = threading.Lock()

    def apply(
        self,
        name: str,
        tags: Optional[Mapping[str, Any]],
    ) -> dict[str, Any]:
        if not tags:
            return {}
        result: dict[str, Any] = {}
        with self._lock:
            for key, value in tags.items():
                text = str(value)
                bucket = self._values.setdefault((name, str(key)), set())
                if text in bucket:
                    result[str(key)] = value
                elif len(bucket) < self.max_values:
                    bucket.add(text)
                    result[str(key)] = value
                else:
                    result[str(key)] = _OVERFLOW
                    self._overflow[(name, str(key))] = (
                        self._overflow.get((name, str(key)), 0) + 1
                    )
        return result

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "max_values": self.max_values,
                "values": {
                    f"{name}.{key}": len(values)
                    for (name, key), values in sorted(self._values.items())
                },
                "overflow": {
                    f"{name}.{key}": count
                    for (name, key), count in sorted(self._overflow.items())
                },
            }


_DEFAULT_GUARD = CardinalityGuard(100)


def counter(
    name: str,
    value: float = 1.0,
    *,
    unit: Optional[str] = None,
    tags: Optional[Mapping[str, Any]] = None,
    guard: Optional[CardinalityGuard] = None,
) -> Optional[str]:
    return capture_metric(
        name,
        "counter",
        float(value),
        unit=unit,
        tags=tags,
        guard=guard,
    )


def gauge(
    name: str,
    value: float,
    *,
    unit: Optional[str] = None,
    tags: Optional[Mapping[str, Any]] = None,
    guard: Optional[CardinalityGuard] = None,
) -> Optional[str]:
    return capture_metric(
        name,
        "gauge",
        float(value),
        unit=unit,
        tags=tags,
        guard=guard,
    )


def distribution(
    name: str,
    value: float,
    *,
    unit: Optional[str] = None,
    tags: Optional[Mapping[str, Any]] = None,
    guard: Optional[CardinalityGuard] = None,
) -> Optional[str]:
    histogram = ExponentialHistogram()
    histogram.observe(float(value), _exemplar(float(value)))
    return capture_histogram(
        name,
        histogram,
        unit=unit,
        tags=tags,
        guard=guard,
    )


def set_metric(
    name: str,
    value: Any,
    *,
    unit: Optional[str] = None,
    tags: Optional[Mapping[str, Any]] = None,
    guard: Optional[CardinalityGuard] = None,
) -> Optional[str]:
    return capture_metric(
        name,
        "set",
        str(value),
        unit=unit,
        tags=tags,
        guard=guard,
    )


def capture_metric(
    name: str,
    metric_type: str,
    value: Any,
    *,
    unit: Optional[str] = None,
    tags: Optional[Mapping[str, Any]] = None,
    guard: Optional[CardinalityGuard] = None,
) -> Optional[str]:
    from strelton._facade import capture_event

    event: dict[str, Any] = {
        "type": "metric",
        "event_type": "metric",
        "metric_type": metric_type,
        "name": _metric_name(name),
        "value": sanitize(value),
    }
    normalized_unit = _metric_unit(unit)
    if normalized_unit:
        event["unit"] = normalized_unit
    cleaned = _tags(name, tags, guard)
    if cleaned:
        event["tags"] = cleaned
    return capture_event(event)


def capture_histogram(
    name: str,
    histogram: ExponentialHistogram,
    *,
    unit: Optional[str] = None,
    tags: Optional[Mapping[str, Any]] = None,
    guard: Optional[CardinalityGuard] = None,
) -> Optional[str]:
    from strelton._facade import capture_event

    event: dict[str, Any] = {
        "type": "metric",
        "event_type": "metric",
        "metric_type": "distribution",
        "name": _metric_name(name),
        "value": histogram.snapshot(),
    }
    normalized_unit = _metric_unit(unit)
    if normalized_unit:
        event["unit"] = normalized_unit
    cleaned = _tags(name, tags, guard)
    if cleaned:
        event["tags"] = cleaned
    return capture_event(event)


class Timer:
    def __init__(
        self,
        name: str,
        *,
        unit: str = "ms",
        tags: Optional[Mapping[str, Any]] = None,
        guard: Optional[CardinalityGuard] = None,
    ) -> None:
        self.name = name
        self.unit = unit
        self.tags = tags
        self.guard = guard
        self._started = 0.0

    def __enter__(self) -> "Timer":
        self._started = time.perf_counter()
        return self

    def __exit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        self.record(time.perf_counter() - self._started)

    async def __aenter__(self) -> "Timer":
        self._started = time.perf_counter()
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        self.record(time.perf_counter() - self._started)

    def record(self, seconds: float) -> None:
        value = seconds * 1000.0 if self.unit == "ms" else seconds
        distribution(
            self.name,
            value,
            unit=self.unit,
            tags=self.tags,
            guard=self.guard,
        )

    def __call__(self, function: Callable[..., Any]) -> Callable[..., Any]:
        if inspect.iscoroutinefunction(function):

            @functools.wraps(function)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                started = time.perf_counter()
                try:
                    return await function(*args, **kwargs)
                finally:
                    self.record(time.perf_counter() - started)

            return async_wrapper

        @functools.wraps(function)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            started = time.perf_counter()
            try:
                return function(*args, **kwargs)
            finally:
                self.record(time.perf_counter() - started)

        return wrapper


def timer(
    name: str,
    *,
    unit: str = "ms",
    tags: Optional[Mapping[str, Any]] = None,
    guard: Optional[CardinalityGuard] = None,
) -> Timer:
    return Timer(name, unit=unit, tags=tags, guard=guard)


def _metric_name(name: Any) -> str:
    return _METRIC_NAME.sub("_", str(name))[:200] or "metric"


def _metric_unit(unit: Optional[str]) -> str:
    return _METRIC_UNIT.sub("", str(unit))[:40] if unit else ""


def _metric_tag_key(key: Any) -> str:
    return _METRIC_TAG_KEY.sub("", str(key))[:100] or "tag"


def _tags(
    name: str,
    tags: Optional[Mapping[str, Any]],
    guard: Optional[CardinalityGuard],
) -> dict[str, Any]:
    if not tags:
        return {}
    active = guard or _DEFAULT_GUARD
    cleaned = active.apply(name, tags)
    return {
        _metric_tag_key(key): format_attribute(value)
        for key, value in cleaned.items()
    }


def _exemplar(value: float) -> Optional[Exemplar]:
    try:
        from .tracing import current_span

        span = current_span()
    except Exception:
        span = None
    if span is None:
        return Exemplar(value=value, timestamp=time.time())
    return Exemplar(
        value=value,
        timestamp=time.time(),
        trace_id=span.trace_id,
        span_id=span.span_id,
    )


__all__ = [
    "CardinalityGuard",
    "Exemplar",
    "ExponentialHistogram",
    "Timer",
    "capture_histogram",
    "capture_metric",
    "counter",
    "distribution",
    "gauge",
    "set_metric",
    "timer",
]

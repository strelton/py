import functools
import inspect
import math
import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Optional

from strelton.core.safe_value import (
    safe_float,
    safe_int,
    safe_items,
    safe_text,
    sanitize,
)

_OVERFLOW = "__overflow__"
_MAX_EXEMPLARS = 10


@dataclass
class Exemplar:
    value: float
    timestamp: float
    trace_id: str = ""
    span_id: str = ""

    def snapshot(self) -> dict[str, Any]:
        return {
            "value": self.value,
            "timestamp": self.timestamp,
            "trace_id": self.trace_id,
            "span_id": self.span_id,
        }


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

    def percentile(self, quantile: float) -> Optional[float]:
        if not 0.0 <= quantile <= 1.0:
            raise ValueError("quantile must be between 0 and 1")
        with self._lock:
            total = self.count
            if total == 0:
                return None
            target = max(1, math.ceil(total * quantile))
            if self.zero_count >= target:
                return 0.0
            seen = self.zero_count
            for index in sorted(self.buckets):
                seen += self.buckets[index]
                if seen >= target:
                    lower = self.base**index
                    upper = self.base ** (index + 1)
                    return float((lower + upper) / 2.0)
            return float(self.max) if self.max is not None else 0.0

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
            return float(self.max) if self.max is not None else None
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
        self.max_values = max(0, safe_int(max_values, 100))
        self._values: dict[tuple[str, str], set[str]] = {}
        self._overflow: dict[tuple[str, str], int] = {}
        self._lock = threading.Lock()

    def apply(
        self,
        name: str,
        tags: Optional[Mapping[str, Any]],
    ) -> dict[str, Any]:
        name_text = safe_text(name)
        items = safe_items(tags)
        if not items:
            return {}
        result: dict[str, Any] = {}
        with self._lock:
            for key, value in items:
                key_text = safe_text(key)
                text = safe_text(value)
                bucket_key = (name_text, key_text)
                bucket = self._values.setdefault(bucket_key, set())
                if text in bucket:
                    result[key_text] = value
                elif len(bucket) < self.max_values:
                    bucket.add(text)
                    result[key_text] = value
                else:
                    result[key_text] = _OVERFLOW
                    self._overflow[bucket_key] = (
                        self._overflow.get(bucket_key, 0) + 1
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
        safe_float(value),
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
        safe_float(value),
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
    numeric = safe_float(value)
    histogram.observe(numeric, _exemplar(numeric))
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
        safe_text(value),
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

    name_text = safe_text(name, limit=200)
    event: dict[str, Any] = {
        "type": "metric",
        "event_type": "metric",
        "metric_type": safe_text(metric_type),
        "name": name_text,
        "value": sanitize(value),
    }
    unit_text = safe_text(unit, limit=40)
    if unit_text:
        event["unit"] = unit_text
    cleaned = _tags(name_text, tags, guard)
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

    try:
        snapshot = histogram.snapshot()
    except Exception:
        return None
    name_text = safe_text(name, limit=200)
    event: dict[str, Any] = {
        "type": "metric",
        "event_type": "metric",
        "metric_type": "distribution",
        "name": name_text,
        "value": snapshot,
    }
    unit_text = safe_text(unit, limit=40)
    if unit_text:
        event["unit"] = unit_text
    cleaned = _tags(name_text, tags, guard)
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
        self.name = safe_text(name)
        self.unit = safe_text(unit) if unit is not None else "ms"
        self.tags = tags
        self.guard = guard
        self._started = 0.0
        self.histogram = ExponentialHistogram()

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
        numeric = safe_float(seconds)
        value = numeric * 1000.0 if self.unit == "ms" else numeric
        self.histogram.observe(value)
        distribution(
            self.name,
            value,
            unit=self.unit,
            tags=self.tags,
            guard=self.guard,
        )

    def percentile(self, quantile: float) -> Optional[float]:
        return self.histogram.percentile(quantile)

    def snapshot(self) -> dict[str, Any]:
        return {
            "count": self.histogram.count,
            "sum": self.histogram.sum,
            "min": self.histogram.min,
            "max": self.histogram.max,
            "p50": self.percentile(0.5),
            "p90": self.percentile(0.9),
            "p99": self.percentile(0.99),
            "unit": self.unit,
        }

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


def _tags(
    name: str,
    tags: Optional[Mapping[str, Any]],
    guard: Optional[CardinalityGuard],
) -> dict[str, Any]:
    if not safe_items(tags):
        return {}
    active = guard if isinstance(guard, CardinalityGuard) else _DEFAULT_GUARD
    cleaned = active.apply(name, tags)
    return {
        safe_text(key, limit=100): sanitize(value)
        for key, value in safe_items(cleaned)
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

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Optional

from .core.safe_value import safe_items, safe_text
from .observability.metrics import (
    CardinalityGuard,
    Exemplar,
    ExponentialHistogram,
    Timer,
    capture_histogram,
    capture_metric,
    counter,
    set_metric,
    timer,
)
from .observability.metrics import distribution as _distribution
from .observability.metrics import gauge as _gauge

__all__ = [
    "CardinalityGuard",
    "Exemplar",
    "ExponentialHistogram",
    "Timer",
    "capture_histogram",
    "capture_metric",
    "count",
    "distribution",
    "gauge",
    "set_metric",
    "timer",
    "timing",
]


def _attributes(
    attributes: Optional[Mapping[str, Any]],
    tags: Optional[Mapping[str, Any]],
) -> Optional[Mapping[str, Any]]:
    if attributes is None:
        return tags
    if tags is None:
        return attributes
    merged = dict(safe_items(tags))
    merged.update(safe_items(attributes))
    return merged


def count(
    name: str,
    value: float,
    unit: Optional[str] = None,
    attributes: Optional[Mapping[str, Any]] = None,
    *,
    tags: Optional[Mapping[str, Any]] = None,
) -> Optional[str]:
    return counter(name, value, unit=unit, tags=_attributes(attributes, tags))


def gauge(
    name: str,
    value: float,
    unit: Optional[str] = None,
    attributes: Optional[Mapping[str, Any]] = None,
    *,
    tags: Optional[Mapping[str, Any]] = None,
) -> Optional[str]:
    return _gauge(name, value, unit=unit, tags=_attributes(attributes, tags))


def distribution(
    name: str,
    value: float,
    unit: Optional[str] = None,
    attributes: Optional[Mapping[str, Any]] = None,
    *,
    tags: Optional[Mapping[str, Any]] = None,
) -> Optional[str]:
    return _distribution(name, value, unit=unit, tags=_attributes(attributes, tags))


def timing(
    name: str,
    value: float,
    unit: Optional[str] = None,
    attributes: Optional[Mapping[str, Any]] = None,
    *,
    tags: Optional[Mapping[str, Any]] = None,
) -> Optional[str]:
    return _distribution(
        name,
        value,
        unit=safe_text(unit) or "second",
        tags=_attributes(attributes, tags),
    )

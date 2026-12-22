import contextvars
import threading
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from typing import Optional

from .safe_value import safe_iter, safe_text

ALL_CATEGORIES = frozenset(
    {
        "ai",
        "errors",
        "jobs",
        "logs",
        "metrics",
        "performance",
        "profiling",
        "replay",
        "sessions",
        "tracing",
    }
)
STRICT_CATEGORIES = frozenset({"errors"})
STRICT_REGIONS = frozenset({"ch", "eea", "eu", "gb", "uk"})
_CATEGORY_ALIASES = frozenset({"all"})


class ConsentState:
    __slots__ = ("_categories", "_lock")

    def __init__(self, categories: Optional[Iterable[str]] = None) -> None:
        self._lock = threading.Lock()
        self._categories = (
            _normalize(categories)
            if categories is not None
            else ALL_CATEGORIES
        )

    def allows(self, category: str) -> bool:
        return category in self._categories

    def set(self, categories: Iterable[str]) -> None:
        normalized = _normalize(categories)
        with self._lock:
            self._categories = normalized

    def withdraw(self, categories: Optional[Iterable[str]] = None) -> None:
        with self._lock:
            if categories is None:
                self._categories = frozenset()
            else:
                self._categories = self._categories - _normalize(categories)

    def snapshot(self) -> frozenset[str]:
        return self._categories


_consent = ConsentState()
_request_consent: contextvars.ContextVar[Optional[frozenset[str]]] = (
    contextvars.ContextVar("strelton_consent", default=None)
)


def default_for_region(region: str) -> frozenset[str]:
    if safe_text(region).strip().lower() in STRICT_REGIONS:
        return STRICT_CATEGORIES
    return ALL_CATEGORIES


def set_default_consent(categories: Iterable[str]) -> None:
    _consent.set(categories)


def set_consent(categories: Iterable[str]) -> None:
    _consent.set(categories)


def get_consent() -> tuple[str, ...]:
    overlay = _request_consent.get()
    values = overlay if overlay is not None else _consent.snapshot()
    return tuple(sorted(values))


def withdraw_consent(categories: Optional[Iterable[str]] = None) -> None:
    _consent.withdraw(categories)


def allows(category: str) -> bool:
    overlay = _request_consent.get()
    if overlay is not None:
        return category in overlay
    return _consent.allows(category)


@contextmanager
def consent_scope(categories: Iterable[str]) -> Iterator[None]:
    token = _request_consent.set(_normalize(categories))
    try:
        yield
    finally:
        _request_consent.reset(token)


def _normalize(categories: Iterable[str]) -> frozenset[str]:
    if isinstance(categories, str):
        text = safe_text(categories)
        values = {text} if text else set()
    else:
        values = {
            text
            for item in safe_iter(categories)
            if (text := safe_text(item))
        }
    if values & _CATEGORY_ALIASES:
        return ALL_CATEGORIES
    unknown = values - ALL_CATEGORIES
    if unknown:
        raise ValueError(f"unknown consent categories: {', '.join(sorted(unknown))}")
    return frozenset(values)


__all__ = [
    "ALL_CATEGORIES",
    "STRICT_CATEGORIES",
    "STRICT_REGIONS",
    "ConsentState",
    "allows",
    "consent_scope",
    "default_for_region",
    "get_consent",
    "set_consent",
    "set_default_consent",
    "withdraw_consent",
]

import contextvars
import threading
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from typing import Any

_global: dict[str, Any] = {}
_global_lock = threading.Lock()
_current: contextvars.ContextVar[tuple[dict[str, Any], ...]] = contextvars.ContextVar(
    "strelton_current",
    default=(),
)
_isolation: contextvars.ContextVar[tuple[dict[str, Any], ...]] = contextvars.ContextVar(
    "strelton_isolation",
    default=(),
)


def configure_global(values: Mapping[str, Any]) -> None:
    with _global_lock:
        for key, value in values.items():
            if value is None:
                _global.pop(key, None)
            else:
                _global[key] = value


def clear_global() -> None:
    with _global_lock:
        _global.clear()


def global_values() -> dict[str, Any]:
    with _global_lock:
        return dict(_global)


@contextmanager
def scope(**values: Any) -> Iterator[None]:
    frames = _current.get()
    token = _current.set((*frames, dict(values)))
    try:
        yield
    finally:
        _current.reset(token)


@contextmanager
def isolation(**values: Any) -> Iterator[None]:
    frames = _isolation.get()
    token = _isolation.set((*frames, dict(values)))
    try:
        yield
    finally:
        _isolation.reset(token)


def merged() -> dict[str, Any]:
    result = global_values()
    for frame in _isolation.get():
        result.update(frame)
    for frame in _current.get():
        result.update(frame)
    return result


def snapshot() -> contextvars.Context:
    return contextvars.copy_context()


def run_in_context(
    context: contextvars.Context,
    func: Callable[..., Any],
    *args: Any,
    **kwargs: Any,
) -> Any:
    return context.run(func, *args, **kwargs)


__all__ = [
    "clear_global",
    "configure_global",
    "global_values",
    "isolation",
    "merged",
    "run_in_context",
    "scope",
    "snapshot",
]

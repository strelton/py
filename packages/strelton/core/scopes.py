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
_IDENTIFIER_KEYS = frozenset(
    {
        "anonymousid",
        "deviceid",
        "distinctid",
        "email",
        "ip",
        "ipaddress",
        "requestid",
        "sessionid",
        "user",
        "userid",
    }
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


def clear_identifiers() -> None:
    with _global_lock:
        for key in list(_global):
            if _normalize_key(key) in _IDENTIFIER_KEYS:
                _global.pop(key, None)
    for variable in (_current, _isolation):
        frames = variable.get()
        variable.set(tuple(_clean_frame(frame) for frame in frames))


def _clean_frame(frame: dict[str, Any]) -> dict[str, Any]:
    return {
        key: value
        for key, value in frame.items()
        if _normalize_key(key) not in _IDENTIFIER_KEYS
    }


def _normalize_key(key: Any) -> str:
    if not isinstance(key, str):
        return ""
    return "".join(character for character in key.lower() if character.isalnum())


def run_in_context(
    context: contextvars.Context,
    func: Callable[..., Any],
    *args: Any,
    **kwargs: Any,
) -> Any:
    return context.run(func, *args, **kwargs)


__all__ = [
    "clear_global",
    "clear_identifiers",
    "configure_global",
    "global_values",
    "isolation",
    "merged",
    "run_in_context",
    "scope",
    "snapshot",
]

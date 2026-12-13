from collections.abc import Callable
from typing import Any, Optional

__version__ = "0.0.1"

_LAZY = {
    "Config": ("config", "Config"),
    "Connection": ("connection", "Connection"),
    "Transport": ("transport", "Transport"),
    "TransportConfig": ("transport", "TransportConfig"),
    "isolation": ("scopes", "isolation"),
    "merged": ("scopes", "merged"),
    "scope": ("scopes", "scope"),
}


def init(
    dsn: Optional[str] = None,
    *,
    environment: Optional[str] = None,
    release: Optional[str] = None,
    debug: Optional[bool] = None,
    dry_run: Optional[bool] = None,
    sample_rate: Optional[float] = None,
    mode: Optional[str] = None,
    handler: Optional[Callable[[dict[str, Any]], None]] = None,
) -> bool:
    from ._facade import init as _init

    return _init(
        dsn,
        environment=environment,
        release=release,
        debug=debug,
        dry_run=dry_run,
        sample_rate=sample_rate,
        mode=mode,
        handler=handler,
    )


def capture_exception(exc: BaseException, **extra: Any) -> Optional[str]:
    from ._facade import capture_exception as _capture_exception

    return _capture_exception(exc, **extra)


def capture_message(
    message: str,
    severity: str = "error",
    **extra: Any,
) -> Optional[str]:
    from ._facade import capture_message as _capture_message

    return _capture_message(message, severity, **extra)


def configure_scope(**values: Any) -> None:
    from ._facade import configure_scope as _configure_scope

    _configure_scope(**values)


def flush(timeout: Optional[float] = None) -> bool:
    from ._facade import flush as _flush

    return _flush(timeout)


def close(timeout: Optional[float] = None) -> None:
    from ._facade import close as _close

    _close(timeout)


def is_initialized() -> bool:
    from ._facade import is_initialized as _is_initialized

    return _is_initialized()


def __getattr__(name: str) -> Any:
    target = _LAZY.get(name)
    if target is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    import importlib

    module = importlib.import_module(f".{target[0]}", __name__)
    value = getattr(module, target[1])
    globals()[name] = value
    return value


__all__ = [
    "Config",
    "Connection",
    "Transport",
    "TransportConfig",
    "__version__",
    "capture_exception",
    "capture_message",
    "close",
    "configure_scope",
    "flush",
    "init",
    "is_initialized",
    "isolation",
    "merged",
    "scope",
]

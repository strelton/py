from __future__ import annotations

from typing import Any, Optional

from .observability.logs import capture_log

__all__ = ["debug", "error", "fatal", "info", "trace", "warning"]


def _emit(level: str, message: str, **kwargs: Any) -> Optional[str]:
    return capture_log(message, level, **kwargs)


def trace(message: str, **kwargs: Any) -> Optional[str]:
    return _emit("debug", message, **kwargs)


def debug(message: str, **kwargs: Any) -> Optional[str]:
    return _emit("debug", message, **kwargs)


def info(message: str, **kwargs: Any) -> Optional[str]:
    return _emit("info", message, **kwargs)


def warning(message: str, **kwargs: Any) -> Optional[str]:
    return _emit("warning", message, **kwargs)


def error(message: str, **kwargs: Any) -> Optional[str]:
    return _emit("error", message, **kwargs)


def fatal(message: str, **kwargs: Any) -> Optional[str]:
    return _emit("fatal", message, **kwargs)

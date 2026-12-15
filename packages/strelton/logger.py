from __future__ import annotations

from typing import Any, Optional

from .observability.logs import (
    _MESSAGE_PARAMETER_PREFIX,
    _format_parameters,
    capture_log,
)

__all__ = ["debug", "error", "fatal", "info", "trace", "warning"]

_OPTIONS = frozenset(
    {"attributes", "exception", "logger", "policy", "sampler", "template"}
)


def _emit(level: str, message: str, **kwargs: Any) -> Optional[str]:
    parameters = {
        key: value for key, value in kwargs.items() if key not in _OPTIONS
    }
    options = {
        key: value for key, value in kwargs.items() if key in _OPTIONS
    }
    if parameters:
        attributes = dict(options.pop("attributes", None) or {})
        for key, value in parameters.items():
            attributes[f"{_MESSAGE_PARAMETER_PREFIX}{str(key)[:100]}"] = value
        attributes.setdefault("sentry.message.template", message)
        attributes.setdefault("sentry.origin", "auto.logger.log")
        options["attributes"] = attributes
        options.setdefault("template", message)
        message = _format_parameters(message, parameters)
    return capture_log(message, level, **options)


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

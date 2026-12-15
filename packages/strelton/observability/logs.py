import logging
import random
import re
import threading
from collections.abc import Mapping
from contextlib import suppress
from dataclasses import dataclass, field
from typing import Any, Optional, cast

from strelton.core.safe_value import format_attribute
from strelton.core.stack import capture_exception as exception_snapshot
from strelton.core.stack import normalize_message

_LEVELS = frozenset(
    {"debug", "info", "notice", "warning", "warn", "error", "fatal", "critical"}
)
_ERROR_LEVELS = frozenset({"error", "fatal", "critical"})
_NUMBER = re.compile(r"(?<![\w.])\d+(?:\.\d+)?(?![\w.])")
_QUOTED = re.compile(r"'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\"")
_DEFAULT_ATTRIBUTES = frozenset(
    {
        "duration_ms",
        "job_id",
        "logger",
        "method",
        "request_id",
        "route",
        "sentry.message.template",
        "sentry.origin",
        "service",
        "span_id",
        "status_code",
        "trace_id",
        "user_id",
    }
)
_MESSAGE_PARAMETER_PREFIX = "sentry.message.parameters."
_ACTIVE = threading.local()
_STANDARD_RECORD_FIELDS = frozenset(
    logging.LogRecord("", 0, "", 0, "", (), None).__dict__
) | {"asctime", "message"}


@dataclass
class LogPolicy:
    allowed_attributes: Optional[frozenset[str]] = _DEFAULT_ATTRIBUTES
    max_message: int = 1024
    max_attributes: int = 50


@dataclass
class LogSampler:
    rates: dict[str, float] = field(default_factory=dict)
    seed: Optional[int] = None
    _random: random.Random = field(init=False, repr=False)
    _kept: dict[str, int] = field(default_factory=dict, init=False)
    _dropped: dict[str, int] = field(default_factory=dict, init=False)
    _lock: threading.Lock = field(default_factory=threading.Lock, init=False, repr=False)

    def __post_init__(self) -> None:
        self._random = random.Random(self.seed)

    def allow(self, level: str) -> bool:
        normalized = _level(level)
        if normalized in _ERROR_LEVELS:
            return True
        rate = self.rates.get(normalized, 1.0)
        try:
            rate = float(rate)
        except (TypeError, ValueError):
            rate = 1.0
        keep = rate >= 1.0 or (
            rate > 0.0 and self._random.random() < rate
        )
        with self._lock:
            target = self._kept if keep else self._dropped
            target[normalized] = target.get(normalized, 0) + 1
        return keep

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "kept": dict(self._kept),
                "dropped": dict(self._dropped),
            }


def capture_log(
    message: str,
    level: str = "info",
    *,
    template: Optional[str] = None,
    attributes: Optional[Mapping[str, Any]] = None,
    exception: Optional[BaseException] = None,
    logger: Optional[str] = None,
    policy: Optional[LogPolicy] = None,
    sampler: Optional[LogSampler] = None,
) -> Optional[str]:
    from strelton._facade import capture_event

    from .tracing import current_span

    active = policy or LogPolicy()
    normalized_level = _level(level)
    if sampler is not None and not sampler.allow(normalized_level):
        return None
    text = normalize_message(str(message), active.max_message)
    event: dict[str, Any] = {
        "type": "log",
        "event_type": "log",
        "level": normalized_level,
        "message": text,
        "template": _template(template, text, active.max_message),
    }
    if logger:
        event["logger"] = str(logger)[:200]
    cleaned = _attributes(attributes, active)
    if cleaned:
        event["attributes"] = cleaned
    if exception is not None:
        snapshot = exception_snapshot(exception)
        if normalized_level in _ERROR_LEVELS:
            event.update(snapshot)
            event["event_type"] = "exception"
            event["log_template"] = event["template"]
            event["level"] = normalized_level
        else:
            event["exception"] = snapshot
    span = current_span()
    if span is not None:
        event.setdefault("trace_id", span.trace_id)
        event.setdefault("span_id", span.span_id)
    return capture_event(event)


def extract_template(message: str, max_length: int = 1024) -> str:
    normalized = normalize_message(message, max_length)
    normalized = _QUOTED.sub("<str>", normalized)
    normalized = _NUMBER.sub("<num>", normalized)
    if len(normalized) > max_length:
        normalized = normalized[:max_length] + "...[truncated]"
    return normalized


def structlog_processor(
    logger: Any,
    method_name: str,
    event_dict: dict[str, Any],
) -> dict[str, Any]:
    message = event_dict.get("event", event_dict.get("message", ""))
    attributes = {
        key: value
        for key, value in event_dict.items()
        if key
        not in {
            "event",
            "message",
            "level",
            "exc_info",
            "logger",
            "timestamp",
        }
    }
    exception = _exception(event_dict.get("exc_info"))
    capture_log(
        str(message),
        str(event_dict.get("level", method_name)),
        attributes=attributes,
        exception=exception,
        logger=getattr(logger, "name", None),
    )
    return event_dict


def loguru_sink(message: Any) -> None:
    record = getattr(message, "record", None)
    if not isinstance(record, Mapping):
        return
    level = getattr(record.get("level"), "name", "info")
    exception = _exception(record.get("exception"))
    if exception is None:
        candidate = getattr(record.get("exception"), "value", None)
        if isinstance(candidate, BaseException):
            exception = candidate
    extra = record.get("extra")
    attributes = dict(extra) if isinstance(extra, Mapping) else None
    capture_log(
        str(record.get("message", "")),
        str(level),
        attributes=attributes,
        exception=exception,
        logger=str(record.get("name", "")) or None,
    )


def json_logger_adapter(record: Mapping[str, Any]) -> Optional[str]:
    message = record.get("message", record.get("event", ""))
    level = record.get("level", record.get("levelname", "info"))
    attributes = {
        key: value
        for key, value in record.items()
        if key not in {"message", "event", "level", "levelname", "logger"}
    }
    return capture_log(
        str(message),
        str(level),
        attributes=attributes,
        logger=str(record.get("logger", "")) or None,
    )


class StreltonLogHandler(logging.Handler):
    def __init__(
        self,
        level: int = logging.INFO,
        *,
        sampler: Optional[LogSampler] = None,
        policy: Optional[LogPolicy] = None,
    ) -> None:
        super().__init__(level)
        self.sampler = sampler
        self.policy = policy

    def emit(self, record: logging.LogRecord) -> None:
        if getattr(_ACTIVE, "active", False):
            return
        if record.name == "strelton" or record.name.startswith("strelton."):
            return
        try:
            _ACTIVE.active = True
            exception = None
            if record.exc_info and record.exc_info[1] is not None:
                exception = record.exc_info[1]
            attributes = {
                key: getattr(record, key)
                for key in _DEFAULT_ATTRIBUTES
                if key != "logger" and hasattr(record, key)
            }
            for key, value in record.__dict__.items():
                if key in _STANDARD_RECORD_FIELDS or key.startswith("_"):
                    continue
                attributes.setdefault(key, value)
            if record.args:
                for key, value in _record_parameters(record.args).items():
                    attributes[f"{_MESSAGE_PARAMETER_PREFIX}{key[:100]}"] = value
                attributes["sentry.message.template"] = str(record.msg)
            attributes["sentry.origin"] = "auto.logger.log"
            capture_log(
                safe_log_message(record),
                _record_level(record),
                attributes={
                    "logger": record.name,
                    **attributes,
                },
                exception=exception,
                logger=record.name,
                policy=self.policy,
                sampler=self.sampler,
            )
        except Exception:
            return
        finally:
            _ACTIVE.active = False


_MARKER = "_strelton_log_handler"


def install_log_handler(
    logger: Optional[logging.Logger] = None,
    level: int = logging.INFO,
    *,
    sampler: Optional[LogSampler] = None,
    policy: Optional[LogPolicy] = None,
) -> StreltonLogHandler:
    target = logger or logging.getLogger()
    for handler in target.handlers:
        if getattr(handler, _MARKER, False):
            return cast(StreltonLogHandler, handler)
    handler = StreltonLogHandler(level, sampler=sampler, policy=policy)
    setattr(handler, _MARKER, True)
    target.addHandler(handler)
    return handler


def uninstall_log_handler(
    handler: Optional[StreltonLogHandler] = None,
) -> None:
    targets = [logging.getLogger()]
    for value in logging.Logger.manager.loggerDict.values():
        if isinstance(value, logging.Logger):
            targets.append(value)
    for target in targets:
        for existing in list(target.handlers):
            if not getattr(existing, _MARKER, False):
                continue
            if handler is not None and existing is not handler:
                continue
            target.removeHandler(existing)
            existing.close()


def _template(
    template: Optional[str],
    message: str,
    max_length: int,
) -> str:
    if template:
        return extract_template(template, max_length)
    return extract_template(message, max_length)


def _attributes(
    attributes: Optional[Mapping[str, Any]],
    policy: LogPolicy,
) -> dict[str, Any]:
    if not attributes:
        return {}
    result: dict[str, Any] = {}
    for key, value in attributes.items():
        if (
            policy.allowed_attributes is not None
            and key not in policy.allowed_attributes
            and not key.startswith(_MESSAGE_PARAMETER_PREFIX)
        ):
            continue
        if value is None:
            continue
        cleaned = format_attribute(value)
        result[str(key)[:100]] = cleaned
        if len(result) >= policy.max_attributes:
            break
    return result


def _record_parameters(args: Any) -> dict[str, Any]:
    if isinstance(args, Mapping):
        return {str(key): value for key, value in args.items()}
    if isinstance(args, tuple):
        return {str(index): value for index, value in enumerate(args)}
    return {"0": args}


def _format_parameters(message: str, parameters: Mapping[str, Any]) -> str:
    values = _SafeDict({str(key): value for key, value in parameters.items()})
    try:
        return message.format_map(values)
    except Exception:
        return message


class _SafeDict(dict[str, Any]):
    def __missing__(self, key: str) -> str:
        return "{" + key + "}"


def _exception(value: Any) -> Optional[BaseException]:
    if isinstance(value, BaseException):
        return value
    if isinstance(value, tuple) and len(value) >= 2:
        candidate = value[1]
        if isinstance(candidate, BaseException):
            return candidate
    return None


def safe_log_message(record: Any) -> str:
    try:
        return str(record.getMessage())
    except Exception:
        try:
            message = str(getattr(record, "msg", ""))
        except Exception:
            message = "<unformattable log record>"
        args = getattr(record, "args", ())
        if args:
            with suppress(Exception):
                message = f"{message} {args!r}"
        return message


def _level(level: str) -> str:
    normalized = str(level).strip().lower()
    if normalized == "warn":
        return "warning"
    return normalized if normalized in _LEVELS else "info"


def _record_level(record: logging.LogRecord) -> str:
    name = str(getattr(record, "levelname", "")).strip().lower()
    if name in _LEVELS:
        return _level(name)
    levelno = getattr(record, "levelno", None)
    if isinstance(levelno, int):
        if levelno >= logging.CRITICAL:
            return "critical"
        if levelno >= logging.ERROR:
            return "error"
        if levelno >= logging.WARNING:
            return "warning"
        if levelno >= logging.INFO:
            return "info"
        return "debug"
    return "info"


__all__ = [
    "LogPolicy",
    "LogSampler",
    "StreltonLogHandler",
    "capture_log",
    "extract_template",
    "install_log_handler",
    "json_logger_adapter",
    "loguru_sink",
    "safe_log_message",
    "structlog_processor",
    "uninstall_log_handler",
]

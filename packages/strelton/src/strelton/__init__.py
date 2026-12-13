from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any, Optional

__version__ = "0.4.5"

__path__.append(str(Path(__file__).with_name("_compat")))

_LAZY = {
    "CheckInError": ("jobs", "CheckInError"),
    "CheckInStatus": ("jobs", "CheckInStatus"),
    "Config": ("config", "Config"),
    "Connection": ("connection", "Connection"),
    "RedactionPolicy": ("redaction", "RedactionPolicy"),
    "Redactor": ("redaction", "Redactor"),
    "consent_scope": ("consent", "consent_scope"),
    "Span": ("tracing", "Span"),
    "TraceContext": ("tracing", "TraceContext"),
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
    tracing: Optional[bool] = None,
    traces_sample_rate: Optional[float] = None,
    handler: Optional[Callable[[dict[str, Any]], None]] = None,
    remote_config: Any = None,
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
        tracing=tracing,
        traces_sample_rate=traces_sample_rate,
        handler=handler,
        remote_config=remote_config,
    )


def capture_exception(exc: BaseException, **extra: Any) -> Optional[str]:
    from ._facade import capture_exception as _capture_exception

    return _capture_exception(exc, **extra)


def get_remote_config() -> dict[str, Any]:
    from ._facade import get_remote_config as _get_remote_config

    return _get_remote_config()


def apply_remote_config(remote: Any) -> bool:
    from ._facade import apply_remote_config as _apply_remote_config

    return _apply_remote_config(remote)


def get_telemetry() -> dict[str, Any]:
    from ._facade import get_telemetry as _get_telemetry

    return _get_telemetry()


def capture_event(event: dict[str, Any]) -> Optional[str]:
    from ._facade import capture_event as _capture_event

    return _capture_event(event)


def capture_check_in(
    check_in_id: str,
    status: str,
    **options: Any,
) -> Optional[str]:
    from .runtime.jobs import capture_check_in as _capture_check_in

    return _capture_check_in(check_in_id, status, **options)


def monitor(
    name: str,
    schedule: Optional[str] = None,
    environment: Optional[str] = None,
) -> Any:
    from .runtime.jobs import monitor as _monitor

    return _monitor(name, schedule, environment)


def manifest() -> dict[str, Any]:
    from .core.manifest import data_manifest

    return data_manifest()


def lambda_handler(
    function: Optional[Callable[..., Any]] = None,
    *,
    flush_timeout: Optional[float] = 2.0,
) -> Any:
    from .integrations.serverless import lambda_handler as _lambda_handler

    return _lambda_handler(function, flush_timeout=flush_timeout)


def azure_function_handler(
    function: Optional[Callable[..., Any]] = None,
    *,
    flush_timeout: Optional[float] = 2.0,
) -> Any:
    from .integrations.serverless import azure_function_handler as _azure_function_handler

    return _azure_function_handler(function, flush_timeout=flush_timeout)


def capture_log(
    message: str,
    level: str = "info",
    **kwargs: Any,
) -> Optional[str]:
    from .observability.logs import capture_log as _capture_log

    return _capture_log(message, level, **kwargs)


def capture_session(
    name: str,
    status: str,
    **kwargs: Any,
) -> Optional[str]:
    from .observability.sessions import capture_session as _capture_session

    return _capture_session(name, status, **kwargs)


def request_session(
    name: str,
    **kwargs: Any,
) -> Any:
    from .observability.sessions import request_session as _request_session

    return _request_session(name, **kwargs)


def process_session(
    name: str,
    **kwargs: Any,
) -> Any:
    from .observability.sessions import process_session as _process_session

    return _process_session(name, **kwargs)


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


def add_breadcrumb(
    category: str,
    message: Any,
    *,
    level: str = "info",
    data: Optional[dict[str, Any]] = None,
) -> bool:
    from ._facade import add_breadcrumb as _add_breadcrumb

    return _add_breadcrumb(category, message, level=level, data=data)


def get_breadcrumbs() -> tuple[dict[str, Any], ...]:
    from ._facade import get_breadcrumbs as _get_breadcrumbs

    return _get_breadcrumbs()


def clear_breadcrumbs() -> None:
    from ._facade import clear_breadcrumbs as _clear_breadcrumbs

    _clear_breadcrumbs()


def get_init_diagnostics() -> dict[str, Any]:
    from ._facade import get_init_diagnostics as _get_init_diagnostics

    return _get_init_diagnostics()


def get_dedupe_stats() -> dict[str, dict[str, Any]]:
    from ._facade import get_dedupe_stats as _get_dedupe_stats

    return _get_dedupe_stats()


def clear_dedupe() -> None:
    from ._facade import clear_dedupe as _clear_dedupe

    _clear_dedupe()


def set_consent(categories: Iterable[str]) -> None:
    from ._facade import set_consent as _set_consent

    _set_consent(categories)


def get_consent() -> tuple[str, ...]:
    from ._facade import get_consent as _get_consent

    return _get_consent()


def withdraw_consent(categories: Optional[Iterable[str]] = None) -> None:
    from ._facade import withdraw_consent as _withdraw_consent

    _withdraw_consent(categories)


def flush(timeout: Optional[float] = None) -> bool:
    from ._facade import flush as _flush

    return _flush(timeout)


def close(timeout: Optional[float] = None) -> None:
    from ._facade import close as _close

    _close(timeout)


def is_initialized() -> bool:
    from ._facade import is_initialized as _is_initialized

    return _is_initialized()


def instrument_http() -> list[str]:
    from .observability.tracing import instrument_http as _instrument_http

    return _instrument_http()


def redact(value: Any, policy: Optional[Any] = None) -> Any:
    from .core.redaction import redact as _redact

    return _redact(value, policy)


def start_span(
    name: str,
    op: str = "function",
    attributes: Optional[Mapping[str, Any]] = None,
    links: Optional[Sequence[Mapping[str, Any]]] = None,
    sampled: Optional[bool] = None,
) -> Any:
    from .observability.tracing import start_span as _start_span

    return _start_span(
        name,
        op=op,
        attributes=attributes,
        links=links,
        sampled=sampled,
    )


def start_transaction(
    name: str,
    op: str = "http.server",
    attributes: Optional[Mapping[str, Any]] = None,
    links: Optional[Sequence[Mapping[str, Any]]] = None,
    trace_context: Optional[Any] = None,
    sampled: Optional[bool] = None,
) -> Any:
    from .observability.tracing import start_transaction as _start_transaction

    return _start_transaction(
        name,
        op=op,
        attributes=attributes,
        links=links,
        trace_context=trace_context,
        sampled=sampled,
    )


def continue_trace(headers: Mapping[str, Any]) -> Any:
    from .observability.tracing import continue_trace as _continue_trace

    return _continue_trace(headers)


def trace(
    name: Optional[str] = None,
    op: str = "function",
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    from .observability.tracing import trace as _trace

    return _trace(name, op)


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
    "RedactionPolicy",
    "Redactor",
    "Span",
    "TraceContext",
    "Transport",
    "TransportConfig",
    "__version__",
    "add_breadcrumb",
    "apply_remote_config",
    "azure_function_handler",
    "capture_check_in",
    "capture_event",
    "capture_exception",
    "capture_log",
    "capture_message",
    "capture_session",
    "clear_breadcrumbs",
    "clear_dedupe",
    "close",
    "configure_scope",
    "consent_scope",
    "continue_trace",
    "flush",
    "get_breadcrumbs",
    "get_consent",
    "get_dedupe_stats",
    "get_init_diagnostics",
    "get_remote_config",
    "get_telemetry",
    "init",
    "instrument_http",
    "is_initialized",
    "isolation",
    "lambda_handler",
    "manifest",
    "merged",
    "monitor",
    "process_session",
    "redact",
    "request_session",
    "scope",
    "set_consent",
    "start_span",
    "start_transaction",
    "trace",
    "withdraw_consent",
]

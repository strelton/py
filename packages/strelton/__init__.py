from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any, Optional

__version__ = "1.6.7"

__path__.append(str(Path(__file__).with_name("_compat")))

_capture_exception_impl: Optional[Callable[..., Optional[str]]] = None
_capture_message_impl: Optional[Callable[..., Optional[str]]] = None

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
    "Scope": ("scopes", "Scope"),
    "Transport": ("transport", "Transport"),
    "TransportConfig": ("transport", "TransportConfig"),
    "add_attachment": ("_facade", "add_attachment"),
    "capture_feedback": ("_facade", "capture_feedback"),
    "capture_replay": ("_facade", "capture_replay"),
    "capture_replay_event": ("_facade", "capture_replay_event"),
    "capture_trace_context": ("_facade", "capture_trace_context"),
    "end_session": ("_facade", "end_session"),
    "flush_async": ("_facade", "flush_async"),
    "flush_replay": ("_facade", "flush_replay"),
    "get_baggage": ("_facade", "get_baggage"),
    "get_current_scope": ("_facade", "get_current_scope"),
    "get_current_span": ("_facade", "get_current_span"),
    "get_global_scope": ("_facade", "get_global_scope"),
    "get_isolation_scope": ("_facade", "get_isolation_scope"),
    "get_replay_id": ("_facade", "get_replay_id"),
    "get_replay_stats": ("_facade", "get_replay_stats"),
    "get_traceparent": ("_facade", "get_traceparent"),
    "isolation_scope": ("_facade", "isolation_scope"),
    "last_event_id": ("_facade", "last_event_id"),
    "new_scope": ("_facade", "new_scope"),
    "new_trace": ("_facade", "new_trace"),
    "remove_attribute": ("_facade", "remove_attribute"),
    "set_attribute": ("_facade", "set_attribute"),
    "set_attributes": ("_facade", "set_attributes"),
    "set_context": ("_facade", "set_context"),
    "set_extra": ("_facade", "set_extra"),
    "set_level": ("_facade", "set_level"),
    "set_organization": ("_facade", "set_organization"),
    "set_tag": ("_facade", "set_tag"),
    "set_tags": ("_facade", "set_tags"),
    "set_tenant": ("_facade", "set_tenant"),
    "set_transaction_name": ("_facade", "set_transaction_name"),
    "set_user": ("_facade", "set_user"),
    "trace_context_from_otel": ("_facade", "trace_context_from_otel"),
    "start_replay": ("_facade", "start_replay"),
    "start_session": ("_facade", "start_session"),
    "stop_replay": ("_facade", "stop_replay"),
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
    allowed_hosts: Optional[Sequence[str]] = None,
    handler: Optional[Callable[[dict[str, Any]], None]] = None,
    remote_config: Any = None,
    strict: bool = False,
    **options: Any,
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
        allowed_hosts=allowed_hosts,
        handler=handler,
        remote_config=remote_config,
        strict=strict,
        **options,
    )


def capture_exception(exc: Any = None, **extra: Any) -> Optional[str]:
    global _capture_exception_impl
    impl = _capture_exception_impl
    if impl is None:
        from ._facade import capture_exception as _capture

        impl = _capture
        _capture_exception_impl = _capture
    return impl(exc, **extra)


def get_remote_config() -> dict[str, Any]:
    from ._facade import get_remote_config as _get_remote_config

    return _get_remote_config()


def apply_remote_config(remote: Any) -> bool:
    from ._facade import apply_remote_config as _apply_remote_config

    return _apply_remote_config(remote)


def get_telemetry() -> dict[str, Any]:
    from ._facade import get_telemetry as _get_telemetry

    return _get_telemetry()


def stats() -> dict[str, Any]:
    from ._facade import stats as _stats

    return _stats()


def active_span_count() -> int:
    from .observability.tracing import active_span_count as _active_span_count

    return _active_span_count()


def capture_event(
    event: dict[str, Any],
    hint: Optional[dict[str, Any]] = None,
    **kwargs: Any,
) -> Optional[str]:
    from ._facade import capture_event as _capture_event

    return _capture_event(event, hint, **kwargs)


def capture_check_in(
    check_in_id: Optional[str] = None,
    status: str = "in_progress",
    *,
    monitor_slug: Optional[str] = None,
    monitor_config: Optional[dict[str, Any]] = None,
    **options: Any,
) -> Optional[str]:
    from .runtime.jobs import capture_check_in as _capture_check_in

    return _capture_check_in(
        check_in_id,
        status,
        monitor_slug=monitor_slug,
        monitor_config=monitor_config,
        **options,
    )


def capture_checkin(
    monitor_slug: Optional[str] = None,
    check_in_id: Optional[str] = None,
    status: str = "in_progress",
    **options: Any,
) -> Optional[str]:
    from .runtime.jobs import capture_check_in as _capture_check_in

    return _capture_check_in(
        check_in_id,
        status,
        monitor_slug=monitor_slug,
        **options,
    )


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
    severity: Optional[str] = None,
    **extra: Any,
) -> Optional[str]:
    global _capture_message_impl
    impl = _capture_message_impl
    if impl is None:
        from ._facade import capture_message as _capture

        impl = _capture
        _capture_message_impl = _capture
    return impl(message, severity, **extra)


def configure_scope(
    callback: Optional[Callable[[Any], None]] = None,
    **values: Any,
) -> Any:
    from ._facade import configure_scope as _configure_scope

    return _configure_scope(callback, **values)


def add_breadcrumb(
    category: str = "default",
    message: Any = "",
    *,
    level: str = "info",
    data: Optional[dict[str, Any]] = None,
    timestamp: Optional[float] = None,
    crumb: Optional[dict[str, Any]] = None,
    hint: Optional[dict[str, Any]] = None,
    **kwargs: Any,
) -> bool:
    from ._facade import add_breadcrumb as _add_breadcrumb

    return _add_breadcrumb(
        category,
        message,
        level=level,
        data=data,
        timestamp=timestamp,
        crumb=crumb,
        hint=hint,
        **kwargs,
    )


def get_breadcrumbs() -> tuple[dict[str, Any], ...]:
    from ._facade import get_breadcrumbs as _get_breadcrumbs

    return _get_breadcrumbs()


def clear_breadcrumbs() -> None:
    from ._facade import clear_breadcrumbs as _clear_breadcrumbs

    _clear_breadcrumbs()


def get_init_diagnostics() -> dict[str, Any]:
    from ._facade import get_init_diagnostics as _get_init_diagnostics

    return _get_init_diagnostics()


def init_option_sources() -> dict[str, Any]:
    from ._facade import init_option_sources as _init_option_sources

    return _init_option_sources()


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


def flush_report(timeout: Optional[float] = None) -> dict[str, Any]:
    from ._facade import flush_report as _flush_report

    return _flush_report(timeout)


def close(timeout: Optional[float] = 5.0) -> dict[str, Any]:
    from ._facade import close as _close

    return _close(timeout)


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
    name: str = "",
    op: str = "function",
    attributes: Optional[Mapping[str, Any]] = None,
    links: Optional[Sequence[Mapping[str, Any]]] = None,
    sampled: Optional[bool] = None,
    start_timestamp: Optional[float] = None,
    bind: bool = True,
    parent_span: Any = None,
    trace_context: Any = None,
) -> Any:
    from .observability.tracing import start_span as _start_span

    return _start_span(
        name,
        op=op,
        attributes=attributes,
        links=links,
        sampled=sampled,
        start_timestamp=start_timestamp,
        bind=bind,
        parent_span=parent_span,
        trace_context=trace_context,
    )


def start_transaction(
    name: str = "",
    op: str = "http.server",
    attributes: Optional[Mapping[str, Any]] = None,
    links: Optional[Sequence[Mapping[str, Any]]] = None,
    trace_context: Optional[Any] = None,
    sampled: Optional[bool] = None,
    start_timestamp: Optional[float] = None,
    bind: bool = True,
    parent_span: Any = None,
    source: Optional[str] = None,
    transaction: Optional[str] = None,
    **options: Any,
) -> Any:
    from .observability.tracing import start_transaction as _start_transaction

    return _start_transaction(
        name,
        op=op,
        attributes=attributes,
        links=links,
        trace_context=trace_context,
        sampled=sampled,
        start_timestamp=start_timestamp,
        bind=bind,
        parent_span=parent_span,
        source=source,
        transaction=transaction,
        **options,
    )


def continue_trace(headers: Mapping[str, Any]) -> Any:
    from .observability.tracing import continue_trace as _continue_trace

    return _continue_trace(headers)


def trace(
    func: Any = None,
    *,
    name: Optional[str] = None,
    op: str = "function",
    attributes: Optional[Mapping[str, Any]] = None,
    active: bool = True,
) -> Any:
    from .observability.tracing import trace as _trace

    if isinstance(func, str) and name is None:
        name = func
        func = None
    return _trace(func, name=name, op=op, attributes=attributes, active=active)


def __getattr__(name: str) -> Any:
    if name in {"crons", "logger", "metrics", "profiler"}:
        import importlib

        module = importlib.import_module(f".{name}", __name__)
        globals()[name] = module
        return module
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
    "Scope",
    "Span",
    "TraceContext",
    "Transport",
    "TransportConfig",
    "__version__",
    "active_span_count",
    "add_attachment",
    "add_breadcrumb",
    "apply_remote_config",
    "azure_function_handler",
    "capture_check_in",
    "capture_checkin",
    "capture_event",
    "capture_exception",
    "capture_feedback",
    "capture_log",
    "capture_message",
    "capture_replay",
    "capture_replay_event",
    "capture_session",
    "capture_trace_context",
    "clear_breadcrumbs",
    "clear_dedupe",
    "close",
    "configure_scope",
    "consent_scope",
    "continue_trace",
    "end_session",
    "flush",
    "flush_async",
    "flush_replay",
    "flush_report",
    "get_baggage",
    "get_breadcrumbs",
    "get_consent",
    "get_current_scope",
    "get_current_span",
    "get_dedupe_stats",
    "get_global_scope",
    "get_init_diagnostics",
    "get_isolation_scope",
    "get_remote_config",
    "get_replay_id",
    "get_replay_stats",
    "get_telemetry",
    "get_traceparent",
    "init",
    "init_option_sources",
    "instrument_http",
    "is_initialized",
    "isolation",
    "isolation_scope",
    "lambda_handler",
    "last_event_id",
    "logger",
    "manifest",
    "merged",
    "metrics",
    "monitor",
    "new_scope",
    "new_trace",
    "process_session",
    "profiler",
    "redact",
    "remove_attribute",
    "request_session",
    "scope",
    "set_attribute",
    "set_attributes",
    "set_consent",
    "set_context",
    "set_extra",
    "set_level",
    "set_organization",
    "set_tag",
    "set_tags",
    "set_tenant",
    "set_transaction_name",
    "set_user",
    "start_replay",
    "start_session",
    "start_span",
    "start_transaction",
    "stats",
    "stop_replay",
    "trace",
    "trace_context_from_otel",
    "withdraw_consent",
]

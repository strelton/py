from __future__ import annotations

import contextlib
import logging
import os
import sys
import threading
import time
import traceback
import uuid
from collections.abc import Callable, Iterable, Iterator, Sequence
from typing import Any, Optional

from . import __version__
from .core import telemetry
from .core.breadcrumbs import add_breadcrumb as breadcrumb_add
from .core.breadcrumbs import clear_breadcrumbs as breadcrumb_clear
from .core.breadcrumbs import configure_breadcrumbs, set_before_breadcrumb
from .core.breadcrumbs import get_breadcrumbs as breadcrumb_snapshot
from .core.config import Config, debug_logger
from .core.consent import allows, default_for_region, set_default_consent
from .core.consent import get_consent as consent_snapshot
from .core.consent import set_consent as consent_set
from .core.consent import withdraw_consent as consent_withdraw
from .core.dedupe import Deduplicator, event_fingerprint
from .core.filters import ErrorFilter
from .core.hooks import Hooks, install_hooks
from .core.hooks import capture_message as message_snapshot
from .core.redaction import Redactor
from .core.safe_value import sanitize
from .core.scopes import (
    Scope,
    clear_identifiers,
    configure_global,
    merged,
)
from .core.scopes import current_scope as _current_scope_view
from .core.scopes import global_scope as _global_scope_view
from .core.scopes import isolation as _isolation
from .core.scopes import isolation_scope as _isolation_scope_view
from .core.scopes import scope as _scope
from .core.stack import capture_exception as exception_snapshot
from .observability.logging_bridge import StreltonLoggingHandler, install_logging, uninstall_logging
from .observability.transport import Priority, Transport, TransportConfig
from .ops.inventory import install_exit_hook
from .ops.remote_config import RemoteConfig
from .runtime.process import process_identity
from .runtime.reloader import detect_reloader

_LOCK = threading.Lock()
_state: Optional[_State] = None
_INIT_ATTEMPTS = 0
_DUPLICATE_INITS = 0


class _State:
    def __init__(
        self,
        config: Config,
        transport: Transport,
        hooks: Hooks,
        handler: Optional[Callable[[dict[str, Any]], None]],
        redactor: Redactor,
        error_filter: ErrorFilter,
        deduplicator: Deduplicator,
        breadcrumb_handler: Optional[StreltonLoggingHandler] = None,
        remote: Optional[RemoteConfig] = None,
        effective_sample_rate: float = 1.0,
        effective_traces_sample_rate: float = 0.1,
        import_snapshot: Optional[Any] = None,
        before_send: Optional[Callable[..., Any]] = None,
        before_send_transaction: Optional[Callable[..., Any]] = None,
        before_breadcrumb: Optional[Callable[..., Any]] = None,
        event_scrubber: Optional[Callable[..., Any]] = None,
        attach_stacktrace: bool = False,
        server_name: str = "",
        dist: str = "",
        options: Optional[dict[str, Any]] = None,
    ) -> None:
        self.config = config
        self.transport = transport
        self.hooks = hooks
        self.handler = handler
        self.redactor = redactor
        self.error_filter = error_filter
        self.deduplicator = deduplicator
        self.breadcrumb_handler = breadcrumb_handler
        self.remote = remote
        self.effective_sample_rate = effective_sample_rate
        self.effective_traces_sample_rate = effective_traces_sample_rate
        self.import_snapshot = import_snapshot
        self.before_send = before_send
        self.before_send_transaction = before_send_transaction
        self.before_breadcrumb = before_breadcrumb
        self.event_scrubber = event_scrubber
        self.attach_stacktrace = attach_stacktrace
        self.server_name = server_name
        self.dist = dist
        self.options = options or {}
        self.last_event_id: Optional[str] = None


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
    remote_config: Optional[RemoteConfig] = None,
    **options: Any,
) -> bool:
    duplicate = _record_init_attempt()
    if remote_config is not None and remote_config.expired():
        raise ValueError("remote config has expired")
    reloader = detect_reloader()
    if not reloader.should_init:
        if duplicate:
            logging.getLogger("strelton").warning(
                "strelton.init called while initialized in a reloader parent; "
                "leaving the existing state untouched"
            )
        return False
    if duplicate:
        logging.getLogger("strelton").warning(
            "strelton.init called while already initialized; replacing state"
        )
    env = dict(os.environ)
    if dsn is not None:
        env["STRELTON_DSN"] = dsn
    if environment is not None:
        env["STRELTON_ENVIRONMENT"] = environment
    if release is not None:
        env["STRELTON_RELEASE"] = release
    if debug is not None:
        env["STRELTON_DEBUG"] = "1" if debug else "0"
    if dry_run is not None:
        env["STRELTON_DRY_RUN"] = "1" if dry_run else "0"
    if sample_rate is not None:
        env["STRELTON_SAMPLE_RATE"] = str(sample_rate)
    if tracing is not None:
        env["STRELTON_TRACING"] = "1" if tracing else "0"
    if traces_sample_rate is not None:
        env["STRELTON_TRACES_SAMPLE_RATE"] = str(traces_sample_rate)
    if options.get("enable_tracing") is not None and tracing is None:
        env["STRELTON_TRACING"] = "1" if options["enable_tracing"] else "0"
    profiling = options.get("profiling")
    if profiling is None and options.get("profiles_sample_rate") is not None:
        profiling = float(options["profiles_sample_rate"]) > 0
    if profiling is not None:
        env["STRELTON_PROFILING"] = "1" if profiling else "0"
    if options.get("max_breadcrumbs") is not None:
        env["STRELTON_MAX_BREADCRUMBS"] = str(options["max_breadcrumbs"])
    if options.get("send_default_pii"):
        env["STRELTON_REDACTION_IP"] = "keep"
    config = Config.from_environment(env, allowed_hosts=allowed_hosts)
    if not config.enabled or config.connection is None:
        return False
    set_default_consent(
        config.consent_default or default_for_region(config.region)
    )
    connection = config.connection
    selected = mode or config.process_model
    if config.dry_run:
        selected = "dry_run"
    elif selected not in {"inline", "thread", "at_exit", "dry_run"}:
        selected = "thread"
    transport = Transport(
        TransportConfig(endpoint=connection.envelope_url, mode=selected)
    )
    logger = debug_logger(config)
    effective_sample_rate, effective_traces = _effective_rates(config, remote_config)
    breadcrumb_limit = _effective_breadcrumbs(config, remote_config)
    import_snapshot = (
        install_exit_hook(config.importtime_path) if config.importtime_path else None
    )

    def sink(event: dict[str, Any]) -> None:
        state = _state
        if state is not None:
            _deliver(state, event, _priority(event))

    hooks = install_hooks(sink)
    redactor = Redactor.from_config(config)
    configure_breadcrumbs(
        max_items=breadcrumb_limit,
        redactor=redactor,
        logging=config.breadcrumbs_logging,
        http=config.breadcrumbs_http,
        db=config.breadcrumbs_db,
    )
    set_before_breadcrumb(options.get("before_breadcrumb"))
    breadcrumb_handler = (
        install_logging(level=getattr(logging, config.log_level, logging.INFO))
        if config.breadcrumbs_logging
        else None
    )
    state = _State(
        config,
        transport,
        hooks,
        handler,
        redactor,
        ErrorFilter.from_config(config),
        Deduplicator(config.dedupe_window, config.dedupe_max_entries),
        breadcrumb_handler,
        remote_config,
        effective_sample_rate,
        effective_traces,
        import_snapshot,
        before_send=options.get("before_send"),
        before_send_transaction=options.get("before_send_transaction"),
        before_breadcrumb=options.get("before_breadcrumb"),
        event_scrubber=options.get("event_scrubber"),
        attach_stacktrace=bool(options.get("attach_stacktrace", False)),
        server_name=str(options.get("server_name") or ""),
        dist=str(options.get("dist") or ""),
        options=dict(options),
    )
    global _state
    with _LOCK:
        previous = _state
        _state = state
        if previous is not None:
            previous.hooks.uninstall()
            if (
                previous.breadcrumb_handler is not None
                and previous.breadcrumb_handler is not breadcrumb_handler
            ):
                uninstall_logging(previous.breadcrumb_handler)
            previous.transport.close()
    for integration in options.get("integrations") or ():
        setup = getattr(integration, "setup", None) or getattr(
            integration, "setup_once", None
        )
        if callable(setup):
            try:
                setup()
            except Exception:
                logging.getLogger("strelton").warning(
                    "integration setup failed: %s", type(integration).__name__
                )
    logger.debug("strelton initialised")
    from .observability.tracing import configure_tracing, instrument_http, set_span_sink

    configure_tracing(
        config.tracing_enabled,
        effective_traces,
        options.get("traces_sampler"),
    )
    set_span_sink(lambda event: _deliver(state, event, Priority.DEFAULT))
    if config.tracing_enabled:
        instrument_http()
    if config.profiling:
        from .profiler import start_profiler

        start_profiler()
    with contextlib.suppress(Exception):
        from .runtime.crashfiles import deliver_crash_files

        deliver_crash_files()
    return True


def capture_exception(
    exc: Any = None,
    *,
    scope: Optional[Any] = None,
    **extra: Any,
) -> Optional[str]:
    state = _state
    if state is None:
        return None
    if exc is None:
        exc = sys.exc_info()[1]
    if isinstance(exc, tuple) and len(exc) == 3:
        exc = exc[1]
    if not isinstance(exc, BaseException):
        raise TypeError("capture_exception requires an exception")
    event = exception_snapshot(exc)
    event["event_type"] = "exception"
    event.setdefault("level", "error")
    event.update(extra)
    _apply_scope(event, scope)
    enriched = _deliver(state, event, Priority.ERROR)
    return str(enriched["event_id"])


def capture_message(
    message: str,
    severity: Optional[str] = None,
    *,
    level: Optional[str] = None,
    scope: Optional[Any] = None,
    **extra: Any,
) -> Optional[str]:
    state = _state
    if state is None:
        return None
    selected = level or severity or "info"
    event = message_snapshot(message, selected)
    event["event_type"] = "message"
    event["level"] = selected
    event.update(extra)
    _apply_scope(event, scope)
    if state.attach_stacktrace:
        event.setdefault("stacktrace", {"frames": _stack_frames()})
    enriched = _deliver(state, event, _priority(event))
    return str(enriched["event_id"])


def capture_event(
    event: dict[str, Any],
    hint: Optional[dict[str, Any]] = None,
    scope: Optional[Any] = None,
    **scope_kwargs: Any,
) -> Optional[str]:
    state = _state
    if state is None:
        return None
    priority = scope_kwargs.pop("priority", Priority.DEFAULT)
    prepared = dict(event)
    if hint:
        prepared.setdefault("hint", dict(hint))
    prepared.update(scope_kwargs)
    _apply_scope(prepared, scope)
    enriched = _deliver(state, prepared, priority)
    return str(enriched["event_id"])


def _apply_scope(event: dict[str, Any], scope: Optional[Any]) -> None:
    if scope is None:
        return
    if isinstance(scope, Scope):
        scope.apply_to_event(event)
    elif isinstance(scope, dict):
        Scope(dict(scope)).apply_to_event(event)
    else:
        for key in (
            "tags",
            "contexts",
            "extra",
            "user",
            "level",
            "fingerprint",
            "transaction",
            "attributes",
            "attachments",
        ):
            value = getattr(scope, key, None)
            if value is not None:
                event[key] = value


def _stack_frames(limit: int = 50) -> list[dict[str, Any]]:
    frames = []
    for frame in traceback.extract_stack()[:-2][-limit:]:
        frames.append(
            {
                "filename": frame.filename,
                "function": frame.name,
                "lineno": frame.lineno,
                "module": frame.name,
                "in_app": True,
            }
        )
    return frames


def get_current_scope() -> Scope:
    return _current_scope_view()


def get_global_scope() -> Scope:
    return _global_scope_view()


def get_isolation_scope() -> Scope:
    return _isolation_scope_view()


def set_tag(key: str, value: Any) -> None:
    _current_scope_view().set_tag(key, value)


def set_tags(tags: dict[str, object]) -> None:
    _current_scope_view().set_tags(tags)


def set_context(key: str, value: dict[str, Any]) -> None:
    _current_scope_view().set_context(key, value)


def set_extra(key: str, value: Any) -> None:
    _current_scope_view().set_extra(key, value)


def set_user(value: Optional[dict[str, Any]]) -> None:
    _current_scope_view().set_user(value)


def set_level(value: str) -> None:
    _current_scope_view().set_level(value)


def set_attribute(key: str, value: Any) -> None:
    _current_scope_view().set_attribute(key, value)


def set_attributes(attributes: dict[str, object]) -> None:
    _current_scope_view().set_attributes(attributes)


def remove_attribute(key: str) -> None:
    _current_scope_view().remove_attribute(key)


@contextlib.contextmanager
def new_scope(**values: Any) -> Iterator[Scope]:
    with _scope(**values):
        yield _current_scope_view()


@contextlib.contextmanager
def isolation_scope(**values: Any) -> Iterator[Scope]:
    with _isolation(**values):
        yield _isolation_scope_view()


def add_attachment(
    data: Any = None,
    filename: Optional[str] = None,
    path: Optional[str] = None,
    content_type: Optional[str] = None,
    **options: Any,
) -> None:
    import mimetypes
    from pathlib import Path

    from .observability.attachments import AttachmentPolicy, capture_attachment

    if data is None:
        data = options.get("bytes")
    if callable(data):
        data = data()
    if path is not None:
        source = Path(path)
        data = source.read_bytes()
        filename = filename or source.name
    if not isinstance(data, (bytes, bytearray)):
        raise TypeError("attachment data must be bytes or a path")
    name = filename or "attachment"
    guessed = mimetypes.guess_type(name)[0] or "application/octet-stream"
    policy = AttachmentPolicy(
        allowed_types=frozenset(
            {
                "application/json",
                "application/octet-stream",
                "application/pdf",
                "application/zip",
                "image/gif",
                "image/jpeg",
                "image/png",
                "image/webp",
                "text/csv",
                "text/html",
                "text/plain",
            }
        )
    )
    attachment = capture_attachment(
        name,
        bytes(data),
        content_type=content_type or guessed,
        policy=policy,
        include_content=True,
    )
    _isolation_scope_view().add_attachment(attachment)


def last_event_id() -> Optional[str]:
    state = _state
    return state.last_event_id if state is not None else None


def get_current_span(scope: Optional[Any] = None) -> Any:
    from .observability.tracing import current_span

    return current_span()


def get_traceparent() -> Optional[str]:
    from .observability.tracing import current_span, propagation_headers

    span = current_span()
    if span is None:
        return None
    return propagation_headers(span).get("traceparent")


def get_baggage() -> Optional[str]:
    from .observability.tracing import current_span, propagation_headers

    span = current_span()
    if span is None:
        return None
    return propagation_headers(span).get("baggage")


def new_trace() -> None:
    from .observability.tracing import new_trace as _new_trace

    _new_trace()


def set_transaction_name(name: str, source: Optional[str] = None) -> None:
    _current_scope_view().set_transaction_name(name, source)
    from .observability.tracing import current_span

    span = current_span()
    if span is not None and not span.parent_span_id:
        span.name = str(name)[:200]


def start_session(session_mode: str = "application") -> Any:
    from .observability.sessions import start_session as _start

    return _start(session_mode)


def end_session(status: str = "ok") -> None:
    from .observability.sessions import end_session as _end

    _end(status)


async def flush_async(
    timeout: Optional[float] = None,
    callback: Optional[Callable[..., Any]] = None,
) -> bool:
    result = flush(timeout)
    if callback is not None:
        with contextlib.suppress(Exception):
            callback(1 if result else 0, 0.0)
    return result


class _ConfiguredScope:
    def __init__(self, scope: Scope) -> None:
        self.scope = scope

    def __enter__(self) -> Scope:
        return self.scope

    def __exit__(self, *args: Any) -> None:
        return None


def configure_scope(
    callback: Optional[Callable[[Scope], None]] = None,
    **values: Any,
) -> _ConfiguredScope:
    configure_global(values)
    scope = _current_scope_view()
    if callback is not None:
        callback(scope)
    return _ConfiguredScope(scope)


def add_breadcrumb(
    category: Any = "default",
    message: Any = "",
    *,
    level: str = "info",
    data: Optional[dict[str, Any]] = None,
    timestamp: Optional[float] = None,
    crumb: Optional[dict[str, Any]] = None,
    hint: Optional[dict[str, Any]] = None,
    **kwargs: Any,
) -> bool:
    if isinstance(category, dict) and crumb is None:
        crumb = category
        category = "default"
    if isinstance(crumb, dict):
        category = str(crumb.get("category", category))
        message = crumb.get("message", message)
        level = str(crumb.get("level", level))
        data = crumb.get("data", data)
        timestamp = crumb.get("timestamp", timestamp)
        kwargs.setdefault("type", crumb.get("type", "default"))
    category = str(kwargs.pop("category", category))
    message = kwargs.pop("message", message)
    return breadcrumb_add(
        category,
        message,
        level=level,
        data=data,
        timestamp=timestamp,
        crumb_type=str(kwargs.pop("type", "default")),
        hint=hint,
    )


def get_breadcrumbs() -> tuple[dict[str, Any], ...]:
    return breadcrumb_snapshot()


def clear_breadcrumbs() -> None:
    breadcrumb_clear()


def get_dedupe_stats() -> dict[str, dict[str, Any]]:
    state = _state
    if state is None:
        return {}
    return state.deduplicator.stats()


def clear_dedupe() -> None:
    state = _state
    if state is not None:
        state.deduplicator.clear()


def set_consent(categories: Iterable[str]) -> None:
    consent_set(categories)


def get_consent() -> tuple[str, ...]:
    return consent_snapshot()


def withdraw_consent(categories: Optional[Iterable[str]] = None) -> None:
    consent_withdraw(categories)
    clear_identifiers()
    state = _state
    if state is not None:
        purged = state.transport.purge()
        if purged:
            telemetry.TELEMETRY.drop("consent_purge", purged)


def flush(timeout: Optional[float] = None) -> bool:
    state = _state
    if state is None:
        return True
    return state.transport.flush(timeout)


def close(timeout: Optional[float] = None) -> None:
    global _state
    from .observability.tracing import configure_tracing, set_span_sink

    set_span_sink(None)
    configure_tracing(False)
    with _LOCK:
        state = _state
        _state = None
        if state is not None:
            state.hooks.uninstall()
            uninstall_logging(state.breadcrumb_handler)
            state.transport.close(timeout)
            breadcrumb_clear()


def is_initialized() -> bool:
    return _state is not None


def get_remote_config() -> dict[str, Any]:
    state = _state
    if state is None or state.remote is None:
        return {"enabled": False}
    remote = state.remote
    return {
        "enabled": True,
        "version": remote.version,
        "expires_at": remote.expires_at,
        "sampling": dict(remote.sampling),
        "effective": {
            "errors": state.effective_sample_rate,
            "traces": state.effective_traces_sample_rate,
            "breadcrumbs": _effective_breadcrumbs(state.config, remote),
        },
    }


def apply_remote_config(remote: RemoteConfig) -> bool:
    state = _state
    if state is None or remote.expired():
        return False
    from .core.breadcrumbs import configure_breadcrumbs
    from .observability.tracing import configure_tracing

    state.remote = remote
    state.effective_sample_rate, state.effective_traces_sample_rate = _effective_rates(
        state.config, remote
    )
    configure_tracing(state.config.tracing_enabled, state.effective_traces_sample_rate)
    configure_breadcrumbs(
        max_items=_effective_breadcrumbs(state.config, remote),
        redactor=state.redactor,
        logging=state.config.breadcrumbs_logging,
        http=state.config.breadcrumbs_http,
        db=state.config.breadcrumbs_db,
    )
    return True


def get_telemetry() -> dict[str, Any]:
    state = _state
    snapshot = telemetry.snapshot()
    snapshot["sdk"] = {"name": "strelton-python", "version": __version__}
    if state is None:
        return snapshot
    snapshot["transport"] = state.transport.stats()
    identity = process_identity()
    snapshot["process"] = {
        "pid": identity.pid,
        "process_id": identity.process_id,
        "model": identity.model,
    }
    return snapshot


def get_init_diagnostics() -> dict[str, Any]:
    reloader = detect_reloader()
    with _LOCK:
        attempts = _INIT_ATTEMPTS
        duplicates = _DUPLICATE_INITS
        initialized = _state is not None
    return {
        "attempts": attempts,
        "duplicates": duplicates,
        "initialized": initialized,
        "reloader": {
            "kind": reloader.kind,
            "role": reloader.role,
            "should_init": reloader.should_init,
            "reason": reloader.reason,
        },
    }


def _effective_rates(
    config: Config,
    remote: Optional[RemoteConfig],
) -> tuple[float, float]:
    errors = config.sample_rate
    traces = config.traces_sample_rate
    if remote is None:
        return errors, traces
    remote_errors = _remote_rate(remote, "errors")
    remote_traces = _remote_rate(remote, "traces")
    if remote_errors is not None:
        errors = min(errors, remote_errors)
    if remote_traces is not None:
        traces = min(traces, remote_traces)
    return errors, traces


def _remote_rate(remote: RemoteConfig, kind: str) -> Optional[float]:
    if kind in remote.sampling:
        return float(remote.sampling[kind])
    value = remote.get(f"{kind}_sample_rate")
    return float(value) if isinstance(value, (int, float)) else None


def _effective_breadcrumbs(config: Config, remote: Optional[RemoteConfig]) -> int:
    if remote is None:
        return config.max_breadcrumbs
    value = remote.get("max_breadcrumbs")
    if isinstance(value, int):
        return min(config.max_breadcrumbs, max(0, value))
    return config.max_breadcrumbs


def _sampled(identifier: str, rate: float) -> bool:
    if rate >= 1.0:
        return True
    if rate <= 0.0:
        return False
    try:
        bucket = int(identifier[:16], 16) % 10000
    except ValueError:
        bucket = int.from_bytes(identifier.encode("utf-8"), "big") % 10000
    return bucket < int(rate * 10000)


def _record_init_attempt() -> int:
    global _INIT_ATTEMPTS, _DUPLICATE_INITS
    with _LOCK:
        _INIT_ATTEMPTS += 1
        if _state is None:
            return 0
        _DUPLICATE_INITS += 1
        return _DUPLICATE_INITS


def _deliver(
    state: _State,
    event: dict[str, Any],
    priority: Priority,
) -> dict[str, Any]:
    enriched = _enrich(event)
    decision = state.error_filter.classify(enriched)
    if decision.drop:
        telemetry.TELEMETRY.drop("filter")
        return enriched
    pruned = state.error_filter.prune_groups(enriched)
    if pruned is None:
        telemetry.TELEMETRY.drop("filter")
        return enriched
    enriched = pruned
    if enriched.get("event_type") == "exception":
        fingerprint = event_fingerprint(enriched)
        result = state.deduplicator.check(fingerprint)
        if result.suppressed:
            telemetry.TELEMETRY.drop("dedupe")
            return enriched
        if result.suppressed_count:
            enriched["dedupe"] = {
                "fingerprint": fingerprint,
                "suppressed": result.suppressed_count,
            }
    if not allows(_category(enriched)):
        telemetry.TELEMETRY.drop("consent")
        return enriched
    if (
        enriched.get("event_type") in {"exception", "message"}
        and state.effective_sample_rate < 1.0
        and not _sampled(str(enriched.get("event_id", "")), state.effective_sample_rate)
    ):
        telemetry.TELEMETRY.drop("sample")
        return enriched
    attachments = enriched.pop("attachments", None)
    redacted = state.redactor.redact(enriched)
    enriched = redacted if isinstance(redacted, dict) else {"type": "redaction_error"}
    if attachments is not None:
        enriched["attachments"] = attachments
    scrubber = state.event_scrubber
    if scrubber is not None:
        try:
            scrubbed = scrubber(dict(enriched))
        except Exception:
            telemetry.TELEMETRY.drop("event_scrubber")
            return enriched
        if not isinstance(scrubbed, dict):
            telemetry.TELEMETRY.drop("event_scrubber")
            return enriched
        enriched = scrubbed
    hook = (
        state.before_send_transaction
        if enriched.get("event_type") == "span"
        else state.before_send
    )
    if hook is not None:
        try:
            processed = hook(dict(enriched), {"event_id": enriched.get("event_id")})
        except Exception:
            telemetry.TELEMETRY.drop("before_send")
            return enriched
        if processed is None:
            telemetry.TELEMETRY.drop("before_send")
            enriched["_dropped"] = True
            return enriched
        if not isinstance(processed, dict):
            telemetry.TELEMETRY.drop("before_send")
            return enriched
        enriched = processed
    state.last_event_id = str(enriched.get("event_id", "")) or None
    if state.handler is not None:
        try:
            state.handler(enriched)
        except Exception:
            telemetry.TELEMETRY.drop("handler")
    if not state.transport.send(enriched, priority):
        telemetry.TELEMETRY.drop("queue_full")
    telemetry.TELEMETRY.increment("events_enqueued")
    return enriched


def _enrich(event: dict[str, Any]) -> dict[str, Any]:
    enriched = dict(event)
    if "frames" in event and "suppressed_context" in event:
        enriched.setdefault("event_type", "exception")
    elif event.get("type") == "message":
        enriched.setdefault("event_type", "message")
    elif event.get("type") == "span":
        enriched.setdefault("event_type", "span")
    enriched.setdefault("event_id", uuid.uuid4().hex)
    enriched.setdefault("timestamp", time.time())
    enriched.setdefault("platform", "python")
    scope_values = merged()
    scope_event = dict(scope_values)
    for key in (
        "attachments",
        "attributes",
        "contexts",
        "dist",
        "extra",
        "fingerprint",
        "level",
        "server_name",
        "tags",
        "transaction",
        "transaction_source",
        "user",
    ):
        scope_values.pop(key, None)
    enriched["scope"] = sanitize(scope_values)
    Scope(scope_event).apply_to_event(enriched)
    if "level" not in enriched:
        event_type = enriched.get("event_type")
        if event_type == "exception":
            enriched["level"] = "error"
        elif event_type == "message":
            enriched["level"] = str(enriched.get("severity") or "error")
        elif event_type == "log":
            enriched["level"] = str(enriched.get("level") or "info")
        else:
            enriched["level"] = "info"
    if "frames" in enriched and "type" in enriched and "exception" not in enriched:
        enriched["exception"] = {
            "values": [
                {
                    "type": enriched.get("type"),
                    "value": enriched.get("message", ""),
                    "stacktrace": {"frames": enriched.get("frames", [])},
                }
            ]
        }
    enriched["sdk"] = {"name": "strelton-python", "version": __version__}
    enriched.setdefault("breadcrumbs", list(breadcrumb_snapshot()))
    state = _state
    if state is not None:
        enriched["environment"] = state.config.environment
        enriched["release"] = state.config.release
        if state.server_name:
            enriched.setdefault("server_name", state.server_name)
        if state.dist:
            enriched.setdefault("dist", state.dist)
    identity = process_identity()
    enriched["process"] = {
        "pid": identity.pid,
        "process_id": identity.process_id,
        "model": identity.model,
    }
    return enriched


def _category(event: dict[str, Any]) -> str:
    event_type = event.get("event_type")
    if event_type in {"exception", "message", "asyncio"}:
        return "errors"
    if event_type in {"request", "session"}:
        return "sessions"
    if event_type == "span":
        return "tracing"
    if event_type == "log":
        return "logs"
    if event_type == "metric":
        return "metrics"
    if event_type == "job":
        return "jobs"
    if event_type in {"profile", "profiling"}:
        return "profiling"
    if event_type in {"performance", "ai"}:
        return str(event_type)
    return "errors"


def _priority(event: dict[str, Any]) -> Priority:
    if event.get("event_type") == "exception" or (
        "frames" in event and "suppressed_context" in event
    ):
        return Priority.ERROR
    severity = event.get("severity")
    if isinstance(severity, str) and severity in {"error", "fatal", "critical"}:
        return Priority.ERROR
    return Priority.DEFAULT


__all__ = [
    "add_attachment",
    "add_breadcrumb",
    "apply_remote_config",
    "capture_event",
    "capture_exception",
    "capture_message",
    "clear_breadcrumbs",
    "clear_dedupe",
    "close",
    "configure_scope",
    "end_session",
    "flush",
    "flush_async",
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
    "get_telemetry",
    "get_traceparent",
    "init",
    "is_initialized",
    "isolation_scope",
    "last_event_id",
    "new_scope",
    "new_trace",
    "remove_attribute",
    "set_attribute",
    "set_attributes",
    "set_consent",
    "set_context",
    "set_extra",
    "set_level",
    "set_tag",
    "set_tags",
    "set_transaction_name",
    "set_user",
    "start_session",
    "withdraw_consent",
]

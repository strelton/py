from __future__ import annotations

import contextlib
import difflib
import itertools
import logging
import os
import random
import re
import signal
import sys
import threading
import time
import traceback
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
from .runtime.process import install_fork_handler, process_identity
from .runtime.reloader import detect_reloader

_KNOWN_INIT_OPTIONS = frozenset(
    {
        "dsn",
        "environment",
        "release",
        "debug",
        "dry_run",
        "sample_rate",
        "mode",
        "tracing",
        "traces_sample_rate",
        "allowed_hosts",
        "handler",
        "remote_config",
        "profile",
        "safe_mode",
        "sample_preset",
        "strict",
        "attach_stacktrace",
        "before_breadcrumb",
        "before_send",
        "before_send_transaction",
        "default_integrations",
        "disabled_integrations",
        "auto_instrument",
        "dist",
        "enable_tracing",
        "event_scrubber",
        "event_processors",
        "integrations",
        "max_breadcrumbs",
        "profiles_sample_rate",
        "profiling",
        "send_default_pii",
        "server_name",
        "traces_sampler",
        "dedupe_window",
        "dedupe_max_entries",
        "redaction_enabled",
        "queue_dir",
        "base_backoff",
        "adaptive_batching",
        "adaptive_hysteresis",
        "adaptive_immediate_depth",
        "batch_bytes",
        "batch_size",
        "breaker_reset",
        "breaker_threshold",
        "compress",
        "client_reports",
        "collect_queue_wait",
        "enqueue_timeout",
        "headers",
        "max_backoff",
        "max_queue",
        "max_retries",
        "queue_policy",
        "queue_encoding",
        "queue_compact_after",
        "queue_compact_min_bytes",
        "queue_wait_sample_limit",
        "spool_fsync",
        "spool_max_bytes",
        "spool_max_events",
        "spool_on_overflow",
        "timeout",
        "hook_timeout",
        "wire_format",
        "wire_version",
        "envelope_type",
        "workers",
    }
)
_INIT_OPTION_ENV: dict[str, str] = {
    "dsn": "STRELTON_DSN",
    "environment": "STRELTON_ENVIRONMENT",
    "release": "STRELTON_RELEASE",
    "debug": "STRELTON_DEBUG",
    "dry_run": "STRELTON_DRY_RUN",
    "sample_rate": "STRELTON_SAMPLE_RATE",
    "mode": "STRELTON_PROCESS_MODEL",
    "tracing": "STRELTON_TRACING",
    "traces_sample_rate": "STRELTON_TRACES_SAMPLE_RATE",
    "profiling": "STRELTON_PROFILING",
    "max_breadcrumbs": "STRELTON_MAX_BREADCRUMBS",
    "dedupe_window": "STRELTON_DEDUPE_WINDOW",
    "dedupe_max_entries": "STRELTON_DEDUPE_MAX_ENTRIES",
    "redaction_enabled": "STRELTON_REDACTION_ENABLED",
    "queue_dir": "STRELTON_QUEUE_DIR",
    "queue_encoding": "STRELTON_QUEUE_ENCODING",
    "queue_compact_after": "STRELTON_QUEUE_COMPACT_AFTER",
    "queue_compact_min_bytes": "STRELTON_QUEUE_COMPACT_MIN_BYTES",
    "queue_wait_sample_limit": "STRELTON_QUEUE_WAIT_SAMPLE_LIMIT",
    "batch_window": "STRELTON_BATCH_WINDOW",
    "adaptive_batching": "STRELTON_ADAPTIVE_BATCHING",
    "adaptive_immediate_depth": "STRELTON_ADAPTIVE_IMMEDIATE_DEPTH",
    "adaptive_hysteresis": "STRELTON_ADAPTIVE_HYSTERESIS",
    "sample_preset": "STRELTON_SAMPLE_PRESET",
    "profile": "STRELTON_PROFILE",
    "allow_source_context": "STRELTON_ALLOW_SOURCE_CONTEXT",
    "allow_locals": "STRELTON_ALLOW_LOCALS",
}
_NUMERIC_OPTIONS = frozenset(
    {
        "sample_rate",
        "traces_sample_rate",
        "profiles_sample_rate",
        "base_backoff",
        "max_backoff",
        "breaker_reset",
        "timeout",
        "enqueue_timeout",
        "hook_timeout",
    }
)
_INTEGER_OPTIONS = frozenset(
    {
        "max_breadcrumbs",
        "dedupe_max_entries",
        "batch_size",
        "batch_bytes",
        "adaptive_hysteresis",
        "max_queue",
        "max_retries",
        "breaker_threshold",
        "workers",
        "spool_max_bytes",
        "spool_max_events",
        "queue_compact_after",
        "queue_compact_min_bytes",
        "queue_wait_sample_limit",
        "wire_version",
    }
)
_BOOLEAN_OPTIONS = frozenset(
    {
        "debug",
        "dry_run",
        "tracing",
        "enable_tracing",
        "profiling",
        "send_default_pii",
        "compress",
        "client_reports",
        "spool_fsync",
        "spool_on_overflow",
        "default_integrations",
        "auto_instrument",
        "attach_stacktrace",
        "redaction_enabled",
        "adaptive_batching",
    }
)
_UNIT_INTERVAL_OPTIONS = frozenset({"sample_rate", "traces_sample_rate", "profiles_sample_rate"})
_POSITIVE_OPTIONS = frozenset(
    {
        "batch_size",
        "batch_bytes",
        "adaptive_hysteresis",
        "max_queue",
        "breaker_threshold",
        "workers",
        "spool_max_bytes",
        "spool_max_events",
        "timeout",
        "enqueue_timeout",
        "base_backoff",
        "max_backoff",
        "breaker_reset",
    }
)


def _truthy(value: Any) -> bool:
    return str(value or "").strip().lower() in {"1", "true", "yes", "on"}


def _validate_init_options(values: dict[str, Any], *, strict: bool) -> None:
    logger = logging.getLogger("strelton")
    problems: list[tuple[str, str]] = []
    for key, value in values.items():
        if value is None:
            continue
        if key in _BOOLEAN_OPTIONS and not isinstance(value, bool):
            problems.append((key, f"expected bool, got {type(value).__name__}"))
            continue
        if key in _NUMERIC_OPTIONS and (
            isinstance(value, bool) or not isinstance(value, (int, float))
        ):
            problems.append((key, f"expected number, got {type(value).__name__}"))
            continue
        if key == "envelope_type" and not isinstance(value, str):
            problems.append((key, f"expected string, got {type(value).__name__}"))
            continue
        if key == "queue_encoding" and value not in {"auto", "off", "zlib"}:
            problems.append((key, "expected auto, off or zlib"))
            continue
        if key == "event_processors":
            if not isinstance(value, (list, tuple)):
                problems.append((key, f"expected list, got {type(value).__name__}"))
                continue
            if any(not callable(processor) for processor in value):
                problems.append((key, "every event processor must be callable"))
                continue
        if key in _INTEGER_OPTIONS and (isinstance(value, bool) or not isinstance(value, int)):
            problems.append((key, f"expected int, got {type(value).__name__}"))
            continue
        if key in _UNIT_INTERVAL_OPTIONS and not 0.0 <= float(value) <= 1.0:
            problems.append((key, "expected a value between 0.0 and 1.0"))
            continue
        if key in _POSITIVE_OPTIONS and float(value) <= 0:
            problems.append((key, "expected a positive value"))
            continue
        negative_retries = key == "max_retries" and int(value) < 0
        negative_breadcrumbs = key == "max_breadcrumbs" and int(value) < 0
        if negative_retries or negative_breadcrumbs:
            problems.append((key, "expected zero or more"))
    if not problems:
        return
    key, detail = problems[0]
    if strict:
        if "expected a value between" in detail or "positive" in detail or "zero" in detail:
            raise ValueError(f"strelton.init: invalid option {key!r}: {detail}")
        raise TypeError(f"strelton.init: invalid option {key!r}: {detail}")
    for key, detail in problems:
        logger.warning("strelton.init: invalid option %r: %s", key, detail)


def init_option_sources(env: Optional[dict[str, str]] = None) -> dict[str, Any]:
    values = dict(os.environ if env is None else env)
    return {
        option: {
            "env": variable,
            "set": variable in values,
        }
        for option, variable in _INIT_OPTION_ENV.items()
    }


_SAMPLE_PRESETS: dict[str, dict[str, str]] = {
    "errors-only": {
        "STRELTON_SAMPLE_RATE": "1.0",
        "STRELTON_TRACES_SAMPLE_RATE": "0.0",
        "STRELTON_MAX_BREADCRUMBS": "0",
    },
    "balanced": {
        "STRELTON_SAMPLE_RATE": "1.0",
        "STRELTON_TRACES_SAMPLE_RATE": "0.1",
        "STRELTON_MAX_BREADCRUMBS": "50",
    },
    "debug": {
        "STRELTON_SAMPLE_RATE": "1.0",
        "STRELTON_TRACES_SAMPLE_RATE": "1.0",
        "STRELTON_MAX_BREADCRUMBS": "100",
        "STRELTON_DEBUG": "1",
    },
}
_LAST_PROFILE = "strict"
_WARNED_OPTIONS: set[str] = set()
_OPTION_LOCK = threading.Lock()


def _warn_unknown_options(options: dict[str, Any], *, strict: bool = False) -> None:
    logger = logging.getLogger("strelton")
    with _OPTION_LOCK:
        unknown = [key for key in options if key not in _KNOWN_INIT_OPTIONS]
        fresh = [key for key in unknown if key not in _WARNED_OPTIONS]
        _WARNED_OPTIONS.update(fresh)
    if strict and unknown:
        key = unknown[0]
        close = difflib.get_close_matches(key, _KNOWN_INIT_OPTIONS, n=1)
        hint = f"; did you mean {close[0]!r}?" if close else ""
        raise TypeError(f"strelton.init: unknown option {key!r}{hint}")
    for key in fresh:
        close = difflib.get_close_matches(key, _KNOWN_INIT_OPTIONS, n=1)
        hint = f"; did you mean {close[0]!r}?" if close else ""
        logger.warning("strelton.init: unknown option %r%s", key, hint)


_LOCK = threading.Lock()
_EVENT_ID_RNG = threading.local()
_YIELD_COUNTER = itertools.count()
_YIELD_EVERY = 256
_state: Optional[_State] = None
_INIT_ATTEMPTS = 0
_DUPLICATE_INITS = 0
_SIGNAL_HANDLERS: dict[int, Any] = {}
_SIGNALS_INSTALLED = False
_FORK_HANDLER_INSTALLED = False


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
        event_processors: tuple[Callable[..., Any], ...] = (),
        hook_timeout: float = 0.0,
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
        self.event_processors = event_processors
        self.hook_timeout = max(0.0, float(hook_timeout))
        self.attach_stacktrace = attach_stacktrace
        self.server_name = server_name
        self.dist = dist
        self.options = options or {}
        self.last_event_id: Optional[str] = None


def _install_lifecycle_handlers() -> None:
    global _FORK_HANDLER_INSTALLED, _SIGNALS_INSTALLED
    if not _FORK_HANDLER_INSTALLED:
        install_fork_handler(_after_fork)
        _FORK_HANDLER_INSTALLED = True
    if _SIGNALS_INSTALLED or threading.current_thread() is not threading.main_thread():
        return
    for name in ("SIGTERM", "SIGINT"):
        signum = getattr(signal, name, None)
        if signum is None:
            continue
        try:
            previous = signal.getsignal(signum)
            if previous is signal.SIG_IGN:
                continue
            _SIGNAL_HANDLERS[signum] = previous
            signal.signal(signum, _signal_handler)
        except ValueError:
            for installed, prior in list(_SIGNAL_HANDLERS.items()):
                with contextlib.suppress(Exception):
                    signal.signal(installed, prior)
            _SIGNAL_HANDLERS.clear()
            return
    _SIGNALS_INSTALLED = True


def _restore_lifecycle_handlers() -> None:
    global _SIGNALS_INSTALLED
    if not _SIGNALS_INSTALLED:
        return
    for signum, previous in list(_SIGNAL_HANDLERS.items()):
        with contextlib.suppress(Exception):
            signal.signal(signum, previous)
    _SIGNAL_HANDLERS.clear()
    _SIGNALS_INSTALLED = False


def _signal_handler(signum: int, frame: Any) -> None:
    state = _state
    if state is not None:
        with contextlib.suppress(Exception):
            state.transport.close(timeout=5.0)
    previous = _SIGNAL_HANDLERS.get(signum, signal.SIG_DFL)
    if callable(previous):
        previous(signum, frame)
    elif previous == signal.SIG_DFL:
        signal.signal(signum, signal.SIG_DFL)
        os.kill(os.getpid(), signum)


def _after_fork(identity: Any) -> None:
    state = _state
    if state is None:
        return
    state.transport.after_fork()
    state.deduplicator.after_fork()


def _init_impl(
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
    profile: Optional[str] = None,
    strict: bool = False,
    **options: Any,
) -> bool:
    duplicate = _record_init_attempt()
    if profile is not None and profile not in {"strict", "recommended", "minimal"}:
        raise ValueError("strelton.init: profile must be 'strict', 'recommended' or 'minimal'")
    _warn_unknown_options(options, strict=strict)
    _validate_init_options(
        {
            "dsn": dsn,
            "environment": environment,
            "release": release,
            "debug": debug,
            "dry_run": dry_run,
            "sample_rate": sample_rate,
            "mode": mode,
            "tracing": tracing,
            "traces_sample_rate": traces_sample_rate,
            "profile": profile,
            **options,
        },
        strict=strict,
    )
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
    from .ops.config_file import load_config

    for key, value in load_config().items():
        variable = _INIT_OPTION_ENV.get(key)
        if variable and variable not in os.environ:
            env[variable] = str(value)
    preset = options.get("sample_preset") or env.get("STRELTON_SAMPLE_PRESET")
    if preset is not None:
        if preset not in _SAMPLE_PRESETS:
            raise ValueError("sample_preset must be 'errors-only', 'balanced' or 'debug'")
        for key, value in _SAMPLE_PRESETS[preset].items():
            env.setdefault(key, value)
        env["STRELTON_SAMPLE_PRESET"] = str(preset)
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
    if options.get("batch_window") is not None:
        env["STRELTON_BATCH_WINDOW"] = str(options["batch_window"])
    if options.get("adaptive_batching") is not None:
        env["STRELTON_ADAPTIVE_BATCHING"] = "1" if options["adaptive_batching"] else "0"
    if options.get("adaptive_immediate_depth") is not None:
        env["STRELTON_ADAPTIVE_IMMEDIATE_DEPTH"] = str(options["adaptive_immediate_depth"])
    if options.get("adaptive_hysteresis") is not None:
        env["STRELTON_ADAPTIVE_HYSTERESIS"] = str(options["adaptive_hysteresis"])
    if options.get("max_breadcrumbs") is not None:
        env["STRELTON_MAX_BREADCRUMBS"] = str(options["max_breadcrumbs"])
    if profile is not None:
        env["STRELTON_PROFILE"] = profile
        if profile == "recommended":
            env.setdefault("STRELTON_ALLOW_SOURCE_CONTEXT", "1")
            env.setdefault("STRELTON_ALLOW_LOCALS", "1")
            env.setdefault("STRELTON_MAX_BREADCRUMBS", "100")
        elif profile in {"strict", "minimal"}:
            env["STRELTON_ALLOW_SOURCE_CONTEXT"] = "0"
            env["STRELTON_ALLOW_LOCALS"] = "0"
            if profile == "minimal":
                env.setdefault("STRELTON_MAX_BREADCRUMBS", "0")
        options["profile"] = profile
        globals()["_LAST_PROFILE"] = profile
    for option, variable in (
        ("dedupe_window", "STRELTON_DEDUPE_WINDOW"),
        ("dedupe_max_entries", "STRELTON_DEDUPE_MAX_ENTRIES"),
        ("queue_dir", "STRELTON_QUEUE_DIR"),
        ("queue_encoding", "STRELTON_QUEUE_ENCODING"),
        ("queue_compact_after", "STRELTON_QUEUE_COMPACT_AFTER"),
        ("queue_compact_min_bytes", "STRELTON_QUEUE_COMPACT_MIN_BYTES"),
        ("queue_wait_sample_limit", "STRELTON_QUEUE_WAIT_SAMPLE_LIMIT"),
    ):
        if options.get(option) is not None:
            env[variable] = str(options[option])
    if options.get("send_default_pii"):
        env["STRELTON_REDACTION_IP"] = "keep"
    for option, variable in _INIT_OPTION_ENV.items():
        value = options.get(option)
        if value is None:
            continue
        env[variable] = "1" if value is True else "0" if value is False else str(value)
    from .core.stack import configure_capture

    configure_capture(
        source_context=_truthy(env.get("STRELTON_ALLOW_SOURCE_CONTEXT")),
        capture_locals=_truthy(env.get("STRELTON_ALLOW_LOCALS")),
        allowlist=tuple(
            name.strip()
            for name in env.get("STRELTON_LOCALS_ALLOWLIST", "").split(",")
            if name.strip()
        ),
    )
    config = Config.from_environment(env, allowed_hosts=allowed_hosts)
    if not config.enabled or config.connection is None:
        return False
    set_default_consent(config.consent_default or default_for_region(config.region))
    connection = config.connection
    selected = mode or config.process_model
    if config.dry_run:
        selected = "dry_run"
    elif selected not in {"inline", "thread", "at_exit", "dry_run"}:
        selected = "thread"
    transport_options = {
        key: options[key]
        for key in (
            "adaptive_batching",
            "adaptive_hysteresis",
            "adaptive_immediate_depth",
            "base_backoff",
            "batch_bytes",
            "batch_size",
            "batch_window",
            "breaker_reset",
            "breaker_threshold",
            "compress",
            "client_reports",
            "collect_queue_wait",
            "enqueue_timeout",
            "headers",
            "max_backoff",
            "max_queue",
            "max_retries",
            "queue_policy",
            "queue_encoding",
            "queue_compact_after",
            "queue_compact_min_bytes",
            "queue_wait_sample_limit",
            "spool_fsync",
            "spool_max_bytes",
            "spool_max_events",
            "spool_on_overflow",
            "timeout",
            "wire_format",
            "wire_version",
            "envelope_type",
            "workers",
        )
        if key in options
    }
    if "batch_window" not in transport_options and env.get("STRELTON_BATCH_WINDOW"):
        transport_options["batch_window"] = float(env["STRELTON_BATCH_WINDOW"])
    if "adaptive_batching" not in transport_options and env.get("STRELTON_ADAPTIVE_BATCHING"):
        transport_options["adaptive_batching"] = _truthy(env["STRELTON_ADAPTIVE_BATCHING"])
    if "adaptive_immediate_depth" not in transport_options and env.get(
        "STRELTON_ADAPTIVE_IMMEDIATE_DEPTH"
    ):
        transport_options["adaptive_immediate_depth"] = int(
            env["STRELTON_ADAPTIVE_IMMEDIATE_DEPTH"]
        )
    if "adaptive_hysteresis" not in transport_options and env.get(
        "STRELTON_ADAPTIVE_HYSTERESIS"
    ):
        transport_options["adaptive_hysteresis"] = int(env["STRELTON_ADAPTIVE_HYSTERESIS"])
    if "queue_encoding" not in transport_options and env.get("STRELTON_QUEUE_ENCODING"):
        transport_options["queue_encoding"] = str(env["STRELTON_QUEUE_ENCODING"])
    if "queue_compact_after" not in transport_options and env.get("STRELTON_QUEUE_COMPACT_AFTER"):
        transport_options["queue_compact_after"] = int(env["STRELTON_QUEUE_COMPACT_AFTER"])
    if "queue_compact_min_bytes" not in transport_options and env.get(
        "STRELTON_QUEUE_COMPACT_MIN_BYTES"
    ):
        transport_options["queue_compact_min_bytes"] = int(env["STRELTON_QUEUE_COMPACT_MIN_BYTES"])
    if "queue_wait_sample_limit" not in transport_options and env.get(
        "STRELTON_QUEUE_WAIT_SAMPLE_LIMIT"
    ):
        transport_options["queue_wait_sample_limit"] = int(env["STRELTON_QUEUE_WAIT_SAMPLE_LIMIT"])
    transport = Transport(
        TransportConfig(
            endpoint=connection.envelope_url,
            key=connection.key,
            mode=selected,
            spool_dir=config.queue_dir,
            **transport_options,
        )
    )
    logger = debug_logger(config)
    effective_sample_rate, effective_traces = _effective_rates(config, remote_config)
    breadcrumb_limit = _effective_breadcrumbs(config, remote_config)
    import_snapshot = install_exit_hook(config.importtime_path) if config.importtime_path else None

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
    set_before_breadcrumb(
        options.get("before_breadcrumb"),
        timeout=float(options.get("hook_timeout", 0.0)),
    )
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
        event_processors=tuple(options.get("event_processors") or ()),
        hook_timeout=float(options.get("hook_timeout", 0.0)),
        attach_stacktrace=bool(options.get("attach_stacktrace", False)),
        server_name=str(options.get("server_name") or ""),
        dist=str(options.get("dist") or ""),
        options=dict(options),
    )
    transport.set_finalizer(lambda event: _finalize_event(state, event))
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
        setup = getattr(integration, "setup", None) or getattr(integration, "setup_once", None)
        if callable(setup):
            try:
                setup()
            except Exception:
                logging.getLogger("strelton").warning(
                    "integration setup failed: %s", type(integration).__name__
                )
    logger.debug("strelton initialised")
    from .observability.tracing import (
        configure_tracing,
        instrument_http,
        set_http_sink,
        set_span_sink,
    )

    configure_tracing(
        config.tracing_enabled,
        effective_traces,
        options.get("traces_sampler"),
    )
    set_span_sink(lambda event: _deliver(state, event, Priority.DEFAULT))
    set_http_sink(lambda event: _deliver(state, event, Priority.DEFAULT))
    with contextlib.suppress(Exception):
        from .integrations.db import instrument_sqlite3_module

        instrument_sqlite3_module()
    with contextlib.suppress(Exception):
        from .ai.ai import PriceTable, instrument_ai_modules

        instrument_ai_modules(price_table=PriceTable.with_defaults(), handler=sink)
    with contextlib.suppress(Exception):
        from .ai.langchain import instrument_langchain

        instrument_langchain()
    with contextlib.suppress(Exception):
        from .ai.agent_frameworks import instrument_agent_frameworks

        instrument_agent_frameworks(handler=sink)
    with contextlib.suppress(Exception):
        from .ai.llamaindex import instrument_llamaindex

        instrument_llamaindex()
    with contextlib.suppress(Exception):
        from .ai.vector_stores import install_vector_store_instrumentation

        install_vector_store_instrumentation(handler=sink)
    with contextlib.suppress(Exception):
        from .integrations.messaging_auto import install_messaging_instrumentation

        install_messaging_instrumentation(handler=sink)
    with contextlib.suppress(Exception):
        from .integrations.orchestration_auto import (
            install_orchestration_instrumentation,
        )

        install_orchestration_instrumentation(handler=sink)
    with contextlib.suppress(Exception):
        from .ops.kube_health import install_kubernetes_instrumentation

        install_kubernetes_instrumentation(handler=sink)
    with contextlib.suppress(Exception):
        from .integrations.frameworks_auto import install_framework_auto

        install_framework_auto(
            handler=sink,
            tracing=config.tracing_enabled,
            disabled=options.get("disabled_integrations") or (),
            enabled=bool(options.get("default_integrations", True))
            and bool(options.get("auto_instrument", True)),
        )
    instrument_http(disabled=options.get("disabled_integrations") or ())
    if config.profiling:
        from .profiler import start_profiler

        start_profiler()
    with contextlib.suppress(Exception):
        from .runtime.crashfiles import deliver_crash_files

        deliver_crash_files()
    _install_lifecycle_handlers()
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
    if isinstance(exc, tuple):
        if len(exc) == 3 and isinstance(exc[1], BaseException):
            exc = exc[1]
        else:
            candidate = next((item for item in exc if isinstance(item, BaseException)), None)
            if candidate is None:
                cls = next(
                    (
                        item
                        for item in exc
                        if isinstance(item, type) and issubclass(item, BaseException)
                    ),
                    None,
                )
                candidate = cls() if cls is not None else None
            if candidate is None:
                raise TypeError("capture_exception requires an exception")
            exc = candidate
    if not isinstance(exc, BaseException):
        raise TypeError("capture_exception requires an exception")
    event = exception_snapshot(exc)
    event["event_type"] = "exception"
    event.setdefault("level", "error")
    event.update(extra)
    _apply_scope(event, scope)
    enriched = _deliver(state, event, Priority.ERROR)
    with contextlib.suppress(Exception):
        exc.__dict__["__strelton_captured__"] = True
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


def set_tenant(tenant_id: Any, *, name: Optional[str] = None) -> None:
    data: dict[str, Any] = {"id": tenant_id}
    if name:
        data["name"] = name
    set_tag("tenant_id", tenant_id)
    set_context("tenant", data)


def set_organization(organization_id: Any, *, name: Optional[str] = None) -> None:
    data: dict[str, Any] = {"id": organization_id}
    if name:
        data["name"] = name
    set_tag("organization_id", organization_id)
    set_context("organization", data)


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


def _wait_for_spans(timeout: Optional[float]) -> Optional[float]:
    from .observability.tracing import active_span_count

    deadline = None if timeout is None else time.monotonic() + max(0.0, timeout)
    while active_span_count():
        if deadline is not None and time.monotonic() >= deadline:
            break
        time.sleep(0.001)
    if deadline is None:
        return None
    return max(0.0, deadline - time.monotonic())


def flush(timeout: Optional[float] = None) -> bool:
    return bool(flush_report(timeout)["flushed"])


def stats() -> dict[str, Any]:
    state = _state
    if state is None:
        return {
            "generated": 0,
            "delivered": 0,
            "sent": 0,
            "dropped": 0,
            "rejected": 0,
            "queued": 0,
            "in_flight": 0,
            "accounted": 0,
            "balanced": True,
        }
    return state.transport.stats()


def flush_report(timeout: Optional[float] = None) -> dict[str, Any]:
    from .observability.tracing import active_span_count

    state = _state
    if state is None:
        return {
            "ok": True,
            "flushed": True,
            "remaining": 0,
            "queued": 0,
            "timed_out": False,
            "dropped": 0,
            "drop_reasons": {},
            "elapsed": 0.0,
            "spans_pending": 0,
        }
    result = state.transport.flush_report(_wait_for_spans(timeout))
    pending_spans = active_span_count()
    result["spans_pending"] = pending_spans
    if pending_spans:
        result["flushed"] = False
        result["ok"] = False
        result["timed_out"] = True
    return result


def close(timeout: Optional[float] = 5.0) -> dict[str, Any]:
    global _state
    from .observability.tracing import (
        active_span_count,
        configure_tracing,
        set_span_sink,
    )

    deadline = None if timeout is None else time.monotonic() + max(0.0, timeout)
    while active_span_count():
        if deadline is not None and time.monotonic() >= deadline:
            break
        time.sleep(0.001)
    pending_spans = active_span_count()
    set_span_sink(None)
    configure_tracing(False)
    remaining_timeout = None if deadline is None else max(0.0, deadline - time.monotonic())
    result: Optional[dict[str, Any]] = None
    with _LOCK:
        state = _state
        _state = None
        if state is not None:
            state.hooks.uninstall()
            uninstall_logging(state.breadcrumb_handler)
            result = state.transport.close(remaining_timeout)
    breadcrumb_clear()
    _isolation_scope_view().clear()
    _restore_lifecycle_handlers()
    if result is not None:
        result["spans_pending"] = pending_spans
        return result
    return {
        "flushed": True,
        "remaining": 0,
        "queued": 0,
        "timed_out": False,
        "dropped": 0,
        "drop_reasons": {},
        "elapsed": 0.0,
        "stopped": True,
    }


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
    counters = snapshot.setdefault("counters", {})
    admitted = int(counters.get("capture_admitted", 0))
    rejected = int(counters.get("capture_rejected", 0))
    attempted = admitted + rejected
    counters["capture_attempted"] = attempted
    transport = snapshot["transport"]
    snapshot["accounting"] = {
        "attempted": attempted,
        "admitted": admitted,
        "rejected": rejected,
        "transport_generated": transport["generated"],
        "transport_accounted": transport["accounted"],
        "queued": transport["queued"],
        "in_flight": transport["in_flight"],
        "pending": transport["pending"],
        "unaccounted": transport["unaccounted"],
        "balanced": transport["balanced"],
    }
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
        "option_sources": init_option_sources(),
        "profile": (
            (_state.options.get("profile") if _state is not None else None)
            or _LAST_PROFILE
            or os.environ.get("STRELTON_PROFILE")
            or "strict"
        ),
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


def _yield_gil(state: _State) -> None:
    if next(_YIELD_COUNTER) % _YIELD_EVERY:
        return
    if threading.active_count() <= 2:
        return
    transport = getattr(state, "transport", None)
    if transport is None or getattr(transport, "mode", "") != "thread":
        return
    pressure = getattr(transport, "under_pressure", None)
    if callable(pressure) and pressure():
        return
    time.sleep(0)


def _redact_attachment_metadata(
    redactor: Any,
    attachments: Any,
) -> Any:
    if not isinstance(attachments, list):
        return redactor.redact(attachments)
    result: list[Any] = []
    for item in attachments:
        if not isinstance(item, dict):
            result.append(redactor.redact(item))
            continue
        copy = dict(item)
        for key in ("name", "content_type"):
            if key in copy:
                copy[key] = redactor.redact(copy[key])
        result.append(copy)
    return result


def _reject(reason: str) -> None:
    telemetry.TELEMETRY.increment("capture_rejected")
    telemetry.TELEMETRY.drop(reason)


def _deliver(
    state: _State,
    event: dict[str, Any],
    priority: Priority,
) -> dict[str, Any]:
    enriched = _enrich(event, metadata=False)
    decision = state.error_filter.classify(enriched)
    if decision.drop:
        _reject("filter")
        return enriched
    pruned = state.error_filter.prune_groups(enriched)
    if pruned is None:
        _reject("filter")
        return enriched
    enriched = pruned
    if enriched.get("event_type") == "exception" and state.deduplicator.window_seconds > 0:
        fingerprint = event_fingerprint(enriched)
        result = state.deduplicator.check(fingerprint)
        if result.suppressed:
            _reject("dedupe")
            return enriched
        if result.suppressed_count:
            enriched["dedupe"] = {
                "fingerprint": fingerprint,
                "suppressed": result.suppressed_count,
            }
    if not allows(_category(enriched)):
        _reject("consent")
        return enriched
    if (
        enriched.get("event_type") in {"exception", "message"}
        and state.effective_sample_rate < 1.0
        and not _sampled(str(enriched.get("event_id", "")), state.effective_sample_rate)
    ):
        _reject("sample")
        return enriched
    if not state.transport.can_accept():
        reason = state.transport.rejection_reason()
        state.transport.reject(reason)
        _reject(reason)
        return enriched
    _yield_gil(state)
    state.last_event_id = str(enriched.get("event_id", "")) or None
    if state.transport.send(enriched, priority):
        telemetry.TELEMETRY.increment("capture_admitted")
    elif not enriched.get("_dropped"):
        _reject("queue_full")
    telemetry.TELEMETRY.increment("events_enqueued")
    return enriched


def _finalize_event(state: _State, event: dict[str, Any]) -> dict[str, Any]:
    enriched = event
    try:
        attachments = enriched.pop("attachments", None)
        redacted = state.redactor.redact(enriched)
        if not isinstance(redacted, dict):
            _reject("redaction")
            enriched["_dropped"] = True
            return enriched
        enriched = redacted
        if attachments is not None:
            enriched["attachments"] = _redact_attachment_metadata(state.redactor, attachments)
        _apply_runtime_metadata(enriched)
        scrubber = state.event_scrubber
        if scrubber is not None:
            try:
                scrubbed = scrubber(dict(enriched))
            except Exception:
                _reject("event_scrubber")
                enriched["_dropped"] = True
                return enriched
            if not isinstance(scrubbed, dict):
                _reject("event_scrubber")
                enriched["_dropped"] = True
                return enriched
            enriched = scrubbed
        for processor in state.event_processors:
            try:
                processed = _run_hook(
                    processor,
                    dict(enriched),
                    {"event_id": enriched.get("event_id")},
                    state.hook_timeout,
                )
            except Exception:
                telemetry.TELEMETRY.drop("event_processor")
                continue
            if processed is None:
                _reject("event_processor")
                enriched["_dropped"] = True
                return enriched
            if isinstance(processed, dict):
                enriched = processed
        hook = (
            state.before_send_transaction
            if enriched.get("event_type") == "span"
            else state.before_send
        )
        if hook is not None:
            try:
                processed = _run_hook(
                    hook,
                    dict(enriched),
                    {"event_id": enriched.get("event_id")},
                    state.hook_timeout,
                )
            except Exception:
                _reject("before_send")
                enriched["_dropped"] = True
                return enriched
            if processed is None:
                _reject("before_send")
                enriched["_dropped"] = True
                return enriched
            if not isinstance(processed, dict):
                _reject("before_send")
                enriched["_dropped"] = True
                return enriched
            enriched = processed
        state.last_event_id = str(enriched.get("event_id", "")) or None
        if state.handler is not None:
            try:
                state.handler(enriched)
            except Exception:
                _reject("handler")
        return enriched
    except Exception:
        _reject("finalize")
        event["_dropped"] = True
        return event


def _default_transaction(event: dict[str, Any]) -> str:
    event_type = str(event.get("event_type") or "")
    raw_mechanism = event.get("mechanism")
    if isinstance(raw_mechanism, dict):
        mechanism = str(raw_mechanism.get("type") or "")
    else:
        mechanism = str(raw_mechanism or "")
    if mechanism and mechanism not in {"framework", "logging"}:
        return mechanism
    if event_type == "log":
        return str(event.get("logger") or "log")
    if event_type == "message":
        return "message"
    if event_type == "span":
        return str(event.get("name") or event.get("op") or "span")
    if event_type in {"job", "task"}:
        return str(event.get("job") or event.get("task") or event_type)
    if event_type == "asyncio":
        return "asyncio"
    main = sys.modules.get("__main__")
    command = getattr(main, "__file__", None)
    if command:
        return os.path.basename(str(command))
    return "background"


def _normalize_mechanism(enriched: dict[str, Any]) -> None:
    value = enriched.get("mechanism")
    if "mechanism_handled" in enriched:
        handled = enriched.pop("mechanism_handled")
    else:
        handled = enriched.pop("handled", True)
    if isinstance(value, dict):
        mechanism = dict(value)
        mechanism.setdefault("type", "manual")
        mechanism.setdefault("handled", bool(handled))
    else:
        mechanism = {
            "type": str(value or "manual"),
            "handled": bool(handled),
        }
    enriched["mechanism"] = mechanism


def _enrich(event: dict[str, Any], *, metadata: bool = True) -> dict[str, Any]:
    enriched = dict(event)
    _normalize_mechanism(enriched)
    if "frames" in event and "suppressed_context" in event:
        enriched.setdefault("event_type", "exception")
    elif event.get("type") == "message":
        enriched.setdefault("event_type", "message")
    elif event.get("type") == "span":
        enriched.setdefault("event_type", "span")
    if "event_id" not in enriched:
        rng = getattr(_EVENT_ID_RNG, "rng", None)
        if rng is None:
            rng = random.Random(time.time_ns() ^ threading.get_ident())
            _EVENT_ID_RNG.rng = rng
        enriched["event_id"] = f"{rng.getrandbits(128) ^ (os.getpid() << 64):032x}"
    enriched.setdefault("timestamp", time.time())
    enriched.setdefault("platform", "python")
    scope_values = merged()
    if scope_values:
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
    else:
        enriched["scope"] = {}
    if not enriched.get("transaction"):
        enriched["transaction"] = _default_transaction(enriched)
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
    if "frames" in enriched and "type" in enriched:
        values = _exception_values(enriched)
        if "exception" not in enriched:
            enriched["exception"] = {"values": values}
        enriched.setdefault("root_cause", _root_cause(values))
        for key in (
            "chained",
            "frames_truncated",
            "relation",
            "suppressed_context",
        ):
            enriched.pop(key, None)
    elif isinstance(enriched.get("exception"), dict):
        values = enriched["exception"].get("values")
        if isinstance(values, list) and values:
            enriched.setdefault("root_cause", _root_cause(values))
    if "frames" in enriched:
        state = _state
        if state is None or not state.config.dry_run:
            enriched.pop("frames", None)
    enriched.setdefault("breadcrumbs", list(breadcrumb_snapshot()))
    if metadata:
        _apply_runtime_metadata(enriched)
    return enriched


def _exception_values(node: dict[str, Any]) -> list[dict[str, Any]]:
    values: list[dict[str, Any]] = []
    current: Any = node
    while isinstance(current, dict):
        value: dict[str, Any] = {
            "type": current.get("type", ""),
            "value": current.get("message", ""),
        }
        frames = current.get("frames")
        if isinstance(frames, list):
            value["stacktrace"] = {"frames": frames}
        relation = current.get("relation")
        if relation:
            value["relation"] = relation
        notes = current.get("notes")
        if isinstance(notes, list) and notes:
            value["notes"] = notes
        children = current.get("exceptions")
        if isinstance(children, list) and children:
            value["exceptions"] = [
                child_value
                for child in children
                if isinstance(child, dict)
                for child_value in _exception_values(child)
            ]
        values.append(value)
        current = current.get("chained")
    return values


def _root_cause(values: list[Any]) -> dict[str, Any]:
    node = next(
        (value for value in reversed(values) if isinstance(value, dict)),
        {},
    )
    frames = node.get("stacktrace", {}).get("frames")
    frame = {}
    if isinstance(frames, list):
        frame = next(
            (item for item in frames if isinstance(item, dict) and item.get("in_app")),
            next((item for item in frames if isinstance(item, dict)), {}),
        )
    result: dict[str, Any] = {
        "type": node.get("type", ""),
        "value": node.get("value", ""),
    }
    for key in ("module", "function", "filename", "lineno"):
        if key in frame:
            result[key] = frame[key]
    return result


def _apply_runtime_metadata(enriched: dict[str, Any]) -> None:
    enriched["sdk"] = {"name": "strelton-python", "version": __version__}
    state = _state
    if state is not None:
        enriched["environment"] = state.config.environment
        enriched["release"] = state.config.release
        commit = _commit_metadata(state.config.release)
        if commit:
            enriched["commit"] = {"id": commit}
        if state.server_name:
            enriched.setdefault("server_name", state.server_name)
        if state.dist:
            enriched.setdefault("dist", state.dist)
    from .core.contexts import default_contexts

    contexts = enriched.get("contexts")
    if not isinstance(contexts, dict):
        contexts = {}
    for key, value in default_contexts().items():
        contexts.setdefault(key, value)
    enriched["contexts"] = contexts
    identity = process_identity()
    enriched["process"] = {
        "pid": identity.pid,
        "process_id": identity.process_id,
        "model": identity.model,
    }


def _run_hook(
    hook: Callable[..., Any],
    event: dict[str, Any],
    hint: dict[str, Any],
    timeout: float,
) -> Any:
    if timeout <= 0:
        return hook(event, hint)
    outcome: dict[str, Any] = {}

    def run() -> None:
        try:
            outcome["value"] = hook(event, hint)
        except Exception as exc:
            outcome["error"] = exc

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    thread.join(timeout)
    if thread.is_alive():
        telemetry.TELEMETRY.drop("before_send_timeout")
        return event
    if "error" in outcome:
        raise outcome["error"]
    return outcome.get("value")


def _commit_metadata(release: str) -> str:
    value = str(release or "").strip()
    if len(value) not in {40, 64}:
        return ""
    if not all(character in "0123456789abcdefABCDEF" for character in value):
        return ""
    return value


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
    profile: Optional[str] = None,
    strict: bool = False,
    **options: Any,
) -> bool:
    preset = options.get("sample_preset")
    if preset is not None and preset not in _SAMPLE_PRESETS:
        raise ValueError("sample_preset must be 'errors-only', 'balanced' or 'debug'")
    if profile is not None and profile not in {"strict", "recommended", "minimal"}:
        raise ValueError("strelton.init: profile must be 'strict', 'recommended' or 'minimal'")
    validation = {
        "dsn": dsn,
        "environment": environment,
        "release": release,
        "debug": debug,
        "dry_run": dry_run,
        "sample_rate": sample_rate,
        "mode": mode,
        "tracing": tracing,
        "traces_sample_rate": traces_sample_rate,
        "profile": profile,
        **options,
    }
    _validate_init_options(validation, strict=False)
    _validate_init_options(validation, strict=True)
    try:
        initialized = _init_impl(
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
            profile=profile,
            strict=strict,
            **options,
        )
        if not initialized and strict:
            raise ValueError(
                "strelton.init: initialisation failed; check the DSN and STRELTON_ENABLED"
            )
        return initialized
    except Exception as exc:
        if strict or options.get("safe_mode") is False:
            raise
        with contextlib.suppress(Exception):
            close(0.1)
        logging.getLogger("strelton").warning(
            "strelton disabled after init failure: %s (run 'strelton doctor' for details)",
            _safe_init_error(exc, dsn),
        )
        return False


def _safe_init_error(exc: BaseException, dsn: Optional[str]) -> str:
    text = str(exc)
    if dsn:
        text = text.replace(dsn, "<dsn>")
    return re.sub(r"(https?://)[^@\s]+@", r"\1<redacted>@", text)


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
    "get_telemetry",
    "get_traceparent",
    "init",
    "init_option_sources",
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
    "set_organization",
    "set_tag",
    "set_tags",
    "set_tenant",
    "set_transaction_name",
    "set_user",
    "start_session",
    "stats",
    "withdraw_consent",
]

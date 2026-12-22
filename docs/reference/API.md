# Public API reference

Generated from `strelton.__all__` and live signatures by `tools/gen_reference.py`.

| Symbol | Kind | Signature | Module |
|---|---|---|---|
| `Config` | class | `(enabled: bool = True, debug: bool = False, dry_run: bool = False, sample_rate: float = 1.0, environment: str = 'production', release: str = '', environment_source: str = '', release_source: str = '', region: str = '', service: str = '', log_level: str = 'INFO', process_model: str = 'auto', queue_dir: str = '', spool_per_pid: bool = False, importtime_path: str = '', host_agent_socket: str = '', tunnel: str = '', profiling: bool = False, perf: str = 'off', init: str = 'manual', tracing_enabled: bool = False, traces_sample_rate: float = 0.1, redaction_enabled: bool = True, redaction_keys_add: tuple[str, ...] = (), redaction_patterns_add: tuple[str, ...] = (), redaction_entropy: bool = True, redaction_ip: str = 'truncate', consent_default: tuple[str, ...] = (), ignore_errors: tuple[str, ...] = (), control_flow: str = 'drop', dedupe_window: float = 0.0, dedupe_max_entries: int = 1000, breadcrumbs_logging: bool = True, breadcrumbs_http: bool = True, breadcrumbs_db: bool = True, max_breadcrumbs: int = 100, connection: Optional[Connection] = None) -> None` | `strelton.core.config` |
| `Connection` | class | `(key: str, kind: KeyKind, origin: str, project: str, environment: str = 'production', region: str = '', release: str = '', endpoint: str = '', warnings: tuple[str, ...] = ()) -> None` | `strelton.core.connection` |
| `RedactionPolicy` | class | `(deny_keys: 'frozenset[str]' = <factory>, allow_keys: 'frozenset[str]' = <factory>, patterns_add: 'tuple[str, ...]' = (), entropy: 'bool' = True, ip: 'str' = 'truncate', max_string: 'int' = 4096, max_scan: 'int' = 32768, max_depth: 'int' = 8, max_items: 'int' = 200, budget_seconds: 'float' = 0.05, enabled: 'bool' = True) -> None` | `strelton.core.redaction` |
| `Redactor` | class | `(policy: 'Optional[RedactionPolicy]' = None) -> 'None'` | `strelton.core.redaction` |
| `Scope` | class | `(frame: dict[str, Any]) -> None` | `strelton.core.scopes` |
| `Span` | class | `(trace_id: 'str', span_id: 'str', parent_span_id: 'str', name: 'str', op: 'str', sampled: 'bool', tracestate: 'str' = '', baggage: 'Optional[Mapping[str, str]]' = None) -> 'None'` | `strelton.observability.tracing` |
| `TraceContext` | class | `(trace_id: 'str', parent_span_id: 'str', sampled: 'bool' = True, tracestate: 'str' = '', baggage: 'Mapping[str, str]' = <factory>) -> None` | `strelton.observability.tracing` |
| `Transport` | class | `(config: 'TransportConfig') -> 'None'` | `strelton.observability.transport` |
| `TransportConfig` | class | `(endpoint: 'str', mode: 'str' = 'thread', max_queue: 'int' = 10000, timeout: 'float' = 2.0, max_retries: 'int' = 3, retry_budget: 'float' = 0.1, retry_budget_min: 'int' = 10, adaptive_concurrency: 'bool' = True, base_backoff: 'float' = 0.05, max_backoff: 'float' = 1.0, breaker_threshold: 'int' = 5, breaker_reset: 'float' = 5.0, headers: 'dict[str, str]' = <factory>, key: 'str' = '', wire_version: 'str' = 'auto', envelope_type: 'str' = 'application/x-strelton-envelope', workers: 'int' = 4, batch_size: 'int' = 64, batch_bytes: 'int' = 524288, batch_window: 'float' = 0.02, adaptive_batching: 'bool' = True, adaptive_immediate_depth: 'int' = 1, adaptive_hysteresis: 'int' = 1, reuse_connections: 'bool' = True, compress: 'bool' = True, wire_format: 'str' = 'envelope', spool_dir: 'str' = '', spool_per_pid: 'bool' = False, spool_max_events: 'int' = 100000, spool_max_bytes: 'int' = 104857600, spool_fsync: 'bool' = False, client_reports: 'bool' = True, queue_policy: 'str' = 'drop_newest', enqueue_timeout: 'float' = 0.0, spool_on_overflow: 'bool' = True, collect_queue_wait: 'bool' = False, queue_encoding: 'str' = 'auto', queue_compact_after: 'int' = 16, queue_compact_min_bytes: 'int' = 2048, queue_wait_sample_limit: 'int' = 4096, finalize: 'Optional[Callable[[dict[str, Any]], dict[str, Any]]]' = None) -> None` | `strelton.observability.transport` |
| `__version__` | constant | `'1.6.7'` | `strelton` |
| `active_span_count` | function | `() -> int` | `strelton` |
| `add_attachment` | function | `(data: 'Any' = None, filename: 'Optional[str]' = None, path: 'Optional[str]' = None, content_type: 'Optional[str]' = None, **options: 'Any') -> 'None'` | `strelton._facade` |
| `add_breadcrumb` | function | `(category: str = 'default', message: Any = '', *, level: str = 'info', data: Optional[dict[str, Any]] = None, timestamp: Optional[float] = None, crumb: Optional[dict[str, Any]] = None, hint: Optional[dict[str, Any]] = None, **kwargs: Any) -> bool` | `strelton` |
| `apply_remote_config` | function | `(remote: Any) -> bool` | `strelton` |
| `azure_function_handler` | function | `(function: Optional[collections.abc.Callable[..., Any]] = None, *, flush_timeout: Optional[float] = 2.0) -> Any` | `strelton` |
| `capture_check_in` | function | `(check_in_id: Optional[str] = None, status: str = 'in_progress', *, monitor_slug: Optional[str] = None, monitor_config: Optional[dict[str, Any]] = None, **options: Any) -> Optional[str]` | `strelton` |
| `capture_checkin` | function | `(monitor_slug: Optional[str] = None, check_in_id: Optional[str] = None, status: str = 'in_progress', **options: Any) -> Optional[str]` | `strelton` |
| `capture_event` | function | `(event: dict[str, Any], hint: Optional[dict[str, Any]] = None, **kwargs: Any) -> Optional[str]` | `strelton` |
| `capture_exception` | function | `(exc: Any = None, **extra: Any) -> Optional[str]` | `strelton` |
| `capture_feedback` | function | `(message: 'str', *, email: 'Optional[str]' = None, name: 'Optional[str]' = None, contact_email: 'Optional[str]' = None, event_id: 'Optional[str]' = None, scope: 'Optional[Any]' = None, **extra: 'Any') -> 'Optional[str]'` | `strelton._facade` |
| `capture_log` | function | `(message: str, level: str = 'info', **kwargs: Any) -> Optional[str]` | `strelton` |
| `capture_message` | function | `(message: str, severity: Optional[str] = None, **extra: Any) -> Optional[str]` | `strelton` |
| `capture_replay` | function | `(payload: 'Mapping[str, Any]', *, replay_id: 'Optional[str]' = None, segment_id: 'int' = 0, scope: 'Optional[Any]' = None, **extra: 'Any') -> 'Optional[str]'` | `strelton._facade` |
| `capture_replay_event` | function | `(event: 'Mapping[str, Any]', *, timestamp: 'Optional[float]' = None) -> 'bool'` | `strelton._facade` |
| `capture_session` | function | `(name: str, status: str, **kwargs: Any) -> Optional[str]` | `strelton` |
| `capture_trace_context` | function | `() -> 'Any'` | `strelton._facade` |
| `clear_breadcrumbs` | function | `() -> None` | `strelton` |
| `clear_dedupe` | function | `() -> None` | `strelton` |
| `close` | function | `(timeout: Optional[float] = 5.0) -> dict[str, Any]` | `strelton` |
| `configure_scope` | function | `(callback: Optional[collections.abc.Callable[[Any], None]] = None, **values: Any) -> Any` | `strelton` |
| `consent_scope` | function | `(categories: collections.abc.Iterable[str]) -> collections.abc.Iterator[None]` | `strelton.core.consent` |
| `continue_trace` | function | `(headers: collections.abc.Mapping[str, Any]) -> Any` | `strelton` |
| `end_session` | function | `(status: 'str' = 'ok') -> 'None'` | `strelton._facade` |
| `flush` | function | `(timeout: Optional[float] = None) -> bool` | `strelton` |
| `flush_async` | function | `(timeout: 'Optional[float]' = None, callback: 'Optional[Callable[..., Any]]' = None) -> 'bool'` | `strelton._facade` |
| `flush_replay` | function | `() -> 'int'` | `strelton._facade` |
| `flush_report` | function | `(timeout: Optional[float] = None) -> dict[str, Any]` | `strelton` |
| `get_baggage` | function | `() -> 'Optional[str]'` | `strelton._facade` |
| `get_breadcrumbs` | function | `() -> tuple[dict[str, Any], ...]` | `strelton` |
| `get_consent` | function | `() -> tuple[str, ...]` | `strelton` |
| `get_current_scope` | function | `() -> 'Scope'` | `strelton._facade` |
| `get_current_span` | function | `(scope: 'Optional[Any]' = None) -> 'Any'` | `strelton._facade` |
| `get_dedupe_stats` | function | `() -> dict[str, dict[str, Any]]` | `strelton` |
| `get_global_scope` | function | `() -> 'Scope'` | `strelton._facade` |
| `get_init_diagnostics` | function | `() -> dict[str, Any]` | `strelton` |
| `get_isolation_scope` | function | `() -> 'Scope'` | `strelton._facade` |
| `get_remote_config` | function | `() -> dict[str, Any]` | `strelton` |
| `get_replay_id` | function | `() -> 'Optional[str]'` | `strelton._facade` |
| `get_replay_stats` | function | `() -> 'dict[str, Any]'` | `strelton._facade` |
| `get_telemetry` | function | `() -> dict[str, Any]` | `strelton` |
| `get_traceparent` | function | `() -> 'Optional[str]'` | `strelton._facade` |
| `init` | function | `(dsn: Optional[str] = None, *, environment: Optional[str] = None, release: Optional[str] = None, debug: Optional[bool] = None, dry_run: Optional[bool] = None, sample_rate: Optional[float] = None, mode: Optional[str] = None, tracing: Optional[bool] = None, traces_sample_rate: Optional[float] = None, allowed_hosts: Optional[collections.abc.Sequence[str]] = None, handler: Optional[collections.abc.Callable[[dict[str, Any]], None]] = None, remote_config: Any = None, strict: bool = False, **options: Any) -> bool` | `strelton` |
| `init_option_sources` | function | `() -> dict[str, Any]` | `strelton` |
| `instrument_http` | function | `() -> list[str]` | `strelton` |
| `is_initialized` | function | `() -> bool` | `strelton` |
| `isolation` | function | `(**values: Any) -> collections.abc.Iterator[None]` | `strelton.core.scopes` |
| `isolation_scope` | function | `(**values: 'Any') -> 'Iterator[Scope]'` | `strelton._facade` |
| `lambda_handler` | function | `(function: Optional[collections.abc.Callable[..., Any]] = None, *, flush_timeout: Optional[float] = 2.0) -> Any` | `strelton` |
| `last_event_id` | function | `() -> 'Optional[str]'` | `strelton._facade` |
| `logger` | function | `` | `strelton` |
| `manifest` | function | `() -> dict[str, Any]` | `strelton` |
| `merged` | function | `() -> dict[str, Any]` | `strelton.core.scopes` |
| `metrics` | function | `` | `strelton` |
| `monitor` | function | `(name: str, schedule: Optional[str] = None, environment: Optional[str] = None) -> Any` | `strelton` |
| `new_scope` | function | `(**values: 'Any') -> 'Iterator[Scope]'` | `strelton._facade` |
| `new_trace` | function | `() -> 'None'` | `strelton._facade` |
| `process_session` | function | `(name: str, **kwargs: Any) -> Any` | `strelton` |
| `profiler` | function | `` | `strelton` |
| `redact` | function | `(value: Any, policy: Optional[Any] = None) -> Any` | `strelton` |
| `remove_attribute` | function | `(key: 'str') -> 'None'` | `strelton._facade` |
| `request_session` | function | `(name: str, **kwargs: Any) -> Any` | `strelton` |
| `scope` | function | `(**values: Any) -> collections.abc.Iterator[None]` | `strelton.core.scopes` |
| `set_attribute` | function | `(key: 'str', value: 'Any') -> 'None'` | `strelton._facade` |
| `set_attributes` | function | `(attributes: 'dict[str, object]') -> 'None'` | `strelton._facade` |
| `set_consent` | function | `(categories: collections.abc.Iterable[str]) -> None` | `strelton` |
| `set_context` | function | `(key: 'str', value: 'dict[str, Any]') -> 'None'` | `strelton._facade` |
| `set_extra` | function | `(key: 'str', value: 'Any') -> 'None'` | `strelton._facade` |
| `set_level` | function | `(value: 'str') -> 'None'` | `strelton._facade` |
| `set_organization` | function | `(organization_id: 'Any', *, name: 'Optional[str]' = None) -> 'None'` | `strelton._facade` |
| `set_tag` | function | `(key: 'str', value: 'Any') -> 'None'` | `strelton._facade` |
| `set_tags` | function | `(tags: 'dict[str, object]') -> 'None'` | `strelton._facade` |
| `set_tenant` | function | `(tenant_id: 'Any', *, name: 'Optional[str]' = None) -> 'None'` | `strelton._facade` |
| `set_transaction_name` | function | `(name: 'str', source: 'Optional[str]' = None) -> 'None'` | `strelton._facade` |
| `set_user` | function | `(value: 'Optional[dict[str, Any]]') -> 'None'` | `strelton._facade` |
| `start_replay` | function | `(replay_id: 'Optional[str]' = None, *, user: 'Optional[dict[str, Any]]' = None, tags: 'Optional[dict[str, Any]]' = None, timestamp: 'Optional[float]' = None) -> 'Optional[str]'` | `strelton._facade` |
| `start_session` | function | `(session_mode: 'str' = 'application') -> 'Any'` | `strelton._facade` |
| `start_span` | function | `(name: str = '', op: str = 'function', attributes: Optional[collections.abc.Mapping[str, Any]] = None, links: Optional[collections.abc.Sequence[collections.abc.Mapping[str, Any]]] = None, sampled: Optional[bool] = None, start_timestamp: Optional[float] = None, bind: bool = True, parent_span: Any = None, trace_context: Any = None) -> Any` | `strelton` |
| `start_transaction` | function | `(name: str = '', op: str = 'http.server', attributes: Optional[collections.abc.Mapping[str, Any]] = None, links: Optional[collections.abc.Sequence[collections.abc.Mapping[str, Any]]] = None, trace_context: Optional[Any] = None, sampled: Optional[bool] = None, start_timestamp: Optional[float] = None, bind: bool = True, parent_span: Any = None, source: Optional[str] = None, transaction: Optional[str] = None, **options: Any) -> Any` | `strelton` |
| `stats` | function | `() -> dict[str, Any]` | `strelton` |
| `stop_replay` | function | `(*, status: 'str' = 'ok', timestamp: 'Optional[float]' = None) -> 'bool'` | `strelton._facade` |
| `trace` | function | `(func: Any = None, *, name: Optional[str] = None, op: str = 'function', attributes: Optional[collections.abc.Mapping[str, Any]] = None, active: bool = True) -> Any` | `strelton` |
| `trace_context_from_otel` | function | `(span_context: 'Any') -> 'Any'` | `strelton._facade` |
| `withdraw_consent` | function | `(categories: Optional[collections.abc.Iterable[str]] = None) -> None` | `strelton` |

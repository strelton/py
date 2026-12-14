# Public API reference

Generated from `strelton.__all__` and live signatures by `tools/gen_reference.py`.

| Symbol | Kind | Signature | Module |
|---|---|---|---|
| `Config` | class | `(enabled: bool = True, debug: bool = False, dry_run: bool = False, sample_rate: float = 1.0, environment: str = 'production', release: str = '', environment_source: str = '', release_source: str = '', region: str = '', service: str = '', log_level: str = 'INFO', process_model: str = 'auto', queue_dir: str = '', importtime_path: str = '', host_agent_socket: str = '', tunnel: str = '', profiling: bool = False, perf: str = 'off', init: str = 'manual', tracing_enabled: bool = False, traces_sample_rate: float = 0.1, redaction_keys_add: tuple[str, ...] = (), redaction_patterns_add: tuple[str, ...] = (), redaction_entropy: bool = True, redaction_ip: str = 'truncate', consent_default: tuple[str, ...] = (), ignore_errors: tuple[str, ...] = (), control_flow: str = 'drop', dedupe_window: float = 60.0, dedupe_max_entries: int = 1000, breadcrumbs_logging: bool = True, breadcrumbs_http: bool = True, breadcrumbs_db: bool = True, max_breadcrumbs: int = 100, connection: Optional[Connection] = None) -> None` | `strelton.core.config` |
| `Connection` | class | `(key: str, kind: KeyKind, origin: str, project: str, environment: str = 'production', region: str = '', release: str = '', endpoint: str = '', warnings: tuple[str, ...] = ()) -> None` | `strelton.core.connection` |
| `RedactionPolicy` | class | `(deny_keys: 'frozenset[str]' = <factory>, allow_keys: 'frozenset[str]' = <factory>, patterns_add: 'tuple[str, ...]' = (), entropy: 'bool' = True, ip: 'str' = 'truncate', max_string: 'int' = 4096, max_scan: 'int' = 32768, max_depth: 'int' = 8, max_items: 'int' = 200, budget_seconds: 'float' = 0.05) -> None` | `strelton.core.redaction` |
| `Redactor` | class | `(policy: 'Optional[RedactionPolicy]' = None) -> 'None'` | `strelton.core.redaction` |
| `Span` | class | `(trace_id: 'str', span_id: 'str', parent_span_id: 'str', name: 'str', op: 'str', sampled: 'bool', tracestate: 'str' = '', baggage: 'Optional[Mapping[str, str]]' = None) -> 'None'` | `strelton.observability.tracing` |
| `TraceContext` | class | `(trace_id: 'str', parent_span_id: 'str', sampled: 'bool' = True, tracestate: 'str' = '', baggage: 'Mapping[str, str]' = <factory>) -> None` | `strelton.observability.tracing` |
| `Transport` | class | `(config: 'TransportConfig') -> 'None'` | `strelton.observability.transport` |
| `TransportConfig` | class | `(endpoint: 'str', mode: 'str' = 'thread', max_queue: 'int' = 1000, timeout: 'float' = 2.0, max_retries: 'int' = 3, base_backoff: 'float' = 0.05, max_backoff: 'float' = 1.0, breaker_threshold: 'int' = 5, breaker_reset: 'float' = 5.0, headers: 'dict[str, str]' = <factory>, wire_version: 'str' = 'auto') -> None` | `strelton.observability.transport` |
| `__version__` | constant | `'1.1.0'` | `strelton` |
| `add_breadcrumb` | function | `(category: str, message: Any, *, level: str = 'info', data: Optional[dict[str, Any]] = None) -> bool` | `strelton` |
| `apply_remote_config` | function | `(remote: Any) -> bool` | `strelton` |
| `azure_function_handler` | function | `(function: Optional[collections.abc.Callable[..., Any]] = None, *, flush_timeout: Optional[float] = 2.0) -> Any` | `strelton` |
| `capture_check_in` | function | `(check_in_id: str, status: str, **options: Any) -> Optional[str]` | `strelton` |
| `capture_event` | function | `(event: dict[str, Any]) -> Optional[str]` | `strelton` |
| `capture_exception` | function | `(exc: BaseException, **extra: Any) -> Optional[str]` | `strelton` |
| `capture_log` | function | `(message: str, level: str = 'info', **kwargs: Any) -> Optional[str]` | `strelton` |
| `capture_message` | function | `(message: str, severity: str = 'error', **extra: Any) -> Optional[str]` | `strelton` |
| `capture_session` | function | `(name: str, status: str, **kwargs: Any) -> Optional[str]` | `strelton` |
| `clear_breadcrumbs` | function | `() -> None` | `strelton` |
| `clear_dedupe` | function | `() -> None` | `strelton` |
| `close` | function | `(timeout: Optional[float] = None) -> None` | `strelton` |
| `configure_scope` | function | `(**values: Any) -> None` | `strelton` |
| `consent_scope` | function | `(categories: collections.abc.Iterable[str]) -> collections.abc.Iterator[None]` | `strelton.core.consent` |
| `continue_trace` | function | `(headers: collections.abc.Mapping[str, Any]) -> Any` | `strelton` |
| `flush` | function | `(timeout: Optional[float] = None) -> bool` | `strelton` |
| `get_breadcrumbs` | function | `() -> tuple[dict[str, Any], ...]` | `strelton` |
| `get_consent` | function | `() -> tuple[str, ...]` | `strelton` |
| `get_dedupe_stats` | function | `() -> dict[str, dict[str, Any]]` | `strelton` |
| `get_init_diagnostics` | function | `() -> dict[str, Any]` | `strelton` |
| `get_remote_config` | function | `() -> dict[str, Any]` | `strelton` |
| `get_telemetry` | function | `() -> dict[str, Any]` | `strelton` |
| `init` | function | `(dsn: Optional[str] = None, *, environment: Optional[str] = None, release: Optional[str] = None, debug: Optional[bool] = None, dry_run: Optional[bool] = None, sample_rate: Optional[float] = None, mode: Optional[str] = None, tracing: Optional[bool] = None, traces_sample_rate: Optional[float] = None, handler: Optional[collections.abc.Callable[[dict[str, Any]], None]] = None, remote_config: Any = None) -> bool` | `strelton` |
| `instrument_http` | function | `() -> list[str]` | `strelton` |
| `is_initialized` | function | `() -> bool` | `strelton` |
| `isolation` | function | `(**values: Any) -> collections.abc.Iterator[None]` | `strelton.core.scopes` |
| `lambda_handler` | function | `(function: Optional[collections.abc.Callable[..., Any]] = None, *, flush_timeout: Optional[float] = 2.0) -> Any` | `strelton` |
| `manifest` | function | `() -> dict[str, Any]` | `strelton` |
| `merged` | function | `() -> dict[str, Any]` | `strelton.core.scopes` |
| `monitor` | function | `(name: str, schedule: Optional[str] = None, environment: Optional[str] = None) -> Any` | `strelton` |
| `process_session` | function | `(name: str, **kwargs: Any) -> Any` | `strelton` |
| `redact` | function | `(value: Any, policy: Optional[Any] = None) -> Any` | `strelton` |
| `request_session` | function | `(name: str, **kwargs: Any) -> Any` | `strelton` |
| `scope` | function | `(**values: Any) -> collections.abc.Iterator[None]` | `strelton.core.scopes` |
| `set_consent` | function | `(categories: collections.abc.Iterable[str]) -> None` | `strelton` |
| `start_span` | function | `(name: str, op: str = 'function', attributes: Optional[collections.abc.Mapping[str, Any]] = None, links: Optional[collections.abc.Sequence[collections.abc.Mapping[str, Any]]] = None, sampled: Optional[bool] = None) -> Any` | `strelton` |
| `start_transaction` | function | `(name: str, op: str = 'http.server', attributes: Optional[collections.abc.Mapping[str, Any]] = None, links: Optional[collections.abc.Sequence[collections.abc.Mapping[str, Any]]] = None, trace_context: Optional[Any] = None, sampled: Optional[bool] = None) -> Any` | `strelton` |
| `trace` | function | `(name: Optional[str] = None, op: str = 'function') -> collections.abc.Callable[[collections.abc.Callable[..., Any]], collections.abc.Callable[..., Any]]` | `strelton` |
| `withdraw_consent` | function | `(categories: Optional[collections.abc.Iterable[str]] = None) -> None` | `strelton` |

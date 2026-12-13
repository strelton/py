# Configuration reference

Generated from `strelton.Config` by `tools/gen_reference.py`.

| Field | Type | Default | Environment | Meaning |
|---|---|---|---|---|
| `enabled` | `bool` | `True` | `STRELTON_ENABLED` | Enable or disable the SDK |
| `debug` | `bool` | `False` | `STRELTON_DEBUG` | Emit SDK debug logs |
| `dry_run` | `bool` | `False` | `STRELTON_DRY_RUN` | Inspect without network delivery |
| `sample_rate` | `float` | `1.0` | `STRELTON_SAMPLE_RATE` | Error and message sample rate |
| `environment` | `str` | `'production'` | `STRELTON_ENVIRONMENT` | Deployment environment |
| `release` | `str` | `''` | `STRELTON_RELEASE` | Release identifier |
| `environment_source` | `str` | `''` | derived | Detected source of the environment |
| `release_source` | `str` | `''` | derived | Detected source of the release |
| `region` | `str` | `''` | `STRELTON_REGION` | Data region |
| `service` | `str` | `''` | `STRELTON_SERVICE` | Service name |
| `log_level` | `str` | `'INFO'` | `STRELTON_LOG_LEVEL` | SDK log level |
| `process_model` | `str` | `'auto'` | `STRELTON_PROCESS_MODEL` | Delivery process model |
| `queue_dir` | `str` | `''` | `STRELTON_QUEUE_DIR` | Disk queue directory |
| `importtime_path` | `str` | `''` | `STRELTON_IMPORTTIME_PATH` | Import-time report path |
| `host_agent_socket` | `str` | `''` | `STRELTON_HOST_AGENT_SOCKET` | Host agent socket path |
| `tunnel` | `str` | `''` | `STRELTON_TUNNEL` | Relay tunnel identifier |
| `profiling` | `bool` | `False` | `STRELTON_PROFILING` | Enable profiling |
| `perf` | `str` | `'off'` | `STRELTON_PERF` | Performance mode |
| `init` | `str` | `'manual'` | `STRELTON_INIT` | Initialisation mode |
| `tracing_enabled` | `bool` | `False` | `STRELTON_TRACING` or `STRELTON_TRACING_ENABLED` | Enable tracing |
| `traces_sample_rate` | `float` | `0.1` | `STRELTON_TRACES_SAMPLE_RATE` | Trace sample rate |
| `redaction_keys_add` | `tuple[str, ...]` | `()` | `STRELTON_REDACTION_KEYS_ADD` | Additional redaction keys |
| `redaction_patterns_add` | `tuple[str, ...]` | `()` | `STRELTON_REDACTION_PATTERNS_ADD` | Additional redaction patterns |
| `redaction_entropy` | `bool` | `True` | `STRELTON_REDACTION_ENTROPY` | Enable entropy redaction |
| `redaction_ip` | `str` | `'truncate'` | `STRELTON_REDACTION_IP` | IP address policy |
| `consent_default` | `tuple[str, ...]` | `()` | `STRELTON_CONSENT_DEFAULT` | Default consent categories |
| `ignore_errors` | `tuple[str, ...]` | `()` | `STRELTON_IGNORE_ERRORS` | Error types to ignore |
| `control_flow` | `str` | `'drop'` | `STRELTON_CONTROL_FLOW` | Control-flow exception policy |
| `dedupe_window` | `float` | `60.0` | `STRELTON_DEDUPE_WINDOW` | Deduplication window in seconds |
| `dedupe_max_entries` | `int` | `1000` | `STRELTON_DEDUPE_MAX_ENTRIES` | Maximum deduplication entries |
| `breadcrumbs_logging` | `bool` | `True` | `STRELTON_BREADCRUMBS_LOGGING` | Capture logging breadcrumbs |
| `breadcrumbs_http` | `bool` | `True` | `STRELTON_BREADCRUMBS_HTTP` | Capture HTTP breadcrumbs |
| `breadcrumbs_db` | `bool` | `True` | `STRELTON_BREADCRUMBS_DB` | Capture database breadcrumbs |
| `max_breadcrumbs` | `int` | `100` | `STRELTON_MAX_BREADCRUMBS` | Maximum stored breadcrumbs |
| `connection` | `Optional[Connection]` | `None` | `STRELTON_DSN` or `STRELTON_KEY` | Parsed DSN connection |

# ADR-0026 — Structured Logs and Adapters

Status: accepted
Date: 2026-12-13

## Context

Workbook P-044 and PCAP-L01 to L07 require structured logs with levels, templates, attributes and trace links; a standard logging handler with a recursion guard; structlog, loguru and python-json-logger adapters; sampling by level with counted drops; template extraction; error-log promotion with dedupe; and redaction identical to events.

## Decision

- `strelton.capture_log` and `strelton.logs.capture_log` emit `event_type: "log"` events with `level`, `message`, `template`, optional `logger`, allowlisted attributes, optional trace and span identifiers, and optional exception information.
- `extract_template` normalises UUIDs, addresses, hex values, quoted strings and numbers. Grouping uses the template, not the values.
- `LogPolicy` defines the default attribute allowlist, maximum message length and maximum attribute count. Values are sanitised locally; the delivery pipeline still applies event redaction.
- An error or fatal log with exception information is promoted to an `exception` event. It carries the exception snapshot and the log template, so the existing exception deduplication applies. A non-error log keeps the exception as nested data.
- `LogSampler` samples by level, always keeps error, fatal and critical logs, and counts kept and dropped records.
- `StreltonLogHandler` integrates with the standard logging module, skips `strelton` logger names and uses a thread-local recursion guard. `install_log_handler` is idempotent and `uninstall_log_handler` removes the marked handlers from all known loggers.
- `structlog_processor`, `loguru_sink` and `json_logger_adapter` are dependency-free adapters. They accept the values the libraries already produce and do not import those libraries.
- Print capture is not provided. It remains an explicit opt-in outside this work item.

## Consequences and limits

- The default attribute allowlist is intentionally small. Callers that need more fields must pass a `LogPolicy` with an explicit allowlist.
- A promoted exception log uses the exception message as the event message and keeps the original log text in `log_template`.
- Sampling is local and independent per process. Counted drops are visible in `LogSampler.snapshot` but are not yet sent as self-telemetry.
- Template extraction is heuristic. It reduces values in common forms but does not parse arbitrary structured formats.
- Logging adapters do not install themselves. The application opts in by calling the adapter or installing the handler.

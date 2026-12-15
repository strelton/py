# Changelog

All notable changes to the Strelton Python SDK are recorded here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
The project uses [Semantic Versioning](https://semver.org/spec/v2.0.0.html).
Entries are newest first and describe work landed in this repository.

## [Unreleased]

### Added

- Contributor Covenant Code of Conduct and a security policy with private
  vulnerability reporting. The contribution guide and README now link both.
- GitHub issue forms and a pull request template.
- Runnable examples for quickstart, configuration, tracing and job check-ins.
- `metrics.increment` and `metrics.inc` aliases for counter increments.

### Changed

- Rewrote the README as a short install, integration and community guide.
- `init` now imports `asyncio`, AI instrumentation and inventory tooling only
  when they are needed, and transport workers start lazily with a default of
  one worker.
- HTTP delivery reuses keepalive connections per worker, sends single events as
  gzip envelopes, and tracks rate limits per event category with a global
  fallback.
- Crash file delivery is bounded and runs in the background, and `DiskQueue`
  keeps its counters and filename index incrementally instead of rescanning the
  spool directory.
- Removed the `tests/` and `docs/` trees. Verification now runs conformance,
  Ruff, mypy and practical drills; generated release metadata moves to
  `dist/release/`.
- The package project root is now `packages/`, with the import package at
  `packages/strelton/`. Build, install and release metadata live at
  `packages/pyproject.toml`.
- The README is now a high-level project guide without inline usage examples.
  Community links point at `master`.

### Fixed

- A raising `traces_sampler` falls back to the configured sample rate instead of
  dropping every trace.
- Non-finite float attribute values (`inf`, `-inf`, `nan`) are stringified before
  delivery instead of producing invalid JSON.
- `capture_exception`, `capture_message`, `capture_event` and `capture_checkin`
  return `None` when the event is dropped, and user-level drops are reported as
  discarded events with the matching category.
- A raising `event_scrubber` keeps the event and continues delivery, while a
  raising `before_send` drops the event and records a callback error.
- HTTP server spans expose the parsed hostname in `server.address` and the port
  in `server.port` instead of combining both in `server.address`.
- `flush` and `close` now share one deadline, clear the idle marker before
  publishing work, and unregister transport atexit callbacks on shutdown.
- Serialization failures are counted as rejected or dropped events, and invalid
  queue entries no longer terminate a transport worker.
- Breadcrumbs are attached only to error and message events, not logs, metrics,
  spans or check-ins, and an explicit `None` breadcrumbs value is replaced with
  the captured breadcrumb list.
- Explicit fingerprint lists and implicit grouping use the same NUL separator.
- Breadcrumbs are returned in timestamp order even when they were captured out
  of order.
- WSGI request paths include `SCRIPT_NAME`, and HTTP spans expose
  `http.response.status_code` alongside the legacy `http.status_code` key.
- Log handlers forward custom `extra` fields as log attributes when the policy
  allows them, and fall back to the numeric level when an application overrides
  a level name instead of silently treating the record as informational.
- Log handlers and the `strelton.logger` facade send raw interpolation
  parameters as `sentry.message.parameters.*` attributes, retain the unformatted
  template, and format `str.format` placeholders without failing on missing
  keys.
- A `before_send` hook that returns a non-mapping now drops the event instead of
  sending the original event.
- Span and scope teardown tolerate `LookupError` while resetting context tokens.
- Native aiohttp and Tornado middleware no longer report `asyncio.CancelledError`,
  `KeyboardInterrupt`, `GeneratorExit` or clean `SystemExit` as request errors.
- Metric names, units and tag keys are normalized to the Sentry wire format
  before delivery instead of being truncated as-is.
- Traced HTTP client calls record one HTTP breadcrumb instead of two, and their
  spans stay open until the response body is read or the response is closed.
- Nested HTTP instrumentation no longer creates an extra unfinished span or
  leaves a stale current span when a client library calls another instrumented
  layer.
- Distribution metrics without an active span no longer emit empty `trace_id`
  and `span_id` values in their exemplars.
- Release detection prefers `HEROKU_BUILD_COMMIT` over the deprecated
  `HEROKU_SLUG_COMMIT`.
- Outgoing HTTP propagation leaves AWS SigV4-signed headers and existing
  Sentry `baggage` members untouched.
- URL sanitization keeps IPv6 literals bracketed and tolerates invalid ports
  without raising from the instrumentation layer.
- WSGI middleware accepts integer status codes from frameworks such as Falcon.
- Combined `traceparent` and B3 headers use the first non-empty value, and
  duplicate ASGI or gRPC metadata entries keep the first occurrence.
- Async gRPC client and server interceptors keep isolation scopes and spans
  active across awaits, including streaming handlers.
- AI streaming instrumentation keeps async spans open until the stream is
  consumed, records iteration failures instead of leaking an open span, and
  finishes the span when a stream is closed early.
- AI instrumentation tolerates responses with failing properties and handlers
  that raise, so observability errors cannot fail a successful model call.
- Failed AI agent runs emit a run event with `error` status and the exception
  type instead of leaving the run marked as successful.
- Database spans include `db.system.name`, `db.operation.name`, `db.namespace`
  and `db.query.text` alongside the legacy attribute names.
- Stack frame snapshots tolerate filenames that cannot be resolved to absolute
  paths and line numbers that are missing or invalid.
- Attached stacktraces now use the same in-app and absolute-path rules as
  exception frames instead of marking every frame as application code.
- Missing attachment paths degrade to an empty payload instead of raising.
- Source context handles frames without a usable line number.
- Celery task publishing propagates the active trace context while preserving
  user-provided headers and third-party baggage members.
- Incoming `sentry-trace` headers are honored ahead of generic W3C trace
  headers, WSGI middleware forwards `HTTP_SENTRY_TRACE`, outgoing propagation
  emits `sentry-trace`, and a caller-supplied `sentry-trace` value is not
  overwritten.

### Removed

- The `vectors/` conformance fixture and its `vectors` drill. Runtime code and
  release artifacts do not use the local vector pack.
- `agent.md`. `AGENTS.md` is now empty.

## [1.4.7] - 2026-12-15

### Changed

- The repository and the `strelton` package are now MIT licensed. Package
  metadata and classifiers declare MIT, and both license files carry the
  standard MIT text.
- Added `CONTRIBUTING.md` with setup, verification, security reporting and
  pull request expectations, and linked it from the README.
- GitHub releases now render their notes from the matching `CHANGELOG.md`
  section instead of publishing only a compare link.

## [1.4.6] - 2026-12-15

### Fixed

- Session envelope items now follow the Sentry session schema: `session_id`
  maps to `sid`, process or server identity fills `did`, timestamps use RFC
  3339, release and environment move into `attrs`, and the internal `errored`
  outcome becomes `exited` with an error count.
- Check-in envelope items expose `environment` at the standard top-level key
  instead of only the internal `check_in_environment` field.

## [1.4.5] - 2026-12-13

### Added

- Envelopes now send attachment content as native binary `attachment` items
  with filename, content type and length, and remove the base64 payload from
  the event body. Metadata-only attachments stay in the event body.
- Explicit `wire_format="envelope"` now uses an envelope even for a single
  queued event, so attachment items work for one-event batches too.

## [1.4.4] - 2026-12-13

### Added

- Envelopes now emit standard Sentry item types for transactions, spans,
  sessions, check-ins, profiles and replay events instead of labelling every
  item as a generic event.

### Changed

- Duplicate suppression is now opt-in. The default `dedupe_window` is `0`, so
  repeated identical exceptions are delivered every time unless
  `dedupe_window` or `STRELTON_DEDUPE_WINDOW` explicitly enables a window.
- The publish workflow now skips the PyPI upload when the version already
  exists, so a failed GitHub release step can be retried without republishing.
- Release checksums use asset basenames instead of `dist/` paths.

## [1.4.3] - 2026-12-13

### Added

- `flush_report(timeout)` returns `flushed`, `remaining`, `queued`,
  `timed_out`, `dropped`, `drop_reasons` and `elapsed` instead of hiding
  delivery state behind a boolean. `close(timeout)` uses a five-second
  deadline by default and returns the same report plus `stopped` and
  `shutdown_remaining`.
- `client_reports=True` sends a batched Sentry `client_report` envelope item
  with `discarded_events` after local queue or backpressure drops.
- `queue_policy="drop_newest"` or `"drop_oldest"` and `enqueue_timeout`
  provide explicit queue backpressure. Drops are counted by reason.
- Transport statistics expose `attempted`, `rejected`, `never_attempted`,
  `http_attempts`, `last_status`, `last_error`, `last_retry_after` and queue
  policy.

### Fixed

- Every queued event is attempted at least once before a permanent rejection
  is declared. The circuit breaker no longer opens for terminal 4xx
  responses, so a 400 endpoint cannot leave most of a 1,000-event batch
  unattempted.
- Envelopes use the standard `/api/<project>/envelope/` path and send
  `Accept: application/x-sentry-envelope`; the no-slash path remains a
  one-time fallback.
- Long `Retry-After` values open a rate-limit window instead of blocking a
  worker, while short values still retry with jittered backoff.
- An exception explicitly passed to `capture_exception()` is not emitted a
  second time by the unhandled-exception hook.
- Attachment filenames and content types pass through the same redaction
  policy as the rest of the event.
- `close()` can no longer block indefinitely on a full queue.

## [1.4.2] - 2026-12-13

### Added

- The transport batches events into Sentry envelopes, gzips envelope bodies,
  uses four worker threads by default and raises the default memory queue to
  10,000 events. It falls back to uncompressed envelopes and then raw event
  requests when a receiver rejects the newer wire formats.
- `queue_dir` / `STRELTON_QUEUE_DIR` integrates the durable disk queue with the
  transport. Overflow events are spooled atomically and drained on send or on
  the next `init`.
- `workers`, `batch_size`, `batch_bytes`, `compress`, `wire_format`,
  `spool_max_events`, `spool_max_bytes` and `spool_fsync` are available as
  `init()` options.
- SIGTERM and SIGINT handlers flush queued events before running the previous
  handler, and forked children reset their transport and dedupe state.

### Fixed

- Permanent 4xx responses are no longer retried. Only connection failures,
  timeouts, 408, 425, 429 and 5xx responses are retried.
- `init(dedupe_window=0)` now disables duplicate suppression. The
  `dedupe_max_entries` option is also honored.
- Email addresses are redacted from event strings by default.
- `flush(timeout)` now drains the disk spool and reports `False` when the
  deadline expires instead of relying only on an idle in-memory queue.
- `init()` no longer fails in a Python subinterpreter that cannot install
  process signal handlers.

## [1.4.1] - 2026-12-14

### Changed

- Publishing is now tag-driven. The workflow checks the tag against the package
  version, runs the verification gate, checks distributions with Twine,
  publishes through OIDC trusted publishing, and attaches the wheel, sdist and
  checksums to the GitHub release.
- Real-package CI now covers HTTP clients, messaging, orchestration, vector
  stores, plotting, agent frameworks and LangChain/LlamaIndex in separate jobs.
  The base verification suite installs `requests` and `httpx`, so the HTTP
  client tests run instead of skipping.

### Security

- Removed the exposed local token file, restored the ignored local secret
  manager, and documented the unexplained tracked-file changes that removed
  secret-handling references.

## [1.4.0] - 2026-12-14

### Added

- AI provider instrumentation now installs a guarded post-import hook, so
  OpenAI, Anthropic, Gemini, Cohere, Groq, LiteLLM, Ollama, Mistral, Together,
  Fireworks and vLLM modules are patched when imported after
  `strelton.init()`.
- Provider response extraction now understands Anthropic content blocks and
  Gemini candidate parts, plus Cohere billed-unit token counts and Gemini
  candidate finish reasons. Together, Fireworks and vLLM path maps were added.
- LangChain and LangGraph callbacks are captured by
  `StreltonLangChainHandler` and `instrument_langchain`, which patch callback
  managers so chains, chat models, tools and retrievers emit spans and events
  with token usage and error status.
- Vector-store clients for Qdrant, Chroma, Pinecone and Milvus are patched
  automatically when their modules load, recording operation timing, result
  counts, errors and store identity through `VectorStoreTelemetry`.
- LlamaIndex dispatcher events are captured by
  `StreltonLlamaIndexHandler`; `instrument_llamaindex` registers the handler
  automatically and emits completion spans with token usage and errors.
- CrewAI, PydanticAI, AutoGen, Semantic Kernel, Agno and OpenAI Agents runner
  methods are wrapped automatically with `ai.agent` spans and framework events,
  including async methods and late-imported classes.
- AI instrumentation now uses a default token-price table for common OpenAI,
  Anthropic, Gemini, Mistral and Cohere models, including versioned model-name
  prefix matching. `strelton.init` passes the default table and the event sink
  so AI calls emit cost and token events automatically.
- Weaviate query, data and aggregate managers are auto-instrumented alongside
  Qdrant, Chroma, Pinecone and Milvus, with result counts from `.objects`.
- NATS publish/request, Google Pub/Sub publish, Azure Service Bus send and
  AWS SQS send/receive calls are auto-instrumented with messaging spans,
  trace-header propagation where the protocol supports it, and error events.
  Wrappers preserve positional arguments such as NATS `reply`/`timeout` and
  Pub/Sub `ordering_key`.
- Airflow `BaseOperator.execute`, Temporal `Client.start_workflow` and
  `Client.execute_workflow`, Prefect `Task.__call__`/`Task.run`, and Dagster
  `execute_core_compute` are auto-instrumented with orchestration spans and
  success/error events. Dagster failures report the root cause instead of the
  wrapper exception.
- Kubernetes pod listings are instrumented with `kube.health` spans and
  `kube_health` events covering phases, restarts, CrashLoopBackOff,
  ImagePullBackOff and not-ready containers.
- Enterprise alert routing supports Slack, Teams, Discord and PagerDuty
  webhooks with severity filtering and fingerprint deduplication, plus issue
  creation for GitHub, GitLab, Jira and Linear.
- Real-package integration tests now exercise the adapters against installed
  upstream clients: Dagster jobs, Airflow operators, Temporal clients, Prefect
  tasks, NATS publish/request, AWS SQS via `Stubber`, Google Pub/Sub publish,
  Azure Service Bus send, Weaviate collection managers, LangChain, LlamaIndex,
  CrewAI, Pydantic AI, AutoGen, Semantic Kernel, Agno and OpenAI Agents. Tests
  skip when a client is absent; an adapter is not treated as supported until
  its real-package test passes with the client installed.
- Generic WSGI and ASGI middleware now propagates correlation identifiers,
  reports route patterns, flags slow requests, monitors WebSocket close codes
  and ASGI lifespan startup/shutdown, and prevents duplicate exception reports
  between middleware and global hooks. Background work can opt into the same
  capture path with `capture_background`.
- Framework adapters now cover Litestar, Falcon, Pyramid, Quart, Bottle,
  CherryPy, Hug, BlackSheep, Robyn and Reflex in addition to Django, Flask,
  FastAPI, Starlette, aiohttp, Sanic and Tornado.
- HTTP client telemetry records duration, status, retry count and error type
  for `requests`, `httpx`, `urllib3`, `aiohttp`, `httpcore`, `curl_cffi` and
  `niquests` even when tracing is disabled. Nested client layers are collapsed
  into one event and query strings are never captured.
- HTTP client instrumentation installs a post-import hook, so clients
  imported after `strelton.init()` are patched without requiring an import
  before initialization.
- Database instrumentation adds automatic SQLite patching, generic DB-API
  support, transaction commit/rollback spans, and adapters for DuckDB,
  ClickHouse, Snowflake, Oracle, MySQL, MariaDB, CockroachDB, TiDB,
  Elasticsearch, OpenSearch, Cassandra, Neo4j and Couchbase.
- OpenTelemetry export now covers metrics and logs in addition to spans, with
  pure-stdlib OTLP/HTTP JSON payload builders and an `OTLPHTTPExporter`.
- AI provider module instrumentation can wrap already imported OpenAI, Google,
  Anthropic, Cohere, Groq, LiteLLM, Ollama and Mistral modules.
- Integration registry reports installed, loaded, auto-instrumented and missing
  optional dependencies. `strelton doctor` includes the registry summary.
- Optional dependency groups now cover web frameworks, HTTP clients, databases,
  queues, cloud services, AI providers, vector stores, infrastructure,
  notifications and profiling.

### Changed

- Airflow instrumentation patches both the legacy
  `airflow.models.baseoperator.BaseOperator` path and the Airflow 3
  `airflow.sdk.bases.operator.BaseOperator` path. The `airflow` extra now
  installs on Python 3.13.
- Adapter wrappers upgrade cleanly when an explicit handler is installed after
  a late-import hook has already patched a framework, instead of leaving the
  first handler in place.
- HTTP and AI late-import instrumentation share one guarded
  `builtins.__import__` dispatcher instead of installing separate wrappers.
- `strelton.init` installs HTTP client instrumentation and SQLite instrumentation
  by default, not only when tracing is enabled.

### Fixed

- Background transport mode now flushes queued events during interpreter
  shutdown instead of losing them when the process exits.
- `capture_exception` accepts `sys.exc_info()`-style tuples and other tuples
  containing an exception instance or exception class.

## [1.3.7] - 2026-12-14

### Performance

- Removed the per-event `os.urandom` call used for event IDs. It occasionally
  blocked for hundreds of milliseconds under load; event IDs now come from a
  thread-local PRNG, mix in the PID so forked workers do not repeat sequences,
  and keep the same 32-character hex shape.
- Hand the GIL to other threads every two deliveries with a zero-timeout
  `select`. Concurrent capture keeps near single-thread tail latency without
  the syscall stalls that `os.urandom` introduced.
- Cached the working directory used for stack roots and relative frame paths.
  `capture_exception` no longer calls `os.getcwd()` or `os.path.abspath()` for
  every frame on every event; the path cache is keyed by the cached working
  directory so `chdir` cannot leave stale absolute paths.
- Redaction counts digits in one pass, gates numeric patterns on a cheap
  nine-digit probe, skips entropy scans for low-diversity strings, and reuses
  the redacted form of repeated long strings within one event.
- `process_identity()` returns the cached identity without taking a lock while
  the PID is unchanged; scopes, breadcrumbs, consent, filters, telemetry,
  transport sequencing and lazy facade lookups take their fast paths.

Benchmark on 4 vCPU, 4 KiB payload, 3,000 events, network ingest, median of 5:
messages at 4-10 workers P50 0.09 ms, P99 0.16-0.17 ms, 9.5k-10.0k events/s;
exceptions P50 0.14 ms, P99 0.23-0.24 ms, P999 0.29-0.55 ms, 6.6k-6.8k
events/s. Exception P999 was 78-226 ms before. Full tables:
`docs/workbook/EVIDENCE/comparison/baseline/STRELTON-1.3.7.md`.

### Fixed

- Release gate no longer fails when the current version tag points at an
  earlier commit; the version is advanced to 1.3.7.

## [1.3.6] - 2026-12-14

### Changed

- Replaced vendor-specific terminology with neutral reference SDK language in
  documentation, benchmark tooling and scorecard evidence.
- Removed legacy vendor-specific release and environment aliases; use
  `STRELTON_RELEASE` and `STRELTON_ENVIRONMENT`.
- Rate-limit parsing now accepts any response header ending in `rate-limits`.
- Benchmark baselines load through `STRELTON_BASELINE_SDK`; `--sdk baseline`
  and `--baseline-no-stacktrace` replace the vendor-specific options.

### Fixed

- Scorecard baseline evidence reports current SDK measurements instead of a
  stale placeholder version.

## [1.3.5] - 2026-12-14

### Changed

- Redaction now treats structural event fields (`event_id`, `sdk`, `process`,
  `frames`, `stacktrace`, `platform`, `level`, `type`, `timestamp`) as safe
  containers. Stack traces keep their `filename`, `abs_path`, `module` and
  `function` values instead of collapsing paths to `[Filtered].py`, while
  user-controlled fields are still redacted.
- IP, IBAN, PAN, IFSC, UPI, Aadhaar, phone and entropy checks run only when
  their cheap preconditions match. Digit counting uses one scan per string.
- Redaction has an operation counter and checks its deadline every 64
  operations instead of every operation.
- `init` forwards `max_queue`, `timeout`, `max_retries`, backoff, breaker and
  header options to `TransportConfig`.
- Every delivery attempt sends `X-Strelton-Event-Id` so retries can be
  de-duplicated by the receiver.

### Added

- `tools/benchmark.py`: reproducible Strelton vs a reference SDK benchmark with
  latency percentiles, throughput, RSS sampling, tracemalloc peak, network
  mode, think time, repeated runs and transport telemetry.
- `network-reliability` drill: connection close, unavailable server, timeout,
  HTTP 429 rate limit, retry idempotency, buffering/flush and queue-overflow
  accounting.

### Performance

- 10,000 events, 20 concurrent workers, 1 ms think time, 3 runs:
  messages P50 0.067-0.072 ms, P99 1.15-1.23 ms, 11,107-11,929 events/s;
  exceptions P50 0.134-0.144 ms, P99 4.67-5.58 ms, 6,060-6,546 events/s.
  With a 4 KiB message: messages P50 0.134-0.146 ms, P99 1.26-2.60 ms;
  exceptions P50 0.245-0.256 ms, P99 9.02-9.83 ms.
- Saturating 20 workers, 10,000 events: messages P50 0.045-0.059 ms,
  P95 0.064-0.076 ms, P99 0.074-0.110 ms, 16,571-20,510 events/s;
  exceptions P50 0.109-0.122 ms, P95 0.146-0.190 ms, 7,816-9,362 events/s.
  The exception P99 tail is 50-58 ms on this 4-core runner and is dominated
  by GIL and OS scheduling, not per-event work.
- Reference SDK 3.1.0 in the same harness, 20 workers, 1 ms think time, message
  stack traces disabled: messages P50 0.199 ms, P99 3.21 ms; exceptions
  P50 6.55 ms, P99 23.49 ms. With the reference SDK's default
  `attach_stacktrace=True`: messages P50 36.29 ms, P99 63.99 ms.
- 1,000,000 messages, 20 workers: RSS 33.273 MiB to 33.492 MiB, peak
  33.699 MiB, zero dropped events, 16,508 events/s.

### Fixed

- IFSC values with a single zero, such as `HDFC0ABCDEF`, are redacted.
- Aadhaar and UPI values are redacted without requiring a digit-heavy scan.
- Stack frame paths in delivered events remain usable instead of being
  replaced by `[Filtered].py`.

### Verification

- 23 contract tests pass; conformance reports 357 files and 0 problems.
- Redaction, privacy, stack-capture, exception-hooks, vectors, transport,
  network-reliability, ingest-roundtrip, ingest-fault-500, sdk-parity and
  perf drills pass.

## [1.3.4] - 2026-12-14

### Added

- Matplotlib integration: `instrument_matplotlib` and
  `MatplotlibInstrumentation` emit `plot` events and spans for `Figure.savefig`,
  `Figure.show`, `pyplot.savefig` and `pyplot.show`, including output format,
  duration, status and error type. Image data is not collected.
- Optional extras for named services and groups: `web`, `jobs`, `databases`,
  `queues`, `ml`, `torch`, `pytorch`, `plotting`, `matplotlib`, `plots`,
  `opentelemetry`, `mcp`, `gpu`, `grpc`, `graphql`, `scrapy` and `all`.
- PyPI classifiers for Matplotlib, AI and visualization topics.
- Matplotlib integration tests for save, show, output format, errors and
  uninstall.

### Fixed

- The README Python badge now lists 3.9, 3.10, 3.11, 3.12, 3.13, 3.14 and 3.15
  instead of stopping at 3.13.
- The README extras table documents service coverage and directs custom
  services to `start_span`, `trace` and `instrument_http`.

### Verification

- 21 contract tests pass on CPython 3.9 through 3.15, including the Matplotlib
  save, show and error paths.
- Conformance reports 355 files and 0 problems; Ruff and mypy are clean over
  216 source files.
- Wheel and sdist build, `twine check`, release gate and installed-wheel smoke
  tests pass.

## [1.3.3] - 2026-12-14

### Added

- Python 3.14 and 3.15 classifiers and package metadata for the latest
  CPython releases.
- Compatibility coverage for CPython 3.11 through 3.15, including the
  free-threaded 3.13, 3.14 and 3.15 builds.
- Compatibility matrix rows for CPython 3.14, 3.14 free-threaded, 3.15 and
  3.15 free-threaded.

### Changed

- README support statement now covers Python 3.9 through 3.15.
- The contract suite runs on CPython 3.9 through 3.15.

### Verification

- Contract tests pass on CPython 3.9 through 3.15.
- Every runtime module imports on CPython 3.9 through 3.15, including
  free-threaded builds.
- Framework drills pass on CPython 3.15 with the optional Django, Flask and
  FastAPI dependencies installed.
- PyPI wheel installs verified on CPython 3.11 through 3.15; the installed CLI
  and all 215 modules load on CPython 3.15.
- Conformance, Ruff, mypy, release gate and the full drill suite pass.

## [1.3.2] - 2026-12-14

### Changed

- Repositioned the package summary and README around the current product
  statement: "Pure-Python observability SDK for applications, jobs and AI/ML
  workloads."
- Added PyPI classifiers, keywords, project URLs, issue tracker and changelog
  links that match the implemented SDK.
- Rewrote the README with installation, quick start, API, configuration,
  framework, error handling, AI/ML, background job, documentation,
  contribution and license sections. Examples use implemented APIs and a
  dry-run event handler.
- Added a `test` extra and a public API suite that covers initialisation,
  messages, exceptions, custom events, logs, traces, metrics, jobs, redaction,
  AI instrumentation, training runs, CLI entry points and the README quick
  start.
- Added `pytest` to the verification gate.

### Fixed

- Replaced stale package text that still surfaced the old placeholder wording
  in PyPI and search results.

### Verification

- Conformance, Ruff, mypy, pytest, release gate and the full drill suite pass.
- PyPI wheel install verified on Python 3.9 and 3.13; sdist install verified
  on Python 3.13.

## [1.3.1] - 2026-12-14

### Added

- `allowed_hosts` on `strelton.init` and the `STRELTON_ALLOWED_HOSTS`
  environment variable, so self-hosted endpoints outside the default
  `strelton.io` allowlist can be configured without patching the SDK.

### Fixed

- README DSN examples now use an allowlisted host and explain that `bra_pat_`
  and `bra_sa_` credentials are management keys, not runtime ingest keys.

### Verification

- `config` and `facade` drills cover the new host allowlist paths.
- Conformance, Ruff, mypy and the full drill suite pass.

## [1.3.0] - 2026-12-14

### Added

- Reference SDK 3.1.0 parity for cron monitors: `strelton.crons` with
  `capture_checkin`, `MonitorStatus` and `monitor`, generated check-in ids,
  `monitor_slug`, `monitor_config`, and `APSchedulerIntegration` with crontab
  and interval conversion, timezone names and executor patching.
- HTTP server spans now carry standard request attributes at span start,
  including `http.request.method`, `url.path`, `url.full`,
  `network.protocol.name`, `server.address`, `server.port`,
  `client.address` and `user_agent.original`.
- Rate-limit parsing keeps the longest window across all categories in a
  single rate-limit header.
- `strelton.core.matching.match_regex_list` tolerates empty and invalid
  patterns without raising `IndexError` or `re.error`.
- `apscheduler` package extra.
- PyPI-ready README with install, DSN, tracing, cron, framework, CLI and
  troubleshooting guidance.

### Changed

- `strelton.init` runs `setup` or `setup_once` on integration objects passed
  through `integrations=[...]`.
- `capture_check_in` accepts an omitted check-in id and reference-compatible
  monitor fields while preserving the existing positional API.
- Version aligned to `1.3.0` across the package, workspace, `uv.lock`,
  drill-kit and release drill.

### Fixed

- The wheel now includes the top-level `crons`, `logger`, `metrics` and
  `profiler` modules. Earlier wheels omitted them because only a fixed list of
  top-level files was mapped into the wheel.
- Scheduler wrappers are marked so APScheduler monitor integration does not
  create duplicate check-ins when `instrument_apscheduler` is also used.

### Verification

- Conformance, Ruff and mypy pass.
- The full drill suite passes, including `sdk-parity`, `jobs`, `schedulers`,
  `web`, `scopes`, `reference`, `py39-compat` and `release-pack`.
- A clean virtual environment installs the wheel and exercises the public
  package, CLI and cron modules.

## [1.2.0] - 2026-12-14

### Added

- Top-level scope API: `get_current_scope`, `get_global_scope`,
  `get_isolation_scope`, `new_scope`, `isolation_scope`, `set_tag`, `set_tags`,
  `set_context`, `set_extra`, `set_user`, `set_level`, `set_attribute`,
  `set_attributes` and `remove_attribute`.
- Lifecycle hooks: `before_send`, `before_send_transaction`,
  `before_breadcrumb`, `event_scrubber` and `attach_stacktrace`.
- Attachments through `add_attachment` and the scope, with metadata, SHA-256
  and optional base64 payload.
- `strelton.metrics` with `count`, `gauge`, `distribution`, histogram and
  cardinality helpers; `strelton.logger` with severity helpers; and
  `strelton.profiler` with process-wide start and stop.
- Application sessions with `start_session`, `end_session` and
  `capture_session`.
- Trace helpers: `new_trace`, `get_traceparent`, `get_baggage`,
  `get_current_span` and `set_transaction_name`.
- `start_timestamp` on spans and transactions, plus `traces_sampler`.
- Public `Scope` with tag, context, extra, user, level, attribute,
  fingerprint and attachment accessors; scope context managers now yield the
  active scope.
- `configure_scope` accepts a callback or works as a context manager.
- `trace` works both as `@trace` and `@trace(...)`; spans accept `parent_span`,
  `bind`, `source`, `start_timestamp` and the `transaction` keyword, and bind
  to the current context on creation.
- Span helpers: `get_attributes`, `set_attributes`, `remove_attribute`,
  `add_links`, `end`, `active`, `start_timestamp` and `end_timestamp`.
- `last_event_id`, `flush_async` and tuple exception capture.
- Transport rate-limit state that honours `Retry-After` and rate-limit headers
  and keeps the longest active window.
- List fingerprints for custom grouping.
- `metrics.timing`, profiler sampling constants and a `running` state; the
  profiler starts automatically when `profiles_sample_rate` is positive.
- `before_send` and `before_send_transaction` now drop events when the hook
  returns `None`.
- `sdk-parity` drill covering the new surface.

### Changed

- Scope values now apply tags, contexts, extras, user, level, attributes,
  transaction and attachments directly to events.
- Message and exception events carry an explicit level before scope merge.
- Attachment metadata bypasses generic value redaction while the rest of the
  event is still redacted.
- Version aligned to `1.2.0` across the package, workspace, `uv.lock` and
  drill-kit.

### Verification

- Existing facade, filter, attachment, metric, log, trace, session, profiling,
  scope and transport drills pass.
- The new `sdk-parity` drill passes.

## [1.1.0] - 2026-12-14

### Added

- Cross-OS spawn workflow for Linux, macOS and Windows with committed runner
  evidence.
- GPU-shaped OOM and NCCL timeout drill using CPU PyTorch error classes in the
  main process and a spawned worker.
- Sigstore keyless signing of the release checksums through the GitHub Actions
  OIDC identity.
- Owner decision record for `Q-P1` to `Q-P11`.
- ADRs 0092 to 0094.

### Changed

- `tools/sign_release.py --verify` recomputes every artifact size and SHA-256
  named in the attestation, so a signed but modified artifact fails.
- The soak runner retries a failed chunk instead of counting it as completed.
- The release signing workflow takes the tag as a dispatch input and derives
  the certificate identity from the branch that runs it.
- Release version aligned to `1.1.0` across the package, workspace, `uv.lock`
  and drill-kit.

### Verification

- 119 drills pass, including cross-OS spawn and GPU-shaped errors.
- 54 edge cases: 53 covered, 1 simulated, 0 partial.
- Conformance, Ruff and mypy pass.
- Release gate reports zero problems for the 1.1.0 wheel and sdist.

## [1.0.0] - 2026-12-13

### Added

- User README at the repository root and in the package, covering install,
  quick start, tracing, jobs, CLI, privacy, compatibility and development.
- `LICENSE` with the proprietary notice.
- `tools/pack_release.py` release bundles with wheel, sdist, docs, ADRs,
  compatibility matrix, `RELEASE.json` and `SHA256SUMS`.
- Optional full evidence bundle for review.
- ADR 0084 recording the 1.0 stability and packaging decisions.
- Project URLs, keywords and Python 3.9-3.13 classifiers in package metadata.

### Changed

- Version aligned to `1.0.0` across the package, workspace, `uv.lock` and
  drill-kit.
- `strelton-run` now returns the target exit code and writes no result text to
  stdout.
- The release gate ignores release bundle archives when auditing the wheel and
  sdist.

### Verification

- 111 drills pass, including the new launcher exit-code and quiet-output checks.
- Conformance, Ruff and mypy pass.
- Six interpreters import every runtime module.
- Release gate reports zero problems for the 1.0.0 wheel and sdist.

## [0.5.6] - 2026-12-13

### Fixed

- Python 3.9 imports for all runtime modules. PEP 604 union annotations now use
  postponed evaluation, so importing `strelton`, domain packages and `_compat`
  shims no longer raises `TypeError` on the 3.9 floor.

### Added

- `tools/compat_matrix.py` importing every runtime module on CPython 3.9–3.13
  and free-threaded 3.13, and generating `docs/workbook/COMPAT.md`.
- `py39-compat` drill guarding the 3.9 floor.

## [0.5.5] - 2026-12-13

### Added

- `tools/release_gate.py` checking version alignment across the package,
  `uv.lock`, drill-kit, changelog and tag, plus artifact metadata, `py.typed`,
  `.pth` files and package-root metadata.
- Generated release `SIZE.md`, `PROVENANCE.md`, SPDX `SBOM.json` and
  `provenance.json` with artifact hashes and evidence counts.
- `release-gate` drill covering clean artifacts and common packaging faults.

## [0.5.4] - 2026-12-13

### Added

- Pyodide and Cloudflare Python Workers detection as constrained runtimes with
  no threads, sockets, subprocesses or filesystem access.
- `FetchTransport` for host-runtime `fetch` delivery with bounded bodies,
  optional retries and sent/failed/dropped counters.
- `constrained-runtime` drill covering detection, delivery, failures, body caps
  and capability reporting.

## [0.5.3] - 2026-12-13

### Added

- Databricks, SageMaker, Vertex AI and Azure ML job detection and wrappers.
  Summaries cover driver flag, task, worker, stage and record counts, failures,
  status and duration. Environment values, hyperparameters and data are never
  included.
- `ml-jobs` drill covering detection, wrappers, failure paths and privacy.

## [0.5.2] - 2026-12-13

### Added

- GUI exception hooks for Qt (PySide and PyQt), Tkinter, Kivy and wxPython.
  Hooks cover `sys.excepthook`, Tkinter callback errors and Qt `notify` without
  importing GUI libraries. The default event is metadata-only.
- Host-agent out-of-process profiling requests with an explicit approval id,
  bounded sample counts, stack-only results and denied/error statuses.
- `gui-frameworks` and `remote-profile` drills.

## [0.5.1] - 2026-12-13

### Added

- Training run summaries for step time, throughput, checkpoint time, failure
  categories, restarts and status. No data, weights or exception messages.
- Data loading bottleneck detection with GPU idle ratio, input wait time and
  worker starvation hints. No input contents.
- Opt-in SQL injection and SSRF-shaped pattern counters with route and method
  totals. Patterns are counted; payloads are never stored.
- `training-runs`, `data-loading` and `threat-signals` drills.

### Changed

- Package source is flat at `packages/strelton/` instead of
  `packages/strelton/src/strelton/`. Wheel force-includes the package root.
- Drill and gate commands use `PYTHONPATH=packages:tools` and
  `mypy packages/strelton`.

## [0.5.0] - 2026-12-13

### Added

- Data-operation timing summaries for pandas and polars with opt-in sampling.
  Records library, operation, duration, row count and status only.
- `instrument_data_operation` decorator with synchronous and asynchronous
  support and bounded retention.
- Spark, Ray and Dask job summaries for tasks, stages, partitions, records,
  failures, status and duration. Counts only; no data contents.
- `data-jobs` drill covering sampling, row counts, asynchronous calls, job
  counters, exception accounting, privacy and bounds.
- Compatibility re-export for `strelton.data_jobs`.

## [0.4.9] - 2026-12-13

### Added

- Supply-chain audit for duplicate distribution names, missing metadata,
  typosquat candidates against a trusted name list and top-level site-packages
  entries not owned by an installed distribution.
- `audit_distributions` works on injected metadata; `scan_installed` reads
  distribution metadata and optional directory entry names without reading file
  contents.
- Findings are bounded by `max_findings`, report truncation, and emit a
  `supply_chain` event with names, versions and kinds only.
- `supply-chain` drill covering normalisation, duplicate names, typosquat
  detection, missing metadata, unowned entries, truncation and installed scan.
- Compatibility re-export for `strelton.supply_chain`.

## [0.4.8] - 2026-12-13

### Added

- Vector-store spans and call summaries for pgvector, Qdrant, Weaviate,
  Pinecone, Chroma and FAISS. Records store, operation, duration, result count,
  status and error type only; no vectors, ids or query content.
- `instrument_vector_call` decorator and `vector_store_span` context manager,
  with synchronous and asynchronous support.
- ML runtime facts for PyTorch, TensorFlow and JAX without importing them.
  Records device count, CUDA availability, compilation and recompilation
  counts, DataLoader workers and starvation, OOM counts and last memory summary.
- `vector-stores` and `ml-runtime` drills.
- Compatibility re-exports for `strelton.vector_stores` and
  `strelton.ml_runtime`.

## [0.4.7] - 2026-12-13

### Added

- Prompt-injection and jailbreak signal counts without prompt content. Signals
  cover instruction override, system-prompt requests, role escape, jailbreak,
  tool abuse and encoded payloads.
- Evaluation hooks that link user feedback labels and optional scores to call
  ids, with bounded retention and label summaries.
- Model resilience counters for attempts, retries, rate limits, errors,
  timeouts, fallback paths, average latency and maximum retry delay.
- `ai-signals` drill covering signal counts, content-free events, evaluation
  linking, bounded retention, resilience summaries and invalid inputs.
- Compatibility re-exports for `strelton.prompt_signals`,
  `strelton.evaluations` and `strelton.model_resilience`.

## [0.4.6] - 2026-12-13

### Added

- Cost per endpoint arithmetic from CPU milliseconds and an explicit price per
  CPU hour.
- `EndpointCostTable` merges requests by templated endpoint, bounds cardinality
  and collapses the smallest endpoint into `other` when the table is full.
- `normalise_endpoint` removes query strings and fragments and replaces UUIDs,
  long hexadecimal values and numeric path segments with stable placeholders.
- `calculate_endpoint_cost` and `endpoint_cost_event` return CPU hours, cost,
  cost per thousand requests and stated assumptions.
- `endpoint-cost` drill covering known CPU and price inputs, endpoint merging,
  cardinality collapse, sanitisation, request accounting, event shape and reset.
- Compatibility re-export for `strelton.endpoint_cost`.

## [0.4.5] - 2026-12-13

### Added

- Tuning playbooks with a typed action allowlist, value bounds, canary plans,
  headroom refusal and named approvals.
- `TuningPlaybook` proposals move through proposed, approved, applied, verified,
  inconclusive or undone states.
- Receipts record proposal, approval, apply, verification and undo steps.
- Verification reuses the existing guard-metric method and automatically undoes
  regressed or refused changes.
- Optional host-agent notifications carry proposal names, action kinds, phases,
  canary percent and receipt counts. Notification failures do not fail the
  playbook.
- `playbooks` drill covering approval enforcement, headroom refusal, canary
  ceilings, improved, regressed and inconclusive verdicts, receipts and undo.
- Compatibility re-export for `strelton.playbooks`.

## [0.4.4] - 2026-12-13

### Added

- Continuous profiling windows with a bounded ring of recent summaries.
- `ContinuousProfile` aggregates stack samples per window, caps unique stacks,
  counts dropped samples and keeps only the configured number of windows.
- `ContinuousProfiler` connects `SamplingProfiler` samples to the window
  aggregator through an optional observer.
- `continuous_profile_event` emits window counts and top stacks without source
  text or local values.
- `continuous-profile` drill covering window rotation, retention, drops,
  summaries, reset and sampler wiring.
- Compatibility re-export for `strelton.continuous_profile`.

## [0.4.3] - 2026-12-13

### Added

- Notebook environment detection for Jupyter, Papermill, Databricks, SageMaker,
  Vertex AI, Azure ML, Kaggle and Colab, using environment keys and imported
  modules.
- `notebook_job_event` with cell and execution counts, duration and status.
  Notebook metadata drops source, code, input, output, stdout and stderr keys.
- Strict notebook privacy defaults: source, outputs and locals stay off and
  consent defaults to strict.
- Batch runtime detection for Spark, Ray, Dask, Flink and Beam.
- `batch_job_event` and `BatchJobMetrics` with task, stage, partition, record,
  failure and duration counts. Payload, dataset and schema metadata are
  dropped.
- `batch` and `notebooks` drills, plus compatibility re-exports for
  `strelton.batch` and `strelton.notebooks`.

## [0.4.2] - 2026-12-13

### Added

- Model serving detection for vLLM, Triton, TorchServe, BentoML, Ray Serve and
  Hugging Face TGI. Detection uses environment keys and imported modules and
  records only the matched key or module names.
- `ModelServingHealth` for queue depth, batch size, tokens per second, time to
  first token, GPU memory, request and error totals, with negative and
  non-finite values dropped.
- `instrument_model_serving` for serving call spans, status, duration and
  caller-supplied numeric metrics.
- GPU health collection for NVML-style devices: utilisation, memory,
  temperature, power, ECC errors, throttle reasons and process attribution.
  The NVML provider is optional and loaded only when collection runs.
- `gpu_health` and `model_serving` drills, including provider injection for
  hosts without a GPU.
- Compatibility re-exports for `strelton.gpu_health` and
  `strelton.model_serving`.

## [0.4.1] - 2026-12-13

### Fixed

- Stack frames now keep parent directories outside the application. Every frame
  carries `filename` and `abs_path`; external frames no longer collapse to a
  bare basename.
- In-app frames keep a path relative to the configured root with parent
  directories intact.
- SDK frames stay outside the application after the move into domain packages;
  `core.stack` resolves the whole `strelton` package root.
- The transport `User-Agent` reads the package version instead of a hard-coded
  string.

## [0.4.0] - 2026-12-13

### Added

- Domain package layout: `core`, `observability`, `runtime`, `integrations`,
  `ai` and `ops`, with generated compatibility re-exports for the original
  top-level module paths.
- Deployment detection for AWS Lambda, Azure Functions, Vercel, Netlify, Modal,
  Cloud Run, Fly, Railway, Render, Heroku, Kubernetes, GitHub Actions and
  Docker, including flush policy and frozen-application detection.
- Five-field cron parsing and timer events for uninstrumented jobs reported by
  the host agent.
- Data app decorators for Streamlit, Gradio, Dash, Panel, NiceGUI, Reflex and
  Shiny.

### Changed

- Runtime modules are grouped by domain. New code belongs in the matching
  domain package; compatibility shims contain no logic.

### Fixed

- Compatibility shims preserve lazy loading, including `strelton.transport`
  after `strelton.Transport` is accessed.
- Private-name drills import from domain packages instead of shim internals.

## [0.3.0] - 2026-12-13

### Added

- Tail-based error sampling, GraphQL operation spans and gRPC client and server
  spans.
- AI provider instrumentation, agent, tool, retriever and chain spans, token and
  cost budgets, and model serving prerequisites.
- Airflow, Dagster, Prefect, Luigi, Kedro, Snakemake and dbt adapters.
- MCP client and server instrumentation, Azure Functions wrapper, Scrapy
  callbacks and data app spans.
- Security signals, database advisor, concurrency advisor and the verification
  method with guard metrics, approvals and undo.
- Typed attachments, bounded stdout and stderr capture, streaming and websocket
  spans, service-level objectives, worker health, disk usage and health alarms.
- Feature flag providers and flag-change breadcrumbs.
- OpenTelemetry bridge, remote feature flag provider, signed remote
  configuration and dynamic sampling.
- Unix socket host-agent transport, source bundles, dependency audit,
  cold-start analysis and local inspector tabs.

## [0.1.0] - 2026-12-13

### Added

- Initial workspace, `strelton` distribution, conformance gate and drill kit.
- Public facade with lazy imports, typed configuration, connection strings,
  scopes, process model detection and transport.
- Exception hooks, stack capture, safe value sanitisation, breadcrumbs, release
  and environment detection.
- Redaction and consent policy.
- Tracing, structured logs, metrics, WSGI and ASGI wrappers and framework
  adapters.
- Database, queue, scheduler and Celery integrations.
- Job check-ins, crash files, sessions, runtime health, profiling and the
  performance loop.
- Doctor checks, explain, inventory, wizard and CLI commands.
- Evidence store, scorecard and trusted publishing configuration.

[0.5.6]: https://github.com/strelton/py/releases/tag/v0.5.6
[0.5.5]: https://github.com/strelton/py/releases/tag/v0.5.5
[0.5.4]: https://github.com/strelton/py/releases/tag/v0.5.4
[0.5.3]: https://github.com/strelton/py/releases/tag/v0.5.3
[0.5.2]: https://github.com/strelton/py/releases/tag/v0.5.2
[0.5.1]: https://github.com/strelton/py/releases/tag/v0.5.1
[0.5.0]: https://github.com/strelton/py/releases/tag/v0.5.0
[0.4.9]: https://github.com/strelton/py/releases/tag/v0.4.9
[0.4.8]: https://github.com/strelton/py/releases/tag/v0.4.8
[0.4.7]: https://github.com/strelton/py/releases/tag/v0.4.7
[0.4.6]: https://github.com/strelton/py/releases/tag/v0.4.6
[0.4.5]: https://github.com/strelton/py/releases/tag/v0.4.5
[0.4.4]: https://github.com/strelton/py/releases/tag/v0.4.4
[0.4.3]: https://github.com/strelton/py/releases/tag/v0.4.3
[0.4.2]: https://github.com/strelton/py/releases/tag/v0.4.2
[0.4.1]: https://github.com/strelton/py/releases/tag/v0.4.1
[0.4.0]: https://github.com/strelton/py/releases/tag/v0.4.0
[0.3.0]: https://github.com/strelton/py/releases/tag/v0.3.0
[0.1.0]: https://github.com/strelton/py/releases/tag/v0.1.0

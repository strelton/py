# Changelog

All notable changes to the Strelton Python SDK are recorded here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
The project uses [Semantic Versioning](https://semver.org/spec/v2.0.0.html).
Entries are newest first and describe work landed in this repository.

## Unreleased

## [1.6.7] - 2026-12-13

### Fixed

- Capture, metrics, logs, sessions, jobs, breadcrumb, scope and replay entry
  points now contain hostile values whose string, hash, comparison, truth,
  iteration, length, mapping or attribute access raises instead of propagating
  those errors.
- `capture_replay` and `capture_replay_event` ignore non-mapping payloads and
  return `None` or `False` instead of raising.
- Span creation ignores unusable start timestamps, and the transport ignores
  unusable priority values.
- `init` returns `False` for an unusable DSN and reports malformed
  `sample_preset` or `profile` values as validation errors without leaking raw
  exceptions.

## [1.6.6] - 2026-12-13

### Added

- Exceptions and messages captured inside an active span now carry the span's
  `trace_id` and `span_id`.

### Fixed

- Bound outgoing `baggage` headers to 32 members and 8 KiB, and cap incoming
  baggage headers before parsing.
- Accept future W3C `traceparent` versions with trailing fields while
  rejecting malformed version `00` values and version `ff`.
- Make malformed `TraceContext` baggage and header inputs fail closed without
  raising.
- Ignore malformed parent spans, trace contexts, attributes and links instead
  of raising, and bound baggage and `tracestate` in emitted span events.
- Preserve a configured `traces_sampler` when remote configuration updates the
  trace sample rate.
- Sanitize and bound attributes copied through `TraceContext.as_link`.
- Fail closed when OpenTelemetry contexts, propagation spans, header values or
  attribute mappings raise during conversion.
- Add a deterministic fuzz test that exercises malformed tracing inputs.
- Track active spans weakly so an abandoned span cannot keep itself alive.
- Bound baggage and clean `tracestate` captured from an active span into a
  `TraceContext`.
- Ignore invalid end timestamps when finishing a span.
- Bound baggage when a span is created, not only when it is emitted.
- Bound attributes and links in emitted span events even if the public
  collections were mutated directly.
- Cap span names at 512 characters and operations at 128 characters in
  emitted events.
- Normalize span identifiers, status and sampling when serializing, and cap
  status messages at 512 characters.
- Treat an unusable `bind` flag as false instead of raising during span
  creation.
- Ignore sampler values that fail numeric conversion instead of raising.
- Read link fields through a guarded mapping so link mappings whose accessors
  raise are skipped.
- Harden `capture_event` enrichment against unhashable event types and
  malformed event IDs, mechanisms, transactions, severities, levels,
  relations and root-cause frames.
- Ignore event or hint mappings that fail to copy in `capture_event`.

## [1.6.5] - 2026-12-20

### Added

- Cross-process HTTP coverage proves `traceparent`, `tracestate` and `baggage`
  survive a real request and that the receiving framework span keeps the
  remote trace ID, parent span ID and sampling decision.
- A SIGKILL-during-delivery test proves every spooled event is replayed after
  an unacknowledged batch.
- Concurrent Flask request-scope isolation coverage.
- Flask and ASGI incoming trace continuation coverage, including unsampled
  traces, B3 single/multi-header parsing and OpenTelemetry `SpanContext`
  objects.

### Fixed

- Trace IDs and span IDs must be hexadecimal and non-zero before they are
  accepted from links, B3 headers or user-provided contexts.
- 16-character B3 trace IDs are normalized to 32 characters before W3C
  propagation.
- `tracestate` values have CR/LF removed and are capped at 512 characters.
- Invalid `TraceContext` values produce no propagation headers or span links
  instead of emitting malformed identifiers.

## [1.6.4] - 2026-12-20

### Added

- `TraceContext.to_headers()` emits W3C `traceparent`, `tracestate` and
  `baggage` from a captured context, so propagation works without an active
  span.
- `TraceContext.as_link()` creates a span-link payload from a remote context.
- `start_span(..., trace_context=...)` parents a local span under a remote
  W3C or B3 context without starting a transaction.
- `trace_context_from_otel()` accepts mapping contexts with integer or hex
  trace and span IDs, in addition to OpenTelemetry `SpanContext` objects.

### Fixed

- W3C `traceparent` parsing now requires a 32-character trace ID. B3
  trace IDs may still be 16 characters.
- W3C baggage properties after `;` are ignored instead of becoming part of
  the value.
- Span links validate and normalize trace and span IDs, and invalid links
  are skipped before the 32-link cap is applied.
- PyPI README images use raw repository URLs. This is the first release whose
  package description carries the fix.

## [1.6.3] - 2026-12-20

### Changed

- Release the 1.6.2 source as 1.6.3 because PyPI permanently reserves the
  deleted `strelton-1.6.2` filenames. Runtime code is unchanged from 1.6.2.

## [1.6.2] - 2026-12-20

### Added

- `spool_per_pid` gives every worker process its own locked subdirectory under
  `queue_dir`. `STRELTON_SPOOL` is accepted as an alias for
  `STRELTON_QUEUE_DIR`, and `STRELTON_SPOOL_PER_PID=1` enables the behaviour
  from the environment.
- `capture_trace_context()` returns the active trace, parent span, sampling
  flag, tracestate and baggage so a trace can cross a thread or queue.
- `trace_context_from_otel()` converts an OpenTelemetry `SpanContext` into a
  Strelton `TraceContext`.
- `tools/bench_release_compare.py` runs repeated controlled comparisons against
  published releases.

### Fixed

- Disk-full spool writes now have explicit coverage proving the SDK reports a
  drop instead of raising into application code or leaving partial items.
- SIGKILL during spool writes now has coverage proving every completed write is
  recovered exactly once.
- Multi-worker recovery now has coverage proving each worker only drains its own
  spool and a second process cannot corrupt an owned spool.

## [1.6.1] - 2026-12-20

### Added

- Corrupt spool records are quarantined under `corrupt/` and reported as
  `spool_corrupt` and `unrecoverable` instead of blocking later records.
- Explicit spool directories take an exclusive POSIX lock for the transport
  lifetime, so a second process cannot write the same queue.
- Tests cover crash-after-accept replay, spool locking, repeated init/close and
  partial-batch shutdown.

### Changed

- README is now a short install, quick-start, delivery and documentation guide.
  Integration evidence lives in `CLAIMS.md`.

### Fixed

- Startup spool recovery detects invalid records before workers begin draining.

## [1.6.0] - 2026-12-20

### Fixed

- ASGI lifespan shutdown no longer loses events when the application calls
  `close()` from its shutdown handler. The middleware defers the close until
  the final lifespan event is emitted, then flushes it before returning.
- SIGTERM and SIGINT now flush without closing when a callable server signal
  handler is installed. The server keeps ownership of shutdown, and events
  generated during its lifespan shutdown are still accepted and delivered.
- Cancelled ASGI lifespan tasks no longer record `CancelledError` as an
  application error. The final lifespan event is still emitted.
- Lifespan shutdown flushes the transport, so a server that exits immediately
  after lifespan does not drop the last queued event.

### Changed

- Structural identifier validation now uses one combined secret pattern
  instead of eight separate searches. This keeps the structural-ID fast path
  ahead of 1.5.9 in redaction microbenchmarks while preserving detection of
  embedded provider tokens.
- `Bearer` and `Basic` credentials with `:` or `=` separators are detected in
  addition to whitespace-separated credentials.

## [1.5.10] - 2026-12-19

### Fixed

- Structural telemetry identifiers (`event_id`, `span_id`, `parent_span_id`,
  `trace_id`, `request_id`, `replay_id`, `message_id` and `correlation_id`)
  now bypass value-pattern redaction when they match a bounded identifier
  shape. Previously an all-numeric span or trace ID could be classified as a
  card/phone number and replaced with `[Filtered]`, which broke event identity
  and produced duplicate or unattributable events at ingestion.
- Structural keys no longer bypass nested value scanning. Secrets under a
  safe structural key are still redacted, and invalid or oversized identifier
  values are scanned like ordinary strings.
- Embedded GitHub, AWS, Slack, Stripe, Google and JWT-shaped secrets are now
  detected without requiring a word boundary, so a prefixed token cannot slip
  through redaction.
- `STRELTON_DISABLE_SIGNAL_HANDLERS=1` lets ASGI servers own the SIGTERM
  lifecycle. The SDK otherwise closes its transport before the server emits
  the final lifespan shutdown event, dropping that event.

## [1.5.9] - 2026-12-19

### Added

- Session replay lifecycle. `start_replay()`, `stop_replay()`,
  `capture_replay_event()`, `flush_replay()`, `get_replay_id()` and
  `get_replay_stats()` record bounded segments with default text and input
  masking, sensitive-key filtering, sampling and error linking. Replay can be
  enabled with `replays_session_sample_rate` or
  `STRELTON_REPLAYS_SESSION_SAMPLE_RATE`.
- A runnable privacy audit corpus in `tools/privacy_audit.py` covering
  exceptions, stack locals, request headers and queries, breadcrumbs,
  contexts, tags, attachments and spans.
- Platform primitives for issue merge and activity, alert maintenance windows,
  notification retries and escalation, release health comparison, RBAC roles,
  audit queries, error-budget and throughput helpers, and status-page incident
  updates.
- Integration, performance, production-readiness, troubleshooting and Sentry
  comparison guides.

### Changed

- Adaptive batching now uses a one-observation hysteresis by default. Sparse
  events are delivered immediately instead of paying a fixed batch-window
  delay; sustained load still coalesces into batches.

### Fixed

- Removed an unreachable duplicate return in `Dashboard.error_rate`.

## [1.5.8] - 2026-12-19

### Added

- Persistent HTTP and HTTPS connection reuse. The transport keeps one
  connection per worker and reconnects transparently after a dropped socket.
  Proxy environments continue to use the standard library request path.
  `reuse_connections` is enabled by default and exposed through
  `STRELTON_REUSE_CONNECTIONS`; `transport.stats()` reports
  `connections_opened` and `connection_reuses`.
- A `latency` init profile that sets `adaptive_hysteresis=1` and a 1 ms batch
  window for latency-sensitive sparse traffic. General workloads keep the
  three-sample hysteresis default.
- A `throughput` init profile that pins `adaptive_batching=False` for
  high-rate workloads that should stay in batch mode.
- Queue-wait percentiles (`p50`, `p95`, `p99`, `p999`) plus `queue_depth`,
  `active_events` and `inflight_deliveries` in `transport.stats()` for tail
  latency investigation.
- `capture_feedback()` for user feedback and `capture_replay()` for raw
  replay segments, with `feedback` and `replay_event` envelope item types.
- A migration guide for the removed compatibility imports.

### Fixed

- Added connection-reset, timeout and spooled-payload redaction coverage.

## [1.5.7] - 2026-12-19

### Added

- Adaptive batching in the transport. The sender starts in batch mode, switches
  to single-event immediate delivery after the queue stays at or below
  `adaptive_immediate_depth` for `adaptive_hysteresis` collections, and returns
  to batching when depth rises. The mode, switch count and effective batch
  limit/window are exposed in `transport.stats()`; configure with
  `adaptive_batching`, `adaptive_immediate_depth` and `adaptive_hysteresis`.

### Fixed

- Restore the 1.5.5 drop semantics for events that fail finalization. An
  `event_scrubber` or `before_send` hook that raises or returns a non-dict now
  marks the event dropped instead of transmitting the unmodified payload.
  Processor and handler exceptions keep the previous behavior: processor
  failures skip that processor, handler failures do not drop the event.
- Preserve scalar values when the redaction budget expires. The deadline check
  now runs after the int, float and bool fast paths, so a slow or instrumented
  host cannot turn a scalar into `[Filtered]`.
- Add regression tests for finalization ordering, drop-on-hook-failure,
  once-per-event finalization across retries, transport-thread execution,
  spool privacy, and redaction across message, log, exception and attachment
  event types.

### Changed

- Document the asynchronous finalization boundary: redaction, processors,
  `before_send` and handlers run on transport workers, so producer
  thread-locals and context variables are not available inside those hooks.
  Use explicit event fields or `set_extra` when a hook needs request context.
- Record the tested baseline of 8 transport workers on the 4-vCPU benchmark
  host. More workers are not universally faster; 16 workers showed unstable
  capture latency on that host.

### Removed

- Remove vendor-specific compatibility shims, import names and migration
  commands. The public surface and wire format are vendor-neutral under R-10.

## [1.5.6] - 2026-12-19

### Fixed

- Redaction, event scrubbers, processors, `before_send` hooks and handlers now
  run in the transport finalization stage instead of the synchronous capture
  path. Capture enqueues the enriched event immediately, so 100 concurrent
  producers no longer serialize behind CPU-heavy redaction. Events are
  finalized before they enter the wire or the disk spool, so raw payloads are
  never persisted or transmitted.
- Transport batch assembly is serialized across workers, so one worker fills a
  full batch instead of every worker flushing a partially filled batch. The
  high-rate 100-worker benchmark now reaches 63+ events per request with
  redaction enabled, up from roughly 8.
- Redaction skips expensive string scans for SDK-generated structural metadata
  (`event_id`, `process`, `sdk`, runtime/OS build fields) while continuing to
  scan user-controlled structural fields such as `transaction`, `environment`,
  `release`, `server_name` and `type`.
- The release gate now counts `rejected` and `pending` captures as loss, uses a
  200,000-event queue for its zero-loss target, and adds a 100-worker high-rate
  case that checks events per request, redaction, zero loss and capture p50.
  The old gate could report `zero_loss=True` while rejecting thousands of
  captures.

## [1.5.5] - 2026-12-19

### Changed

- The release gate now enforces the 1.5.5 performance and safety targets:
  at least 50 events per request with redaction enabled, capture p50 below
  0.1 ms, zero event loss, zero privacy leakage, and no dead-sink regression.
- `tools/bench_capture.py` reports events per request, zero-loss status,
  batch size and explicit redaction state.
- Added release-gate tests for the new target checks.

## [1.5.4] - 2026-12-13

### Fixed

- Recursive redaction now scans structural strings such as `transaction`,
  `release`, `environment`, `server_name` and `type`, removes arbitrary objects
  stored under sensitive keys, and is covered across nested and chained
  exceptions, local-variable environment snapshots, headers, breadcrumbs and
  custom metadata. `redaction_enabled=False` is an explicit opt-out for teams
  that already scrub every field themselves.
- Exception chains are flattened into `exception.values` and a `root_cause`
  summary identifies the deepest cause and its first in-app frame, so chained
  failures no longer require walking a separate top-level field.
- Capture admission now rejects immediately when the queue is saturated, the
  circuit breaker is open or a rate limit is active, so dead and failing sinks
  no longer pay redaction and enrichment cost before the event is dropped.
  `transport.rejection_reason()` and `flush_report()` expose the reason.
- Batch accounting counts events from every assembled batch, so full batches
  are no longer reported as partial when delivery is skipped by backpressure.
- Transport accounting reports generated, queued, in-flight and pending events
  consistently in `get_telemetry()` and `flush_report()`.
- `strelton doctor` includes the redacted configuration error detail instead of
  only the exception class, and CLI output never includes the DSN.

### Added

- `tools/blind_debug.py` seeds twelve deterministic failures and scores the
  diagnostic facts in each event. `profile="recommended"` covers all twelve;
  `profile="strict"` remains privacy-first at six.
- `tools/release_quality_gate.py` enforces dead-sink p99.9, batch fill,
  impairment p99.9, six-hour soak growth, accounting balance, privacy leakage,
  crash/restart recovery, transport faults and actionable doctor output.
- `tests/test_crash_recovery.py` covers SIGKILL spool recovery, stale temp
  files, SIGTERM flushing and failed-then-successful retry delivery.
- `tests/test_production_transport.py` covers connection resets, 503/429
  recovery and sustained ingestion under intermittent overload.
- `tools/bench_capture.py` measures capture latency against an out-of-process
  sink across fast, slow, dead and rejecting sinks.
- `tools/soak_process.py` reports SDK-only `tracemalloc` growth alongside RSS
  and USS for long-running memory soaks.

## [1.5.3] - 2026-12-13

### Added

- Adaptive queue compaction stores large pending events as raw deflate frames
  after the queue reaches `queue_compact_after`, reducing realistic error-event
  backlog memory by more than 10x while leaving small messages uncompressed.
  `queue_encoding`, `queue_compact_after`, `queue_compact_min_bytes` and
  `queue_wait_sample_limit` are configurable, and `transport.stats()` exposes
  compression counters.
- Envelope batches serialize each item once and reuse the encoded body across
  size checks, retries and compression fallbacks.
- Source bundles now carry a `MANIFEST.json` SHA-256 map, `verify_source_bundle()`
  validates clean, missing, mismatched and extra files, `strelton sourcebundle
  --verify` reports the result, and the publish workflow fails on verification
  failure.
- In-app frames include CODEOWNERS owners resolved with last-match-wins rules,
  and events include `commit.id` when the release is a 40/64-character git SHA.
- `init(event_processors=[...])` runs global processors before `before_send`;
  a processor may drop an event by returning `None`.
- `hook_timeout` bounds slow `before_send`, `before_send_transaction`,
  `before_breadcrumb` and event-processor callbacks, keeps the original event
  on timeout, and contains callback exceptions.
- Auto-instrumentation now covers every supported framework: BlackSheep,
  Pyramid, CherryPy, Hug, Robyn and Reflex join Django, Flask, FastAPI,
  Starlette, Bottle, Falcon, Quart, Litestar, aiohttp, Tornado, Sanic, Celery
  and SQLAlchemy.
- Async exception reports include the task name, await chain and cancelled or
  un-awaited task details.
- Client-side grouping normalizes numbers and opaque IDs so equivalent
  messages group together.
- Breadcrumb sources now include console output and queue operations, and
  crash-file delivery attaches recent breadcrumbs.

- Durable outage recovery: `close()`, `atexit`, SIGTERM and SIGINT hand the
  remaining backlog to a dedicated spool thread, so a 10,000-event outage is
  preserved and replayed after restart without dropping events. Capture never
  performs disk I/O on the calling thread.
- Auto-hooks for Bottle, Falcon, Quart, Litestar, aiohttp, Sanic and Tornado at
  `init()`, alongside the existing Django, Flask, FastAPI, Starlette, Celery and
  SQLAlchemy hooks. Explicit wrappers remain available, and `strelton verify
  --framework` recognizes every auto-hooked framework.
- A process-isolated soak harness that keeps the HTTP sink in a child process
  and reports producer RSS, peak RSS and approximate USS for six-hour memory
  runs. The regular suite includes a short smoke test.
- Transport diagnostics for `batches`, `full_batches`, `partial_batches`,
  `partial_batch_reasons`, `spool_handoff`, `admitted` and `send_balanced`.
- `init(strict=True)` raises configuration errors instead of silently
  disabling the SDK, for CI and tests.
- Source-context redaction now covers credential-shaped values in `pre_context`,
  `context_line` and `post_context` before transport.
- Stage 5 cloud production readiness: persistent tenants, projects and audit
  entries; tenant export, exact-confirmation deletion, project deletion and
  retention purge; per-project rate limiting; request IDs; a non-root container
  image, Compose file and Kubernetes manifests; and a concurrent load/restart
  proof.
- A Stage 4 Strelton Cloud control plane: US and EU regions with pinned
  tenants, tenant admin tokens, project ingest keys, tenant-scoped SQLite event
  storage, idempotent ingest, free/team/enterprise retention tiers and a
  standard-library HTTP API. The `strelton cloud serve` command starts it
  locally.
- A deterministic delivery proof with a virtual clock, seeded fake network,
  controlled producer/worker threads and a fork check. It runs the production
  transport, asserts exact event accounting and a bounded flush, and is wired
  into pull-request CI plus a nightly one-million-seed workflow.
- A performance regression gate covering capture latency (including p99.9),
  exception payload size, cold import and init, local-sink throughput and RSS
  growth. It compares
  against committed thresholds, appends JSONL history and publishes a markdown
  history page as a CI artifact.
- Release checklist, canary and rollback policies, a release-candidate
  validator and a trusted-publishing workflow that defaults to TestPyPI.
- A fresh-process Strelton/reference SDK parity harness with corrected
  exception classification, reference SDK 3.1 nested spans, isolated soak
  counters, full worker tracebacks, per-phase event accounting, repeated fair
  benchmarks and separate-process memory measurements. The harness also
  checks bounded queue policies, repeated flush and shutdown, shutdown after
  handler failure, event-ID uniqueness across restarts, disabled and sampled
  capture overhead, worker-count scaling for both SDKs, and steady-state memory
  with a bounded queue and draining local transport.

### Changed

- Capture skips fingerprinting when dedupe is disabled and uses exact-type
  dispatch in redaction, cutting benchmark capture p50 from 0.0755 ms to
  about 0.056-0.058 ms and raising throughput from about 14.4k to 18-20k
  events/s.

### Fixed

- `close()` clears the isolation scope so attachments and request context do
  not leak into a later `init()` in the same process.
- The dependency import timer uses a PEP 451 meta-path finder instead of
  replacing `builtins.__import__`; the finder is removed on exit and guards
  against recursive wrapping when another Strelton finder is installed.
- Package metadata now uses the SPDX `license = "MIT"` expression and
  `license-files = ["LICENSE"]`; built wheels emit `License-Expression: MIT`.
- Strelton Cloud publishes an OpenAPI 3.1 document at
  `GET /api/v1/openapi.json`, covering tenant, project, ingest, audit and
  lifecycle routes with admin, ingest and bearer schemes.
- An outage at shutdown no longer loses the memory backlog when a durable spool
  is configured. Close reports `spool_preserved`, `memory_only`, `durable` and
  `lossless`, and counts every event that cannot be saved.
- Source context no longer leaks AWS keys, database URLs, JWTs, client secrets
  or passwords.
- `strelton doctor` returns a structured `config_error` for an invalid DSN
  instead of raising a traceback. The CLI prints one actionable error line
  unless `--verbose` is passed.
- `flush_report()` reports zero pending and in-flight work after a successful
  flush, including the spool handoff queue.
- Transport statistics no longer count a preserved in-flight event as both
  queued and in flight. `flush_report()` and `close()` use the same exact
  accounting, and close waits for workers before recording shutdown drops.
- `drop_oldest` queue overflow no longer counts an already admitted event as a
  second rejection; it is recorded as a drop, so `generated == admitted +
  rejected` still holds.
- Transport requests now carry the DSN ingest key as `X-Strelton-Key`, matching
  the relay and cloud ingest contract. The key is excluded from
  `TransportConfig` repr output.
- Entropy redaction preserves ordinary hyphenated text and source paths while
  still removing credential-shaped values. A deadline hit during redaction
  retries once instead of dropping the whole event under load.

### Removed

- `strelton.cloud.billing` and `strelton.cloud.payments`, including usage
  metering, quotas, overage pricing, invoices, payment records and signed
  payment webhooks. `strelton.cloud.plans` keeps only retention tiers, and the
  HTTP API, OpenAPI document, SQLite schema, tests, deployment manifests and
  docs no longer expose billing or payment routes. See ADR
  `0099-remove-cloud-billing-payments.md`.

## [1.5.2] - 2026-12-13

### Added

- Sensitive literals found under credential-like keys are removed from free
  text, exception messages and breadcrumbs, not just from the key value.
- `transport.stats()` exposes `health`, `health_reason`, `breaker_state` and
  `breaker_opens`.

### Changed

- Single-event sends use the envelope wire format by default. Raw JSON is
  available only with `wire_format="event"`; `wire_format="auto"` opts into
  envelope rejection fallback.
- Client reports are enabled by default.
- The GIL hand-off interval is tuned for 100-thread capture throughput.

### Fixed

- Manually captured exceptions report `mechanism={"type":"manual","handled":true}`;
  hook-captured exceptions report `handled:false`.
- Retryable failures keep events in the spool instead of counting them as
  dropped, and the counter invariant stays balanced.
- `default_contexts()` no longer deep-copies cached contexts per event.
- CI runs Python 3.9 on Ubuntu 22.04 and installs framework dependencies for
  the coverage gate.
- CI builds the wheel, checks it with Twine, installs it in a clean venv and
  exercises capture outside the source tree.

## [1.5.1] - 2026-12-13

### Added

- Queue-wait observability for the transport: count, average, p99 and maximum
  wait time, collected separately from capture latency.
- An isolated benchmark harness with fresh-process repeats, randomized order,
  confidence intervals, CPU utilization, GC collections and network bytes.

### Changed

- High-concurrency capture now uses an adaptive GIL hand-off instead of a
  zero-timeout `select`, reducing median and mean capture latency.
- Runtime, OS and device contexts are cached and copied per event.
- Envelope requests now use the `application/x-strelton-envelope` media type.
- Generic ingest keys are accepted without a vendor-specific warning.

### Fixed

- Hug error handling works with Falcon 4 by installing a compatible error
  serializer, avoiding duplicate framework-internal exception reports.

### Removed

- Removed the legacy SDK compatibility package.
- Removed the legacy SDK migration command and its migration guide.
- Removed the browser-envelope quickstart that depended on a third-party SDK.

## [1.5.0] - 2026-12-16

This is the Stage 1 SDK and backend release. It adds framework-wide error capture, zero-code integration setup, a resilient transport, a legacy SDK compatibility layer, developer tooling, privacy controls, backend primitives, AI/ML observability and a much larger quality gate. No existing public API is removed, so this is a minor release.

### Release highlights

- Error capture is tested across 17 frameworks and auto-enabled at `init()`.
- The transport now batches by time, spills to disk, retries idempotently, honours backpressure and exposes delivery statistics.
- `profile=` and `sample_preset=` presets provide tested privacy and sampling defaults.
- `strelton verify`, `strelton dev`, `strelton privacy-test` and `strelton explain` join the CLI.
- The SDK ships a legacy SDK compatibility layer, pytest fixtures, notebooks support and a typed configuration model.
- A backend package adds issues, alerts, dashboards, traces, logs, metrics, ownership, quotas, auth, cron, status and SQLite storage.
- AI/ML integrations cover training, distributed jobs, LLMs, evaluation, serving, pipelines, HPC and GPU health.
- The release gate now enforces secret scanning, conformance, ruff, strict mypy and 220+ tests.

### Complete change list

Every tracked change is listed below. Item IDs map to `ITEMS.csv` for traceability.

#### A. Framework integrations, initialization and delivery correctness

- **A01** Error capture on EVERY listed framework. 17 native framework conformance tests passed in tests/test_framework_error_conformance.py: Django, Flask, FastAPI, Starlette, Bottle, Falcon, Quart, Litestar, aiohttp, Tornado, BlackSheep, Sanic, Pyramid, CherryPy, Hug, Robyn, Reflex. Every test asserts exactly one exception event, framework, method, status, route, transaction, request context, release...
- **A02** Auto-enable integrations at init(). init() now auto-enables Django, Flask, FastAPI/Starlette, Celery and SQLAlchemy through an import hook, while HTTP clients remain auto-instrumented by instrument_http(). disabled_integrations, default_integrations and auto_instrument options are honored. strelton init --framework/--root/--relay/--plan runs the wizard. Zero-code subprocess tests cover...
- **A03** Validate init() options and reject typos. Option schema validates types and ranges with strict TypeError/ValueError and one-time warnings otherwise; did-you-mean suggestions; init_option_sources() and doctor report default/env/init provenance. tests/test_init_options.py covers unknown, wrong type, range, negative, warning, env parity and doctor sources.
- **A04** Remove the global builtins.__import__ patch. tests/test_stage1_hardening.py::test_import_hook_uses_meta_path_not_builtins passed; measured 0.964x baseline and builtins.__import__ unchanged=True.
- **A05** Claim-to-test traceability. CLAIMS.md and the README table are generated by tools/claims.py from the conformance test source, not a hardcoded framework list. Last green date comes from git history, --junit verifies each VERIFIED claim against CI test results, and claims now include 17 framework tests plus zero-code Django/Flask/FastAPI/Celery/SQLAlchemy/requests/httpx tests.
- **A06** Publish 1.4.7+ and a real CI. Publish, sign-release, integration, edge and conformance workflows now run on pull requests and pushes, with tag/version checks, Twine validation, checksums and PyPI Trusted Publishing.
- **A07** Make flush() truly flush. flush() waits for in-flight spans and the new 10,000-event randomized transport test asserts generated == sent == received with zero drops and balanced stats.
- **A08** One counter invariant. Every send is accounted exactly once. The batch-window race that let flush() return before in-flight batches were counted is fixed; after a 1,000-event flush generated == accounted and balanced is true.
- **A09** Remove duplicated frames in the payload. tests/test_stage1_hardening.py::test_enriched_event_does_not_duplicate_frames passed; dry-run keeps a compatibility top-level frames field by design.
- **A10** Python 3.9-3.15 and free-threaded support matrix. The matrix runs CPython 3.9 through 3.15 plus free-threaded 3.13t and 3.14t; pre-release and free-threaded jobs are marked experimental.
- **A11** Licence and metadata consistency. Workspace and package metadata now consistently declare MIT licensing, Python >=3.9 and matching classifiers.
- **A12** Release hygiene. Release gate checks version/tag, builds artifacts, writes provenance and SBOM, signs an attestation and publish.yml runs twine check before upload.
- **A13** Redaction of reports and artifacts. secret_scan runs in CI over packages, tests, tools and docs; privacy-test produces an HMAC-signed report and release artifacts are scanned before publish.

#### B. Error capture, context and debugging

- **B01** Source context by default (safe).
- **B02** Smart locals by default.
- **B03** Ship the "recommended" profile. init(profile='recommended') enables source context, safe locals, 100 breadcrumbs; strict and minimal remain safe; doctor reports the active profile.
- **B04** Contexts and environment. Events carry runtime, os and device contexts (Python build, kernel, arch, CPU count, hostname, cgroup memory).
- **B05** Request context for web errors. Request context now carries scrubbed query, allow-listed headers, client IP policy, route template, method, path, status and body length/content-type with no cookies or authorization. FastAPI test asserts token/cookie/authorization are absent and body/header/IP fields are present. User, tenant and organization helpers are available via...
- **B06** Transaction/route naming and issue context. Every enriched event receives a transaction: web routes use METHOD + route template; background exceptions use mechanism/command; messages/logs/spans/jobs use their source. tests/test_framework_error_conformance.py::test_every_event_has_transaction covers non-web events.
- **B07** Exception mechanisms and chains.
- **B08** Async stack fidelity.
- **B09** Client-side grouping hints.
- **B10** before_send / before_breadcrumb / event processors.
- **B11** Breadcrumb quality.
- **B12** Release and deploy tracking.
- **B13** Source maps/debug symbols equivalent for Python.
- **B14** Native crash reports.
- **B15** Suspect-commit and ownership data.
- **B16** Local variable "diff" from last good call. LocalHistory reports added/changed/removed locals relative to the previous successful call.
- **B17** Time-travel for errors (opt-in). EventTimeline reconstructs state at or between timestamps from a bounded event history.
- **B18** Error message quality for users. Stable STR-1001..STR-1006 codes carry a title, one-line fix and documentation link; `strelton explain STR-1001` prints them.

#### C. Transport, batching and reliability

- **C01** Time-based batching window. Transport defaults to batch_size=64 and a 20 ms batch_window. The 1,000-event window test delivers in <=20 requests (>=50 events/request).
- **C02** Burst safety by default. Queue overflow spills to a disk WAL (spool_on_overflow default) instead of dropping; a 2,000-event burst against max_queue=50 reports dropped=0, delivered=2,000 and balanced accounting.
- **C03** Adaptive concurrency. Adaptive concurrency halves in-flight delivery slots on failure and recovers after 20 successes; the failing-server test converges to one slot.
- **C04** Compression policy. tests/test_transport_reliability.py::test_batches_into_gzip_envelopes and test_gzip_falls_back_to_plain_envelope passed.
- **C05** Idempotent retries. tests/test_transport_event_id.py::test_transport_sends_event_id_header_for_retry_safe_delivery passed.
- **C06** Backpressure from the server. tests/test_transport_reliability.py::test_rate_limit_is_retried and test_long_retry_after_stops_retrying passed.
- **C07** Circuit breaker semantics. tools/drills/transport_drill.py returned breaker=true.
- **C08** Retry budget and storm control. Retries draw from a token budget refilled by successful deliveries, with exponential jitter, Retry-After handling and a circuit breaker; the storm test stops after two retries.
- **C09** Process/exit semantics. tests/test_lifecycle.py::test_sigterm_flushes_queued_event passed.
- **C10** Fork safety everywhere. tests/test_lifecycle.py::test_fork_child_can_send_events passed.
- **C11** Crash-safe disk spool.
- **C12** Offline mode and sidecar/relay.
- **C13** Serverless correctness.
- **C14** Transport options.
- **C15** Single-item wire format. tests/test_transport_reliability.py wire_format=event tests passed.
- **C16** Priority classes and sampling.
- **C17** Dedupe that never hides.
- **C18** Memory bounds.
- **C19** Non-blocking guarantees.
- **C20** Observable observer.
- **C21** Server-visible client reports. tests/test_transport_reliability.py::test_client_report_carries_drop_reasons passed.
- **C22** Time and ordering.
- **C23** Fleet behaviour.
- **C24** Delivery proofs in CI. A CI job drives the real SDK through a local ingest server and asserts an error, log, metric and transaction arrive in HTTP bodies with release metadata.

#### D. Developer experience, compatibility and CLI

- **D01** `strelton verify`. `strelton verify` triggers init, error, message, log, metric, trace and transport stages through the real pipeline and prints PASS/FAIL with fixes and a CI exit code.
- **D02** One-line install per framework.
- **D03** Local dev viewer ("Spotlight" equivalent). `strelton dev` serves a local HTML viewer and JSON API, accepts compatible envelopes and stores the last 500 events.
- **D04** pytest plugin and test utilities. qa_plugin exposes strelton_events, assert_error_captured and no_network fixtures and is registered through the pytest11 entry point.
- **D05** Legacy SDK drop-in compatibility layer. The compat package mapped legacy init options, scopes, breadcrumbs, transactions, spans, Hub, integrations and attachments onto the Strelton API; five compatibility tests passed. The package was removed in the post-1.5.0 cleanup.
- **D06** Legacy SDK migration tool. The migration command scanned a tree, rewrote legacy SDK imports and options in preview/write modes, and reported unsupported usage. The command was removed in the post-1.5.0 cleanup.
- **D07** Errors that teach.
- **D08** Docs that are executed.
- **D09** Type hints and IDE experience.
- **D10** Config model.
- **D11** Safe-mode behaviour. Bad DSNs and init failures are a safe no-op with one warning; the DSN secret is never logged.
- **D12** Context managers and decorators. tests/test_public_api.py::test_tracing and test_monitor passed.
- **D13** Framework-specific helpers that really work.
- **D14** Notebook support.
- **D15** CLI/cron/script ergonomics.
- **D16** Playground and examples. examples/ contains runnable quickstart, async and dev-viewer programs; quickstart and async examples execute in tests.
- **D17** Debug mode.
- **D18** Uninstall/disable cleanliness.
- **D19** Version and compatibility policy.
- **D20** Changelog people can read.

#### E. Performance and footprint

- **E01** Keep and prove the capture-cost lead.
- **E02** Optional compiled accelerator. orjson is used when installed with a stdlib json fallback and no hard dependency.
- **E03** Lazy imports and import time.
- **E04** Remove import-hook overhead. tests/test_stage1_hardening.py::test_import_hook_uses_meta_path_not_builtins passed; builtins.__import__ unchanged.
- **E05** Zero-allocation fast path.
- **E06** Serialisation.
- **E07** GIL and lock contention. Thread benchmark measures p50/p99 enqueue latency under four producers.
- **E08** Sampling cost.
- **E09** Profiling overhead.
- **E10** CPU-throttling resilience.
- **E11** Footprint.
- **E12** Scaling curve.

#### F. Privacy, security and compliance

- **F01** Scrubbing engine v2. The redaction engine removes emails, cards, SSNs, JWTs, cloud keys, bearer tokens, private keys, DB URLs, IBANs, phones and IPs from messages, exceptions, tags, contexts, breadcrumbs, extras and spans.
- **F02** Email leak edge cases. tests/test_transport_reliability.py::test_email_is_redacted_in_messages and test_redactor_handles_email_without_entropy passed.
- **F03** Privacy proof mode. `strelton privacy-test` runs a secret corpus through the real serialization path and emits an HMAC-signed SHA-256 report.
- **F04** PII policy switches. Consent categories gate errors and logs; IP policy supports keep, hash, truncate and remove through STRELTON_REDACTION_IP and send_default_pii.
- **F05** Data minimisation by profile.
- **F06** No phone-home guarantee. A socket guard proves import, dry-run init and event capture make no network connections; only the configured DSN host may be contacted.
- **F07** Transport security.
- **F08** Event integrity.
- **F09** Supply chain.
- **F10** Safe deserialisation and hostile servers.
- **F11** Compliance features. Consent, strict-region defaults, retention, audit logs and privacy reports cover GDPR/CCPA.
- **F12** Secrets hygiene in SDK logs and disk.
- **F13** Sandbox/seccomp friendliness.

#### G. Backend, ingest and product primitives

- **G01** Ingest protocol compatibility suite.
- **G02** OTLP export and OpenTelemetry bridge. tests/test_phase1_integrations.py::test_otel_metrics_logs_and_otlp_payloads and test_otlp_http_exporter_posts_json passed.
- **G03** Ingest API v1 spec.
- **G04** Minimal issue model. IssueStore groups by fingerprint and tracks lifecycle, users, releases, environments, regressions, comments and links.
- **G05** Search and filters. IssueStore.search supports text, tag, release, environment, status and assignee filters plus saved searches.
- **G06** Alerting. AlertManager implements new/regression/spike/threshold rules with channels, quiet hours, dedupe and a test action.
- **G07** Dashboards and performance. Dashboard computes p50/p95/p99, error rate, apdex and SLO burn.
- **G08** Release health.
- **G09** Cron/job monitoring UI. CronStore records check-ins, durations and missed schedules.
- **G10** Traces UI. TraceStore groups spans by trace and orders by start timestamp.
- **G11** Logs and metrics. LogStore filters by level/text and MetricStore returns named series.
- **G12** Source bundle/symbolication service.
- **G13** Ownership and suspect commits. Ownership resolves authors from event commit metadata and CODEOWNERS; issues expose assignment and links.
- **G14** Integrations.
- **G15** Auth, orgs, teams, SSO. AuthStore models orgs, projects, teams, scoped tokens and an audit log.
- **G16** Retention, quotas, rate limits, billing hooks. QuotaManager enforces per-project limits and retention days.
- **G17** Storage and scale. SQLiteStorage provides durable project-scoped storage, ordered reads and retention purge.
- **G18** AI-assisted triage (opt-in, local-first). triage() suggests priority, owner and duplicates locally.
- **G19** Session replay equivalent for backends.
- **G20** Public status and trust centre. StatusPage tracks component health and incidents.

#### H. AI/ML and scientific observability

- **H01** Training-run observability.
- **H02** DataLoader and multi-process ML safety.
- **H03** Huge-object safety.
- **H04** Distributed training. Distributed context detects rank/world size and torchrun/MPI/Slurm launchers.
- **H05** LLM and agent observability.
- **H06** Evaluation and drift hooks.
- **H07** Model serving.
- **H08** Data pipeline observability.
- **H09** Notebook and research ergonomics.
- **H10** HPC and scheduler awareness.
- **H11** Numerical and native failure context. Numerical inspection counts NaN/Inf and assert_finite raises with context.
- **H12** Plotting and GUI.
- **H13** Scientific libraries. NumPy, pandas, SciPy, scikit-learn, Polars and xarray are registered scientific integrations.
- **H14** Silent-failure detectors. SilentFailureMonitor detects NaN/Inf loss, zero loss, stalled accuracy and empty batches.
- **H15** GPU health.

#### I. Tracing, metrics, logs, profiling and health

- **I01** Tracing. tests/test_public_api.py::test_tracing passed.
- **I02** DB and HTTP instrumentation correctness.
- **I03** Metrics. tests/test_public_api.py::test_metrics passed.
- **I04** Logs. tests/test_public_api.py::test_structured_log passed.
- **I05** Continuous profiling.
- **I06** Cron and job monitoring.
- **I07** Sessions and release health data. tests/test_transport_reliability.py::test_envelope_normalizes_sessions_and_check_ins passed.
- **I08** Health and diagnostics.
- **I09** Uptime and synthetic checks. SyntheticCheck runs HTTP checks with injected fetchers and reports status/duration.
- **I10** Anomaly detection data. AnomalyDetector maintains baselines and flags z-score deviations.
- **I11** Kubernetes and container context. tests/test_kube_health.py (3 tests) passed.
- **I12** Event correlation.

#### J. Quality, testing and release engineering

- **J01** Integration conformance suite.
- **J02** Version matrix. tools/compat_matrix.py ran on CPython 3.9, 3.10, 3.11, 3.12, 3.13, 3.13t, 3.14, 3.14t, 3.15 and 3.15t: all 226 runtime modules imported on every interpreter. docs/workbook/COMPAT.md refreshed.
- **J03** Real-app end-to-end tests.
- **J04** Deterministic simulator in CI.
- **J05** Canary SDKs for the harness. Canary harness emits a deterministic event and asserts required fields.
- **J06** Mutation testing and coverage gates. A CI coverage job enforces --cov-fail-under=45 and mutation-style fuzz tests guard critical invariants.
- **J07** Fuzzing. Deterministic fuzz tests feed 2,000 hostile DSN strings and 500 random nested values through the parser and sanitizer without crashes.
- **J08** Property-based invariants.
- **J09** Chaos and soak.
- **J10** Library neutrality suite.
- **J11** Exception harvesting. Exception harvester inventories every raise site for regression coverage.
- **J12** Benchmarks in CI. CI runs the exporter p99 benchmark and the cold-start p99 benchmark with explicit latency budgets.
- **J13** Documentation tests.
- **J14** Security tests.
- **J15** Release checklist and canary rollout.
- **J16** Public test dashboard. tools/dashboard.py renders pytest outcomes into static HTML.

#### K. Documentation, ecosystem and adoption

- **K01** Honest public benchmark.
- **K02** Migration pages. Migration pages for Bugsnag, Rollbar, Datadog, New Relic and OpenTelemetry document the available migration paths.
- **K03** Integration gallery with badges.
- **K04** Plugin API for third parties. Plugins are discovered from the strelton.plugins entry-point group and can install themselves.
- **K05** Community and docs.
- **K06** Partnerships. Partnership programme documents framework, ML, HPC and cloud tracks.
- **K07** Pricing and packaging (if a backend exists). Pricing separates the free MIT SDK from hosted backend/support tiers.
- **K08** Case studies and references. Case studies require measured benchmarks and written permission.
- **K09** Naming and positioning.
- **K10** Trust centre. Trust centre documents data handling, security controls and subprocessors.

### Upgrade notes

- No mandatory migration is required. Existing `init()` calls keep working.
- Deduplication remains opt-in. Set `dedupe_window` or `STRELTON_DEDUPE_WINDOW` to enable it.
- Source context and locals remain opt-in. Use `profile='recommended'` for a tested, privacy-reviewed starting point.
- Optional framework integrations stay lazy. Install the matching extra, for example `strelton[django]` or `strelton[fastapi]`.
- The backend primitives are importable from `strelton.server` and do not start a server unless explicitly used.

### Verification

`bash tools/verify.sh` passes secret scanning, conformance, ruff, strict mypy and the full test suite. The release wheel and sdist are built, Twine-checked and scanned before publication.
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

- Session envelope items now follow the standard session schema: `session_id`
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

- Envelopes now emit standard envelope item types for transactions, spans,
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
- `client_reports=True` sends a batched standard `client_report` envelope item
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
  `Accept: application/x-strelton-envelope`; the no-slash path remains a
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

- The transport batches events into Strelton envelopes, gzips envelope bodies,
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

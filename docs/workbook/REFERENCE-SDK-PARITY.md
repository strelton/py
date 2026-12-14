# Reference SDK parity and metrics

This document records the capability review for the reference
error-monitoring SDK and the Strelton 1.2.0 response. It covers what the
reference observes, what it groups and fixes, how its capture pipeline works,
which metrics it exposes, and where Strelton matches or exceeds the surface.

## What the reference observes

| Signal | Reference behaviour | Strelton 1.2.0 |
|---|---|---|
| Errors | Exception type, message, normalized stack, chained causes, mechanism, thread and process context | `capture_exception`, exception groups, notes, chained causes, in-app frames, process identity |
| Messages | Free text with level, tags, contexts and fingerprint | `capture_message`, explicit level, stacktrace option, scope merge |
| Transactions | Spans, operations, status, start/end timestamps, links, baggage | `start_transaction`, `start_span`, `start_timestamp`, links, baggage, W3C propagation |
| Logs | Structured body, severity, template, attributes | `capture_log`, `strelton.logger`, templates, attributes, sampling, policy |
| Metrics | Counter, gauge, distribution, set, units, attributes | `strelton.metrics`, histograms, exemplars, cardinality guard, timers |
| Sessions | Application, request and process sessions with status and errors | `start_session`, `end_session`, request and process helpers, crash markers |
| Profiles | Sampling stacks, thread and frame linkage | `strelton.profiler`, sampling, allocation, async and lock profilers |
| Attachments | Raw or path-backed payloads with metadata | `add_attachment`, scope attachments, SHA-256, optional base64 payload |
| Breadcrumbs | Category, level, type, data, timestamp | Breadcrumb buffer with `before_breadcrumb`, redaction and bounded size |
| Check-ins | Cron and job status with duration | `capture_check_in`, `strelton.crons`, monitors, monitor configs, crash capture |
| Replays | Session replay metadata and privacy controls | Replay envelopes, masking and privacy policy |
| Feature flags | Flag evaluation context | Feature-flag integration and evaluation capture |

## What the reference fixes and groups

| Concern | Reference approach | Strelton approach |
|---|---|---|
| Grouping | Exception type, normalized message, stack frames, mechanism and custom fingerprints | Stable SHA-256 grouping inputs, list fingerprints, frame normalization, mechanism |
| Duplicate noise | Deduplication window and event identity | `Deduplicator`, stable fingerprint, suppression counts |
| Sensitive data | Default PII controls and scrubbing hooks | Deny keys, value patterns, entropy checks, `event_scrubber`, consent |
| Broken stacks | Frame normalization and in-app detection | Frame normalization, in-app flags, bounded traversal |
| Transport faults | Retry, backoff, rate limits and queueing | Retries, jittered backoff, circuit breaker, durable queue, rate-limit windows |
| Release health | Session status, crash-free rates and adoption | Session accounting, release and environment dimensions |
| Source context | Source lines around frames | Source context capture and bounded frame metadata |
| Performance | N+1 detection, slow spans and web vitals | N+1 advisor, performance loops, SLO and endpoint cost |
| AI workloads | Token, model and agent spans | AI monitoring, budgets, training and model-serving signals |

## How the capture pipeline works

1. A caller captures an error, message, event, log, metric, session or span.
2. The current, isolation and global scopes merge in that order.
3. Structured scope values apply tags, contexts, extras, user, level,
   attributes, transaction and attachments to the event.
4. The event is enriched with SDK identity, environment, release, server name,
   distribution, process identity and breadcrumbs.
5. The event scrubber runs, then the redactor removes denied keys, sensitive
   values and high-entropy tokens.
6. `before_send` or `before_send_transaction` can rewrite or drop the event.
7. Consent, sampling, filters and deduplication decide whether to keep it.
8. The transport queues the event, applies priority, retries transient faults,
   observes rate limits and trips a circuit breaker after repeated failures.
9. The handler or ingest endpoint receives the event, and `last_event_id`
   exposes the identifier of the most recent send.

## Metric families

| Family | Examples | Strelton surface |
|---|---|---|
| Error volume | Events, unique groups, users affected | Event counts, grouping fingerprints, impact hashes |
| Release health | Sessions, crashed sessions, crash-free rate, adoption | Session events, status, errors, release dimensions |
| Throughput | Requests, transactions, spans per operation | Counters, span events, endpoint cost |
| Latency | p50, p95, p99, histograms, Apdex | Distributions, exponential histograms, exemplars, timers |
| Resource use | CPU, wall time, allocations, RSS, GPU memory | Accounting, allocation profiler, memory and GPU health |
| Queue health | Queued, sent, failed, dropped, retried, purged | Transport statistics and durable queue metrics |
| Reliability | Circuit state, rate-limit windows, retry counts | Transport statistics and breaker state |
| Cache and database | Hit rate, query count, N+1, statement fingerprints | DB advisor, N+1 advisor, cache spans |
| Jobs and crons | Check-in status, duration, missed runs | Monitors, check-ins, scheduler integrations |
| AI workloads | Tokens, cost, latency, model and agent runs | AI monitoring, budgets, training and serving metrics |
| Custom metrics | Counter, gauge, distribution, set | `strelton.metrics` with units and attributes |

## Parity matrix for 1.2.0

| Capability | Status | Notes |
|---|---|---|
| Scope mutation and isolation | Covered | Top-level setters, scope views and context managers |
| Event lifecycle hooks | Covered | `before_send`, transaction hook, breadcrumb hook and scrubber |
| Attachments | Covered | Bytes, path, content type, metadata and payload |
| Metrics module | Covered | Count, gauge, distribution, histogram and cardinality |
| Logger module | Covered | Trace through fatal helpers |
| Profiler module | Covered | Process-wide start and stop plus existing profilers |
| Application sessions | Covered | Start, end and capture helpers |
| Trace propagation | Covered | Traceparent, baggage, new trace and transaction naming |
| Span timestamps and sampler | Covered | `start_timestamp` and `traces_sampler` |
| Transport rate limits | Covered | `Retry-After`, rate-limit headers and longest-window retention |
| List fingerprints | Covered | Custom grouping arrays |
| Last event identifier | Covered | `last_event_id` |
| Async flush | Covered | `flush_async` |
| Cron monitors | Covered | `strelton.crons`, monitor configs and APScheduler executor checks |
| HTTP server span start | Covered | Standard request attributes on WSGI and ASGI transactions |
| Server-only issue workflow | Local equivalent | Grouping, dedupe, impact and inventory tools |
| Server-only discover and dashboards | Local equivalent | Data apps, dashboards, explain inventory |
| Server-only Seer-style fixes | Local equivalent | Doctor, playbooks, source context and AI signals |

## Sentry 3.1.0 parity

The 3.1.0 reference release added APScheduler cron monitoring, request
attributes at HTTP server span start, longer rate-limit retention and a
regex-list guard. Strelton now matches those behaviours:

- `strelton.crons.capture_checkin` accepts `monitor_slug`, `monitor_config`
  and an optional `check_in_id`, and returns a generated id when none is
  supplied.
- `APSchedulerIntegration` converts cron and interval triggers into monitor
  configurations, rejects unsupported triggers, honours exclusion patterns
  and opens and closes check-ins around executor runs.
- WSGI and ASGI middleware set standard request attributes when the server
  span starts, before the application runs.
- Rate-limit headers retain the longest window across every category.
- Regex-list matching skips empty and invalid patterns safely.

## Beyond the reference surface

- Consent-aware capture with region defaults and withdrawal.
- A durable disk queue with bounded recovery and soak coverage.
- A circuit breaker and explicit transport statistics.
- A cardinality guard and mergeable exponential histograms.
- A redaction engine with deny keys, value patterns and entropy checks.
- A local ingest simulator, inspector and replay tooling.
- Doctor, inventory, scorecards, SLOs and playbooks.
- Cross-OS spawn evidence, drills and release provenance.
- GPU, ML runtime, model-serving and vector-store observability.
- Local data apps, GraphQL and gRPC instrumentation.

## Recent reference release themes adopted

- Span start timestamps and request attributes at span start.
- Custom trace samplers.
- Scope-centric event mutation.
- Lifecycle hooks and event scrubbers.
- Attachment support.
- Metrics, logger and profiler modules.
- Rate-limit retention across transport responses.
- Application sessions and trace helpers.
- Breadcrumb filters and bounded breadcrumb counts.

## Validation

The `sdk-parity` drill exercises scopes, hooks, attachments, metrics, logs,
profiling, sessions, trace propagation, list fingerprints, cron check-ins,
HTTP server span attributes and rate-limit parsing. The existing facade,
filter, attachment, metric, log, trace, session, profiling, scope, jobs,
schedulers and transport drills remain green.

# 0066 — Streaming, SLO and operational health signals

## Context

PW5 and PW6 add streaming spans (PCAP-T14), business and SLO helpers (PCAP-M06),
worker health (PCAP-H09), disk usage (PCAP-H15) and health alarms (PCAP-H12).
These signals describe shape, counts and timing. They must not become a second
path for payloads, file contents or raw identifiers.

## Decision

`StreamTracker` records chunk count, byte count, time to first chunk, duration
and status. `WebSocketSession` records sent/received message counts and bytes.
Neither stores chunk bodies.

`SLO` keeps a bounded window of `(success, latency)` pairs and reports success
ratio, latency ratio, error-budget remaining and burn rate. It has no event
payload and no per-user data.

`WorkerHealth` is a counter object for restarts, timeouts, kills and recycles.
Callers feed it from launcher hooks; it does not read process arguments or
environment values.

`path_usage()` walks a path with an entry cap, does not follow symlinks by
default and returns sizes, counts, free space and percent used. It never reads
file content.

`HealthAlarms` evaluates numeric thresholds and rate-limits each rule. An alarm
event contains the rule name, metric, value and threshold only.

AI budgets use hashed user or tenant keys. The caller supplies the hash; the
manager never hashes or stores a raw identifier. `track_ai_stream()` marks a
stream aborted when the consumer closes it early.

## Consequences

- All new signals are counts, timings and bounded metadata.
- Disk walks can still be expensive on very large trees; the entry cap bounds
  the work and sets `truncated`.
- Worker health is only as good as the launcher hook that feeds it.
- SLO results are local estimates over the configured window; the cloud remains
  the source of truth for release health.

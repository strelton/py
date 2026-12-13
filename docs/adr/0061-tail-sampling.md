# ADR 0061 — Tail sampling with bounded error priority

Status: accepted (2026-12-13)

## Context

PCAP-T05 needs tail-based sampling for errors without unbounded memory growth.
The head sampler already decides most transactions. A tail stage must retain
errors, respect an operator rate and release buffered traces on a deadline.

## Decision

`strelton.tail_sampling.TailSampler` buffers non-error events in a bounded
deque. Errors and head-sampled events are returned immediately. Buffered events
are released by `flush` after `window_seconds` using a deterministic
SHA-256 decision over the trace id. Buffer overflow evicts the oldest event and
is counted. The sampler is independent of transport so callers can place it in
front of any sink.

## Consequences

- Error traces are never dropped by the tail rate.
- Memory is bounded by `max_events`; eviction is observable.
- Deterministic release keeps replay and tests stable.
- Callers must invoke `flush` on a timer or at shutdown.

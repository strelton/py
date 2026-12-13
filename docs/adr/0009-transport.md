# ADR-0009 — Queue and Transport

Status: accepted
Date: 2026-12-13

## Context

Workbook 3.8 requires a bounded queue with priority lanes, retry with jittered backoff, a circuit breaker and a standard-library transport with thread, inline and at-exit modes.

## Decision

- `strelton.transport` exposes `Priority`, `TransportConfig` and `Transport`.
- Modes are inline (send in the caller), thread (daemon worker) and at_exit (buffer until flush or interpreter exit).
- The queue is a bounded `PriorityQueue`. When full, the new event is dropped and the drop counter increases.
- Retry uses capped exponential backoff with jitter. `Retry-After` is honoured up to five seconds.
- The circuit breaker opens after `breaker_threshold` consecutive failures for `breaker_reset` seconds. While open, delivery fails fast without a request.
- Delivery uses `urllib.request` with JSON, `Content-Type` and a `User-Agent`. Every exception becomes a failure; nothing raises into the host.
- `flush` waits for the queue to drain in thread mode. `close` flushes and then stops the worker.

## Consequences and limits

- Inline retries block the caller. Thread mode isolates the host.
- Full-queue events are counted as dropped, not retried.
- At-exit delivery can be lost on hard kills.
- There is no disk persistence yet (P-060).

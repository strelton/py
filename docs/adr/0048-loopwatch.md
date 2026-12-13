# ADR-0048 — Event-Loop Stall Sampling

Status: accepted
Date: 2026-12-13

## Context

Workbook P-062 and PCAP-H02 require detection of event-loop stalls.

## Decision

- `LoopStallSampler` records gaps between beats using a monotonic clock.
- A gap at or above the threshold becomes a `Stall` with start time and duration.
- `start` runs a daemon heartbeat thread; `stop` joins it. Callers can also call `beat` from their own loop.
- Samples are bounded by `limit`; `summary` reports count, maximum, total and threshold in milliseconds.

## Consequences and limits

- The thread sampler measures scheduling gaps in its own heartbeat, not the application loop directly.
- Callers using asyncio should call `beat` from the loop for accurate results.
- No automatic asyncio instrumentation or span emission is included.

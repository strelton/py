# ADR-0027 — Metrics and Mergeable Histograms

Status: accepted
Date: 2026-12-13

## Context

Workbook P-045 and PCAP-M01 to M05 require counters, gauges, distributions and sets with units and tags; mergeable exponential histograms; a cardinality guard with an overflow bucket; exemplars linked to traces; and timers for functions and code blocks.

## Decision

- `strelton.metrics` provides `counter`, `gauge`, `distribution`, `set_metric`, `capture_metric`, `capture_histogram` and `timer`. Each emits `event_type: "metric"` with a metric type, name, value, optional unit and allowlisted tags.
- `ExponentialHistogram` uses exponential buckets with a configurable scale. It records count, sum, min, max, zero count, bucket counts and bounded exemplars. `merge` combines two histograms with the same scale without losing bucket counts.
- `ExponentialHistogram.quantile` returns an estimate from the bucket range. It is mergeable and monotonic, but it is an estimate rather than an exact sample percentile.
- `CardinalityGuard` caps distinct values per metric and tag key. Values beyond the cap become `__overflow__`; the guard counts overflow occurrences and exposes a snapshot.
- `distribution` records one observation with an exemplar. The exemplar carries the current trace and span identifiers when tracing is active. Histograms retain the ten most recent exemplars.
- `Timer` supports a context manager, an async context manager and sync and async decorators. It records a distribution in milliseconds by default.
- A process-wide default cardinality guard caps tag values at 100. Callers can pass their own guard.

## Consequences and limits

- Quantiles are estimates. The cloud must use the same histogram scale and quantile semantics to combine results.
- Cardinality state is process-local. Different workers can overflow at different times; the cloud sees the overflow bucket, not a global registry.
- The histogram event shape and tag representation are provisional until the cloud wire contract is confirmed.
- Exemplars are bounded and best-effort. A missing active span produces an exemplar without trace identifiers.
- Metrics are not automatically instrumented by frameworks yet; automatic framework metrics remain P-047/P-050 work.

# ADR-0035 — N+1 Detection and Slow Span Enrichment

Status: accepted
Date: 2026-12-13

## Context

Workbook P-056, PCAP-T17 require N+1 query and repeated-call detection with counts only, plus slow span enrichment basics. Detection must not expose statement literals or parameter values.

## Decision

- `NPlusOneDetector` groups observations by the sanitised statement fingerprint. It keeps a count, total duration and a bounded sample of frame labels per fingerprint.
- Observations outside the configured window expire. The detector has a maximum key count and drops the oldest key when the limit is reached.
- A finding is returned when a fingerprint reaches the threshold. Findings include the sanitised statement, fingerprint, system, count, total and average duration, frame labels and a system-specific suggestion.
- Suggestions cover Django (`select_related`, `prefetch_related`) and SQLAlchemy (`joinedload`, `selectinload`) and a generic batching recommendation.
- `detect_n_plus_one` works on delivered span events with `op == "db"`, groups by `db.statement.fingerprint` and returns findings above the threshold, sorted by count and total duration.
- `enrich_slow_span` adds `slow` and `slow_threshold` to a span event using its duration. It does not alter the statement or attributes.
- Statements always pass `sanitize_statement`; literal values never appear in findings.

## Consequences and limits

- Detection is count-based. It does not prove causality or measure a performance improvement.
- The detector observes the statements passed to it; automatic integration with every database client is a later step.
- Frame labels are best-effort and bounded.
- Slow enrichment is a marker only; aggregation and advisor proposals are later work.

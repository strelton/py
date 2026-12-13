# 0085 — SDK soak harness

Status: accepted
Date: 2026-12-13

## Context

The workbook leaves a seven-day soak on each launcher class as an owner-run
release activity. The existing `soak` drill covers the durable disk queue, but
it does not exercise the in-process SDK event pipeline or report memory and
thread growth. Without a repeatable harness, a long soak cannot be compared
across launcher classes or interpreters.

## Decision

`tools/soak.py` initialises the SDK in dry-run mode with a counting handler,
warms the pipeline, then emits messages for a bounded duration. It records the
event count, traced-memory growth, peak thread count and configured limits, and
exits non-zero when a limit is exceeded.

The `sdk-soak` drill runs the harness for 0.5 seconds and asserts initialisation,
a positive event count, memory growth at or below 8 MiB and peak threads at or
below 8. The short drill is a gate; the seven-day owner run uses the same tool
with a longer duration.

## Consequences

- The SDK event pipeline has a repeatable memory and thread-bound check.
- The seven-day soak remains an owner-run activity and is not claimed by the
  short drill.
- The harness uses the public facade and the dry-run transport, so it needs no
  network or credentials.
- Drill counts increase by one and the final report reflects the new drill.

# 0088 — Scorecard baseline columns

Status: accepted
Date: 2026-12-14

## Context

Workbook section 2.4 asks for a measurable Sentry baseline and a scorecard
that stores both columns every wave. The existing `scorecard.json` carried
catalog counts and a `sentry_baseline: null` placeholder, so the comparison
evidence was not visible in the scorecard.

## Decision

`tools/scorecard.py` parses the recorded JSON blocks in
`docs/workbook/EVIDENCE/comparison/baseline/SENTRY.md` and writes:

- the Sentry and Strelton metric blocks;
- the wheel name, size and SHA-256;
- the interpreter and baseline commit;
- a comparison row for import, RSS delta, init and 1,000 captures;
- the registered drill count and completed plan-item count.

`SCORECARD.md` renders the comparison as a table. The `scorecard` drill
regenerates the scorecard into a temporary directory and fails when the
baseline is unavailable, a comparison metric is missing or the execution
counts are empty.

## Consequences

- The scorecard now records both columns instead of a null baseline.
- Directional caveats remain visible: the baseline is a single run and the
  init and capture configurations are not equivalent.
- A missing or malformed baseline document fails the drill.
- The scorecard remains generated, not hand-edited.

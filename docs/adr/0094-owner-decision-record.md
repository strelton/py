# 0094 — Owner decision record

Status: accepted
Date: 2026-12-14

## Context

The workbook asks eleven questions (`Q-P1` to `Q-P11`). Leaving them as an
unqualified pending item hides which answers the release already assumes.

## Decision

`docs/workbook/OWNER-DECISIONS.md` records every question, the recommended
answer, the status and the evidence. Most answers are adopted because the
implementation already follows them. Two need an external owner action:
reserving the PyPI names (`Q-P1`) and choosing cloud regions (`Q-P10`).

## Consequences

- The release states its assumptions instead of leaving them implicit.
- A reviewer can see which answers are implemented and which need an account,
  a payment or a regional launch decision.
- The owner can change any answer in one table and trace the affected evidence.

# 0087 — Edge-case catalog coverage ledger

Status: accepted
Date: 2026-12-13

## Context

Workbook section 12.6 lists 54 Python edge cases and asks for a drill named
`D-EDG-nnn` for each. The repository already has drills that exercise most of
these paths, but no single ledger showed which case belonged to which drill.
Creating 54 near-duplicate drills would add maintenance cost without adding
coverage.

## Decision

`docs/workbook/EDGE-CASES.md` maps every workbook case to one or more
registered drills. A case is `covered` when an existing drill exercises the
path and `partial` when the drill covers the safe subset that can run in this
sandbox. The `edge-catalog` drill parses the workbook and the ledger, then
fails when a case is missing, a title drifts, a drill name is unknown or a
status is invalid.

## Consequences

- All 54 workbook cases have a stable `D-EDG-nnn` identifier.
- Existing drills are reused instead of duplicated.
- Partial rows state the environment limitation in the ledger.
- A new workbook case or a renamed drill fails the drill until the ledger is
  updated.
- The ledger is included in release bundles and referenced from the README.

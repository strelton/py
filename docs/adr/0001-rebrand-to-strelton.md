# ADR-0001 — Rebrand Brasier to Strelton

Status: accepted
Date: 2026-12-13

## Context

The owner renamed the product/account to "Strelton" and set the remote origin to `https://github.com/strelton/py`. The workbook, package name and environment prefix used "Brasier".

## Decision

Rename the product identity across the repository, case-preserving:

- `Brasier` -> `Strelton`
- `BRASIER` -> `STRELTON`
- `brasier` -> `strelton`

Applied to all tracked text files and the workbook filename.

## Consequences

- Workbook renamed to `STRELTON_PY_ULTIMATE_SDK_WORKBOOK.txt`.
- PyPI distribution/import name becomes `strelton`; environment prefix becomes `STRELTON_*` (workbook sections 3.3 and 4.2 now read this way).
- Key kinds (`bra_pub_`, `bra_live_`, `bra_test_`, `bra_pat_`, `bra_sa_`), wire fields and cloud item ids are unchanged: they are cloud-owned (R-6).
- Cross-SDK conformance now requires the JavaScript SDK and cloud to adopt `STRELTON_*` names or publish a mapping. Tracked as discrepancy D-001 and risk R13.
- References to companion artifacts were also rewritten (for example `STRELTON_JS_ULTIMATE_SDK_WORKBOOK.txt`); the actual companion files, if provided, may still use the old name.
- Reversible: single commit on the PW0 branch.

# ADR-0003 — Tooling and Gates

Status: accepted
Date: 2026-12-13

## Context

Workbook DEC-P10 and items P-004/P-005 require a build backend, an environment tool, a linter/formatter without suppressions, a strict static type checker, and a tokenize-based conformance tool wired as the first gate.

## Decision

- Build backend: hatchling.
- Environment: uv workspace; dev tools run ephemerally with `uv run --with`.
- Lint and format: ruff, target `py39`, empty `ignore` list, and no suppression comments anywhere (a suppression comment is itself a conformance failure).
- Type check: mypy `strict`. The installed mypy no longer supports analysing Python 3.9, so the checker targets 3.10. The runtime floor stays 3.9; 3.9 compatibility is enforced by ruff's `py39` target and by interpreter drills. This follows workbook Q-P8 (tooling may require newer Python; the runtime keeps the floor).
- Conformance gate: `tools/conformance.py` uses the standard library `tokenize` and `ast`. It fails on comment tokens (except a line-1 shebang), docstrings, `test`/`spec`/`mock` name tokens in any path, forbidden calls (`eval`, `exec`, `pickle.loads`, `pickle.load`), `subprocess` use and third-party imports in the runtime package, and checks that public symbols appear in `__all__` and are typed.
- `tools/verify.sh` runs conformance, ruff and mypy in that order.

## Evidence (warm, 2026-12-13, CPython 3.13.15, uv 0.13.7)

| Gate | Time | Result |
|---|---|---|
| `tools/conformance.py` | 51 ms | 0 problems |
| `ruff check .` | 29 ms | All checks passed |
| `mypy packages/strelton/src` | 164 ms | no issues in 1 file |
| `import strelton` self-time | 123 us | - |
| `tools/verify.sh` total | 246 ms | rc=0 |

Raw output: `docs/workbook/EVIDENCE/baseline/TOOLING.md`.

## Consequences

- Quality cannot be silenced with `noqa`/`type: ignore`; the conformance gate rejects them.
- 3.9-specific regressions must be caught by drills, not mypy.
- Dev tooling requires Python 3.10+; the shipped package still declares `>=3.9`.

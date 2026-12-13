# 0083 — Python 3.9 compatibility and matrix refresh

## Context

The package declares `requires-python = ">=3.9"`, but the 0.5.5 compatibility
probe found that 79 runtime modules raised `TypeError` on Python 3.9. The cause
was PEP 604 union annotations evaluated at import time, for example
`str | Callable[[str], str]` in function signatures.

## Decision

Every runtime module that failed the 3.9 import probe now starts with
`from __future__ import annotations`. Annotations are stored as strings, so
`X | Y` and built-in generics no longer need runtime support from 3.9. Ruff's
`UP045` is ignored because `Optional[...]` remains the explicit style in code
that still uses it.

`tools/compat_matrix.py` imports every module under `strelton` on CPython 3.9,
3.10, 3.11, 3.12, 3.13 and free-threaded 3.13, then generates
`docs/workbook/COMPAT.md`. The `py39-compat` drill runs the 3.9 probe and fails
if any module cannot import.

## Consequences

- The declared 3.9 floor is proven for every runtime module.
- The matrix is generated from real runs rather than hand-written.
- Optional third-party integrations are not exercised by the probe; full drills
  still run on the workspace interpreter.
- Future annotations keep the source readable without a mass rewrite to
  `Optional` and `Union`.

# Python 3.9 compatibility evidence

Date: 2026-12-13

The 0.5.5 probe found 79 runtime modules that raised `TypeError` on Python 3.9
when PEP 604 union annotations were evaluated at import time. Every failing
module now starts with `from __future__ import annotations`.

`tools/compat_matrix.py` imports every module under `strelton` on CPython 3.9,
3.10, 3.11, 3.12, 3.13 and free-threaded 3.13. All six interpreters imported
209 modules with zero failures. `docs/workbook/COMPAT.md` is generated from
those runs.

The `py39-compat` drill runs the 3.9 probe and fails if any module cannot
import. A functional smoke test on 3.9 exercised `init`, `capture_exception`,
`track_ml_job` and constrained-runtime detection.

Version: `strelton.__version__`, `packages/strelton/pyproject.toml`, `uv.lock`
and the hello drill report `0.5.6`.

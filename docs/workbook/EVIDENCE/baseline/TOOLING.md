# Baseline — Tooling and Gates

Captured 2026-12-13 on CPython 3.13.15, uv 0.13.7.

## Verify gate (warm)

```
$ bash tools/verify.sh
conformance: 3 files, 0 problems
All checks passed!
Success: no issues found in 1 source file
verify_ms=246 rc=0
```

## Individual timings (warm)

```
import strelton: 15 ms (rc=0)
conformance:    51 ms (rc=0)
ruff check:     29 ms (rc=0)
mypy strict:   164 ms (rc=0)
```

Import self-time of the core package:

```
$ PYTHONPATH=packages/strelton/src python3 -X importtime -c "import strelton"
import time:       123 |        123 | strelton
```

## Conformance negative drills (manual, files deleted after)

```
$ python3 tools/conformance.py /tmp/bad_style.py
/tmp/bad_style.py:2: comment token '# a comment'
/tmp/bad_style.py:1: docstring
conformance: 1 files, 2 problems

$ python3 tools/conformance.py packages/strelton/src/strelton/_drill_bad.py
packages/strelton/src/strelton/_drill_bad.py:6: forbidden call eval()
packages/strelton/src/strelton/_drill_bad.py:3: third-party import 'requests' in runtime package
conformance: 1 files, 2 problems
```

These prove the gate catches comments, docstrings, `eval` and third-party imports. They are throwaway drills, not committed tests (R-5).

## mypy target note

The installed mypy rejects `python_version = "3.9"` (must be 3.10 or higher). The checker therefore targets 3.10 while the runtime package declares `>=3.9`. See ADR-0003.

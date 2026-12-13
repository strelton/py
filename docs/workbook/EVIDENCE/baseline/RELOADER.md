# Baseline — Reloader Detection and Duplicate Init (P-042)

Run 2026-12-13 on CPython 3.13.15.

## Drill

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit reloader
PASS reloader (193.6 ms)
```

Probe output:

```
{"closed": true, "django_child": true, "django_noreload": true,
 "django_parent": true, "duplicate_detected": true,
 "facade_child_init": true, "facade_parent_skip": true,
 "flask_child": true, "flask_fd": true, "flask_parent": true,
 "none": true, "uvicorn_child": true, "uvicorn_no_reload": true,
 "uvicorn_parent": true}
```

Gate:

```
$ bash tools/verify.sh
conformance: 58 files, 0 problems
All checks passed!
Success: no issues found in 25 source files
```

## Covered

- No reloader markers means initialise.
- Django parent, child and `--noreload` cases.
- Flask debug parent, Werkzeug child and server-fd child.
- uvicorn reload parent and child, plus no-reload.
- `strelton.init` returns `False` in a Django parent.
- `strelton.init` initialises in a Django child.
- A second init increments the duplicate counter and keeps one live state.
- `close()` clears the live state.

## Limits

- Programmatic uvicorn reload without a `--reload` argv token is not detected.
- The detection is heuristic and process-local.

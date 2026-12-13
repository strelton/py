# Baseline — Wizard v1 (P-039, PARTIAL)

Run 2026-12-13 on CPython 3.13.15.

## Drill

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit wizard
PASS wizard (82.9 ms)
```

Probe output:

```
{"apply_celery": true, "apply_django": true, "apply_fastapi": true,
 "apply_flask": true, "apply_lambda": true, "cli_apply": true,
 "cli_detect": true, "cli_plan": true, "cli_undo": true,
 "conflict": true, "detect": true, "existing": true,
 "preview_celery": true, "preview_django": true,
 "preview_fastapi": true, "preview_flask": true,
 "preview_lambda": true, "undo_celery": true, "undo_django": true,
 "undo_fastapi": true, "undo_flask": true, "undo_lambda": true,
 "undo_last": true, "unknown": true}
```

Gate:

```
$ bash tools/verify.sh
conformance: 97 files, 0 problems
All checks passed!
Success: no issues found in 46 source files
```

## Covered

- Detection of Django, Flask, FastAPI and Celery from requirements.
- Unknown framework rejection.
- Plan preview for all five frameworks.
- Apply creates or patches the target and verifies the marker.
- Undo removes created files and restores edited files.
- Undo from the saved manifest restores an existing file.
- A target changed after planning is rejected.
- CLI detect, plan, apply and undo return JSON.

## Not proven

- No real Django, Flask, FastAPI, Celery or Lambda application was started.
- No dependency file or deployment manifest was edited.
- Verification does not wait for a real event.

# Baseline — Check-ins, Monitor and Run (P-035)

Run 2026-12-13 on CPython 3.13.15.

## Drill

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit jobs
PASS jobs (1450.1 ms)
```

Probe output:

```
{"async": true, "async_value": true, "bad_monitor": true,
 "bad_name": true, "bad_status": true, "cli_args": true,
 "cli_check_in": true, "cli_crash_event": true,
 "cli_error_check_in": true, "cli_error_exit": true,
 "cli_exit": true, "cli_json": true, "cli_module": true,
 "cli_module_exit": true, "cli_run_module": true,
 "context": true,
 "decorated": true, "decorated_value": true, "error": true,
 "in_progress": true, "init": true, "manual_error": true,
 "status_lazy": true}
```

Gate:

```
$ bash tools/verify.sh
conformance: 60 files, 0 problems
All checks passed!
Success: no issues found in 26 source files
```

## Covered

- In-progress, ok and error check-ins with duration, schedule and environment.
- Context manager, sync decorator and async decorator forms of `strelton.monitor`.
- Error check-ins include the error type and normalised message; the job exception is re-raised.
- Invalid status, empty id and empty monitor name are rejected.
- `strelton run` on a script with arguments: exit 0, argument delivery and an ok check-in.
- `strelton run` on a crashing script: exit 1, an error check-in and a crash event.
- `strelton run -m module` runs a module and sends an ok check-in.
- `python -m strelton.run` runs a script and sends an ok check-in.
- No `.pth` or `sitecustomize` auto-init path is used.

## Limits

- The `job` event type and check-in field names are provisional.
- The launcher runs in the same process and is not a sandbox.

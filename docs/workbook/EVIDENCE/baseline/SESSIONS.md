# Baseline — Sessions (P-047)

Run 2026-12-13 on CPython 3.13.15.

## Drill

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit sessions
PASS sessions (717.4 ms)
```

Probe output:

```
{"capture_direct": true, "consent": true, "decorator_event": true,
 "decorator_value": true, "direct_event": true, "init": true,
 "process_clean": true, "process_crash": true,
 "request_crashed": true, "request_errored": true,
 "request_ok": true, "sampling": true}
```

Gate:

```
$ bash tools/verify.sh
conformance: 71 files, 0 problems
All checks passed!
Success: no issues found in 32 source files
```

## Covered

- Request session with `ok` status and attributes.
- Request session with `errored` status and one error.
- Request session with `crashed` status for `SystemExit`.
- Process session with clean marker removal.
- Process crash detected from a stale marker and followed by a clean session.
- Session sampling suppresses delivery.
- Session consent gating uses the `sessions` category.
- Direct `capture_session` and decorator sessions.

## Limits

- Crash detection runs on the next process start.
- Marker names must be unique per concurrent process.
- Sampling can drop errored sessions.

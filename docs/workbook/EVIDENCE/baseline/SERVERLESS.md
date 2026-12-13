# Baseline — AWS Lambda Wrapper (P-036)

Run 2026-12-13 on CPython 3.13.15.

## Drill

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit serverless
PASS serverless (705.9 ms)
```

Probe output:

```
{"async": true, "cold_fields": true, "cold_once": true,
 "cold_start": true, "crash": true, "flush": true, "init": true,
 "is_lambda": true, "result": true}
```

Gate:

```
$ bash tools/verify.sh
conformance: 63 files, 0 problems
All checks passed!
Success: no issues found in 28 source files
```

## Covered

- `is_lambda` with and without Lambda environment markers.
- A sync handler returns its value through `strelton.lambda_handler`.
- Exactly one cold-start event is sent, with function, request, memory and `module_ms` fields.
- A second invocation does not send another cold-start event.
- An unhandled handler exception is captured and re-raised.
- An async handler returns through the wrapper.
- `flush_lambda` returns true.

## Limits

- `module_ms` starts at module import, not process start.
- The Lambda extension registration API is not implemented.

# Baseline — Structured Logs (P-044)

Run 2026-12-13 on CPython 3.13.15.

## Drill

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit logs
PASS logs (719.1 ms)
```

Probe output:

```
{"allowlist": true, "exception_promoted": true, "handler": true,
 "handler_idempotent": true, "init": true, "json": true,
 "loguru": true, "public": true, "public_event": true,
 "sample_drop": true, "structlog": true, "template": true,
 "template_extract": true}
```

Gate:

```
$ bash tools/verify.sh
conformance: 67 files, 0 problems
All checks passed!
Success: no issues found in 30 source files
```

## Covered

- Public `strelton.capture_log` emits a log event with level and template.
- Template extraction replaces numbers and quoted values.
- The attribute allowlist drops an unlisted field.
- An error log with an exception is promoted to an exception event and keeps the log template.
- `LogSampler` drops sampled info logs, keeps errors and counts drops.
- The standard logging handler sends a warning, preserves an allowlisted extra field and is idempotent.
- structlog, loguru and JSON logger adapters send structured events.
- Log events pass through the same redaction pipeline as other events.

## Limits

- The default attribute allowlist is small and configurable.
- Sampling counts are local and not yet sent as self-telemetry.
- Print capture is not part of P-044.

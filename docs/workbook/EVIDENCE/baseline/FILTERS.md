# Baseline — Ignore Lists, Control Flow and Deduplication (P-038)

Run 2026-12-13 on CPython 3.13.15.

## Drill

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit filters
PASS filters (606.1 ms)
```

Probe output:

```
{"config_control": true, "config_entries": true, "config_ignore": true,
 "config_invalid": true, "config_window": true, "dedupe_bounded": true,
 "dedupe_disabled": true, "dedupe_first": true, "dedupe_second": true,
 "dedupe_window": true, "facade_clear": true, "facade_control_capture": true,
 "facade_control_drop": true, "facade_dedupe": true, "facade_ignore": true,
 "facade_init": true, "facade_stats": true, "filter_capture": true,
 "filter_control_flow": true, "filter_framework": true, "filter_invalid": true,
 "filter_keep": true, "filter_message": true, "filter_module": true,
 "filter_too_long": true, "filter_too_many": true, "filter_type": true,
 "fingerprint_changes": true, "fingerprint_explicit": true,
 "fingerprint_stable": true}
```

Gate:

```
$ bash tools/verify.sh
conformance: 55 files, 0 problems
All checks passed!
Success: no issues found in 24 source files
```

## Covered

- Exception type, module and message-pattern ignore entries.
- Qualified custom exception names match their simple names.
- `KeyboardInterrupt` and framework `HTTPException` are dropped by default.
- `control_flow=capture` keeps control-flow exceptions.
- Invalid, empty and oversized ignore entries raise `FilterError`.
- Deduplication suppresses the second event, counts it, resets after the window and evicts beyond the bound.
- A disabled window never suppresses.
- Fingerprints are stable for the same type, message and in-app frames, change with the message and honour an explicit fingerprint.
- Configuration parses ignore entries, control-flow policy, window and entry bound.
- Facade integration drops ignored events, suppresses duplicate exceptions, exposes counts, clears counts, and honours both control-flow policies.

## Limits

- The fingerprint is local pending the shared grouping vectors.
- Counted suppression is per process.
- The `dedupe` event block is provisional pending the cloud wire contract.

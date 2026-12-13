# Baseline — Stack Capture (P-015)

Run 2026-12-13 on CPython 3.13.15.

## Drill

```
$ PYTHONPATH=tools python3 -m drillkit stack-capture
PASS stack-capture (42.7 ms)
```

Direct probe output:

```
{"cause": true, "chain_limit": true, "frame_limit": true, "frames": true,
 "functions": true, "in_app": true, "message_address": true, "message_id": true,
 "relative": true, "suppressed": true, "type": true}
```

## Covered

- Exception type and sanitised message.
- `0xdeadbeef` and a 16-digit id are normalised out of the message.
- At least three frames, with `outer`, `middle` and `inner` present.
- In-app flags true for the drill frames; filenames relative, not absolute.
- Frame limit truncates and sets `frames_truncated`.
- `raise ... from exc` produces `relation: cause` with the chained `KeyError`.
- `raise ... from None` suppresses the context and sets `suppressed_context`.
- Chain limit sets `chain_truncated`.

## Limits

- In-app classification is heuristic (ADR-0005).
- No source text is read; source context is P-053.
- Value-pattern redaction is P-014.

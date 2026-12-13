# Baseline — Safe Value Handling (P-013)

Run 2026-12-13 on CPython 3.13.15.

## Drill

```
$ PYTHONPATH=tools python3 -m drillkit safe-values
PASS safe-values (41.1 ms)
```

Direct probe output:

```
{"big_truncated": true, "bytes_length": true, "cycle_marked": true, "denylist": true,
 "depth_limit": true, "exception_type": true, "format_calls": true, "json": true,
 "mapping_items_bypassed": true, "repr_calls": true, "representer_guarded": true,
 "str_calls": true}
```

## Covered

- `repr`, `str` and `format` are never called on hostile objects.
- A `dict` subclass with a raising `items()` is walked through `dict.items`.
- A recursive dict is marked as a cycle.
- Bytes are summarised by length; a 5000-character string is truncated.
- A hostile exception `__str__` is not called.
- A failing representer is isolated and marked `error`.
- Depth limit and case-insensitive denylist work.

## Limits

- Representer time budget is measured after the call, not preemptive (ADR-0004).
- Value-pattern redaction and validators are P-014.

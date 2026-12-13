# Baseline — Scopes (P-020)

Run 2026-12-13 on CPython 3.13.15.

## Drill

```
$ PYTHONPATH=tools python3 -m drillkit scopes
PASS scopes (136.0 ms)
```

Direct probe output:

```
{"async": true, "current": true, "global": true, "global_copy": true,
 "isolation": true, "isolation_current": true, "nested": true, "removed": true,
 "restored": true, "thread_isolated": true, "thread_propagated": true}
```

## Covered

- Global values merge under current frames.
- Nested current scopes override and restore.
- Isolation overrides global; current overrides isolation.
- `None` removes a global key.
- An asyncio task inherits the current scope.
- A new thread does not inherit current scope; `run_in_context` propagates a snapshot.
- `global_values` returns a copy.

## Limits

- Values are shallow-copied, not sanitised (ADR-0007).

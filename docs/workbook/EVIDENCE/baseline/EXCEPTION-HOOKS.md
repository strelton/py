# Baseline — Exception Hooks (P-021)

Run 2026-12-13 on CPython 3.13.15.

## Drill

```
$ PYTHONPATH=tools python3 -m drillkit exception-hooks
PASS exception-hooks (143.4 ms)
```

Direct probe output:

```
{"asyncio": true, "excepthook": true, "isolated": true, "message": true,
 "message_normalised": true, "original_excepthook": true, "original_loop": true,
 "original_threading": true, "original_unraisable": true, "restored": true,
 "threading": true, "unraisable": true}
```

## Covered

- `sys.excepthook`, `threading.excepthook`, `sys.unraisablehook` and an asyncio loop handler each produce a snapshot with the right mechanism.
- A real `__del__` failure reaches the unraisable hook.
- Original hooks still run for all four mechanisms.
- A raising consumer is isolated; the host hook does not raise.
- `uninstall` restores the previous hook.
- `capture_message` returns severity and normalises a hex address.

## Limits

- Hooks are process-wide; coexistence with other SDKs needs the guarded chaining in ADR-0006.
- Asyncio coverage is per-loop.
- No transport yet (P-018).

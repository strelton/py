# Baseline — Loop Stall Sampling (P-062, PARTIAL)

Run 2026-12-13 on CPython 3.13.15.

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit loopwatch
PASS loopwatch (129.3 ms)
```

```
{"invalid": true, "limit": true, "no_stall": true, "reset": true,
 "stall": true, "summary": true, "thread": true}
```

Covers manual beats, threshold stalls, bounded history, summaries, reset, invalid settings, backward beats and the heartbeat thread. Asyncio instrumentation is not included.

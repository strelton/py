# Baseline — Performance Drills (P-070, PARTIAL)

Run 2026-12-13 on CPython 3.13.15.

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit perf
PASS perf (7215.9 ms)
```

```
{"cold_start": true, "cpu_bound": true, "queue_1000": true,
 "stall_detection": true}
```

Covers injected stall detection, cold-start phase arithmetic and a 1,000-event queue throughput bound. The 30-second CPU bound is deliberately loose; this is a smoke check, not D-PRF-007's full overhead measurement.

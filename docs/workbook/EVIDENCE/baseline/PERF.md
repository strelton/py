# Baseline — Performance Drills (P-070, DONE)

Run 2026-12-13 on CPython 3.13.15.

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit perf
PASS perf (7215.9 ms)
```

```
{"D-PRF-007": true, "D-PRF-008": true, "D-PRF-009": true,
 "D-PRF-010": true, "D-PRF-011": true, "cold_start": true,
 "cpu_bound": true, "queue_1000": true, "stall_detection": true}
```

Covers D-PRF-007 event throughput, D-PRF-008 sampling and `sys.monitoring`
overhead, D-PRF-009 stall sampler overhead, D-PRF-010 bounded memory soak and
D-PRF-011 cold-start arithmetic, plus injected stall detection and queue
throughput.

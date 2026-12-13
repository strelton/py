# Baseline — Bounded Soak Start (P-070, PARTIAL)

Run 2026-12-13 on CPython 3.13.15.

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit soak
PASS soak (103.9 ms)
```

```
{"bounded": true, "final_empty": true, "iterations": true,
 "no_host_incidents": true, "payloads": true, "recovery": true}
```

Runs 300 randomized queue operations with enqueue, acknowledge, purge, capacity checks and orphan temporary-file recovery. This is a bounded start for D-PRM-020, not a seven-day soak.

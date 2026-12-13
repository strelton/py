# Baseline — Bounded Soak Start (P-070, DONE)

Run 2026-12-13 on CPython 3.13.15.

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit soak
PASS soak (103.9 ms)
```

```
{"D-PRM-020": true, "bounded": true, "final_empty": true,
 "iterations": true, "no_host_incidents": true, "payloads": true,
 "recovery": true}
```

Runs 300 randomized queue operations with enqueue, acknowledge, purge, capacity
checks and orphan temporary-file recovery. D-PRM-020 is a bounded soak; the
seven-day soak remains a release activity.

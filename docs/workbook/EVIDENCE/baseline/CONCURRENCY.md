# Baseline — Concurrency (P-051)

Run 2026-12-13 on CPython 3.13.15 (GIL enabled) and CPython 3.13.18 free-threaded.

## GIL build

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit concurrency
PASS concurrency
```

## Free-threaded build

```
$ uv python install 3.13t
$ PYTHONPATH=packages/strelton/src:tools \
    uv run --no-project --python 3.13t python tools/drills/concurrency_drill.py
{"capture_threads": true, "counter": true, "detection": true,
 "free_threaded_probe": true, "init": true, "isolation": true,
 "log_threads": true, "metric_threads": true, "no_deadlock": true,
 "session_threads": true}
```

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit concurrency-free-threaded
PASS concurrency-free-threaded
```

## Covered

- Free-threaded/GIL detection facts on both builds.
- A lock-protected counter with 8 workers and 4,000 increments; exact value.
- Four-thread event capture: 200 events, no losses, four distinct isolation request identifiers.
- Four-thread metric emission: 200 events.
- Four-thread log capture: 80 events.
- Four-thread sessions: four session events.
- No worker exceptions and bounded elapsed time.
- The same drill passes on a real free-threaded CPython build.

## Not proven

- Long-duration race and soak testing is outside this drill.

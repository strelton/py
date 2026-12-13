# Baseline — Concurrency (P-051, PARTIAL)

Run 2026-12-13 on CPython 3.13.15 with the GIL enabled. A free-threaded build was not available in the sandbox.

## Drill

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit concurrency
PASS concurrency (1232.3 ms)
```

Probe output:

```
{"capture_threads": true, "counter": true, "detection": true,
 "free_threaded_probe": true, "init": true, "isolation": true,
 "log_threads": true, "metric_threads": true, "no_deadlock": true,
 "session_threads": true}
```

Gate:

```
$ bash tools/verify.sh
conformance: 77 files, 0 problems
All checks passed!
Success: no issues found in 35 source files
```

## Covered

- Free-threaded/GIL detection facts.
- A lock-protected counter with 8 workers and 4,000 increments; exact value.
- Four-thread event capture: 200 events, no losses, four distinct isolation request identifiers.
- Four-thread metric emission: 200 events.
- Four-thread log capture: 80 events.
- Four-thread sessions: four session events.
- No worker exceptions and bounded elapsed time.

## Not proven

- The drill did not run on a free-threaded CPython build. The owner must run the same drill on a free-threaded 3.13 or 3.14 interpreter and record the evidence before P-051 is complete.
- Long-duration race and soak testing is outside this drill.

# SDK soak baseline

Command:

```sh
PYTHONPATH=packages python3 tools/soak.py --seconds 60 --interval 0.01 --json
```

Result:

```json
{"baseline_threads": 1, "events": 5358, "growth_mb": 0.001, "initialized": true, "max_growth_mb": 8.0, "max_threads": 8, "passed": true, "peak_bytes": 25824, "peak_threads": 1, "seconds": 60.0}
```

The 60-second dry-run soak delivered 5,358 messages, grew traced memory by
0.001 MiB and stayed at one thread. The `sdk-soak` drill runs the same harness
for 0.5 seconds as a gate. The seven-day soak on each launcher class remains an
owner-run activity.

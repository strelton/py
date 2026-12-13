# Baseline — Runtime Health (P-046)

Run 2026-12-13 on CPython 3.13.15.

## Drill

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit health
PASS health (211.3 ms)
```

Probe output:

```
{"cgroup": true, "gc": true, "interpreter": true,
 "loop": true, "memory": true, "snapshot": true}
```

Gate:

```
$ bash tools/verify.sh
conformance: 65 files, 0 problems
All checks passed!
Success: no issues found in 29 source files
```

## Covered

- Interpreter facts include implementation, version, free-threading, JIT and extensions.
- Memory facts include RSS, peak RSS, threads, descriptors and sockets.
- Cgroup facts are readable on this host and report memory and CPU fields.
- `GCMonitor` collects pause and collection statistics through `gc.callbacks`.
- `LoopLagMonitor` records a heartbeat histogram with counts summing to the sample count.
- The combined snapshot is JSON-serialisable.

## Limits

- `/proc` and cgroup readings are Linux-specific.
- Health facts are not yet sent to the ingest pipeline.

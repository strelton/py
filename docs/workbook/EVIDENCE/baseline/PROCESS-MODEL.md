# Baseline — Process Model and Fork (P-019)

Run 2026-12-13 on CPython 3.13.15 (Linux).

## Drill

```
$ PYTHONPATH=tools python3 -m drillkit process-model
PASS process-model (48.6 ms)
```

Direct probe output:

```
{"fork_callback": true, "fork_pid": true, "fork_process_id": true,
 "fork_sequence": true, "model": true, "pid": true, "process_id": true,
 "refreshed": true, "sequence": true}
```

## Covered

- Identity pid matches the interpreter.
- Model is one of the four known values.
- Process id is a 32-character uuid hex.
- Sequence increments.
- `refresh_identity` produces a new process id.
- After `os.fork`, the child has a new pid, a new process id, a sequence reset to one and the fork callback ran.

## Limits

- Model detection is heuristic.
- Fork safety for a multi-threaded host is not guaranteed (ADR-0008).

# Baseline — Crash Files (P-052)

Run 2026-12-13 on CPython 3.13.15.

## Drill

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit crashfiles
PASS crashfiles (705.9 ms)
```

Probe output:

```
{"auto_deliver": true, "classify": true, "init": true, "install": true,
 "manual_deliver": true, "manual_event": true, "parse": true,
 "read_crash_files": true, "signal_name": true, "watchdog": true}
```

Gate:

```
$ bash tools/verify.sh
conformance: 73 files, 0 problems
All checks passed!
Success: no issues found in 33 source files
```

## Covered

- A pending crash file is delivered during `init` and removed.
- `parse_faulthandler` extracts the fatal reason, two threads and three frames.
- `install_faulthandler` creates a 0600 file in a 0700 directory and is idempotent.
- Manual delivery emits a crash event with parsed threads and removes the file.
- The watchdog dump writes a thread stack after the timeout.
- `read_crash_files` finds the watchdog file.
- Exit classification covers normal, sys.exit, signal, uncaught exception and suspected OOM.
- Signal names are reported.

## Limits

- Crash files contain paths and frames, not local variables.
- Delivery is best-effort during initialisation.
- OOM suspicion requires caller or host-agent confirmation.

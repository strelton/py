# Baseline — Crash-Safe Disk Queue (P-060)

Run 2026-12-13 on CPython 3.13.15.

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit diskqueue
PASS diskqueue (69.9 ms)
```

```
{"ack": true, "bytes": true, "encrypted": true, "enqueue": true,
 "full": true, "invalid": true, "order": true, "purge": true,
 "recover": true}
```

Covers ordered enqueue, acknowledgement, capacity limits, temporary-file recovery, purge, invalid events and caller-supplied encryption.

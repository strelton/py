# Seven-day soak runbook

Status: harness and smoke run complete; the seven-day execution is an owner-run
release activity.

## Smoke result

`docs/workbook/EVIDENCE/soak/weekly-smoke.json` records a two-minute run:

- 10,724 events
- 0.001 MiB traced-memory growth
- one thread at peak
- passed

## Seven-day command

Run from the repository root on the release host:

```
PYTHONPATH=packages python3 tools/soak_week.py \
  --days 7 \
  --chunk-seconds 3600 \
  --checkpoint docs/workbook/EVIDENCE/soak/weekly.json
```

The runner writes a checkpoint after every hour. Re-running the same command
resumes from `completed_seconds`, so a host restart does not discard the run.
A failed chunk is not counted as completed, so a re-run retries it. The
`last_failure` field records the most recent failure and is cleared after a
successful retry. The command exits non-zero if any chunk exceeds the memory or
thread bounds.

## Pass criteria

- `passed` is true in the final checkpoint.
- `completed_seconds` reaches 604,800.
- `max_growth_mb` stays at or below 8.
- `max_peak_threads` stays at or below 8.
- The host clock and monotonic clock show no forward jump larger than one chunk.

The owner attaches the final `weekly.json` to the release evidence and records
the host, Python build and start/end times.

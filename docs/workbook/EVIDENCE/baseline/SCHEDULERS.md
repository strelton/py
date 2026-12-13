# Baseline — Scheduler Adapters (P-055, PARTIAL)

Run 2026-12-13 on CPython 3.13.15.

## Drill

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit schedulers
PASS schedulers (748.0 ms)
```

Probe output:

```
{"adapters": true, "apscheduler": true, "catch_up": true, "due": true,
 "first": true, "grace": true, "init": true, "missed": true,
 "timeout": true, "too_soon": true}
```

Gate:

```
$ bash tools/verify.sh
conformance: 91 files, 0 problems
All checks passed!
Success: no issues found in 43 source files
```

## Covered

- APScheduler `add_job` wrapping preserves the trigger and emits a job check-in.
- schedule, Celery beat and Django command wrappers emit check-ins.
- First run, too-soon, due, missed and grace boundary decisions.
- Catch-up after a long gap.
- Timeout raises `SchedulerTimeoutError` and records an error check-in.

## Not proven

- APScheduler was a fake scheduler, not the real package.
- schedule, Celery beat and Django management command integrations were wrapped callables, not running framework applications.
- A timeout cannot stop a blocking callable.

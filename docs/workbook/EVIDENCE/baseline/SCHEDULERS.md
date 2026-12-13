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
- Real APScheduler 3.11.3 runs an instrumented background job.
- Real `schedule` 1.2.2 runs an instrumented pending job.
- Real Celery 5.7.0 task and Django 6.1.4 `BaseCommand.handle` are wrapped and return expected values.

## Not proven

- Celery beat and Django management commands were exercised through their real classes but not through a broker or `manage.py` process.
- A timeout cannot stop a blocking callable.

# Baseline — Celery integration (P-034)

Run 2026-12-13 on CPython 3.13.15 with Celery 5.7.0.

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit celery
PASS celery (221.8 ms)
```

```
{"direct": true, "eager_result": true, "failure_event": true,
 "same_instrumentation": true, "success_event": true,
 "trace_continuation": true, "wrapped_event": true, "wrapped_result": true}
```

## Covered

- Real Celery app in eager mode returns the task result.
- Successful task emits an event with id, name, duration and trace ids.
- A supplied `traceparent` continues into the task transaction.
- A failing task emits an error event with `RuntimeError`.
- `instrument_celery` is idempotent and `instrument_celery_task` wraps a fake
  task with retry metadata.

## Limits

- Broker-backed worker processes and retry backoff are not exercised; the
  wrapper and trace continuation are.

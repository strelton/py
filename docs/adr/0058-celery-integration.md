# ADR 0058 — Celery task integration

Status: accepted (2026-12-13)

## Context

Celery tasks run in worker processes, may be retried, and need trace context
from the publishing process. Signals alone did not report failures reliably in
eager mode because `task_postrun` can fire before `task_failure`.

## Decision

`strelton.celery_integration` wraps each registered task's `run` method.
`instrument_celery(app)` walks `app.tasks` and wraps every task once;
`instrument_celery_task(task)` wraps one task for tests or custom registries.
The wrapper creates a task event with task id, name, queue, retries, status,
duration and trace identifiers. When tracing is enabled it starts a
`queue.process` transaction continued from the task headers.

Failures are captured by the wrapper's exception path, so eager and real
workers produce the same error event. A re-entrant call to `instrument_celery`
returns the existing instrumentation.

## Consequences

- Failures are reported even when signal ordering is surprising.
- Tasks registered after instrumentation are not wrapped automatically; call
  `instrument_celery` again or wrap the task directly.
- The drill uses a real Celery app in eager mode plus a fake task wrapper.

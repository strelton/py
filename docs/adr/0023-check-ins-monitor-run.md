# ADR-0023 — Check-ins, strelton.monitor and strelton run

Status: accepted
Date: 2026-12-13

## Context

Workbook P-035 and PCAP-J01 to J03 require check-ins for any job, a decorator and context manager, and a launcher that runs a script or module with auto-init, check-ins, crash capture and a flush on exit without editing the job. The launcher must not use a `.pth` file or a `sitecustomize` hook.

## Decision

- `strelton.capture_check_in(check_in_id, status, ...)` emits an event with `event_type: "job"` and `type: "check_in"`. The statuses are `in_progress`, `ok` and `error`.
- A check-in carries `check_in_id`, `status`, optional `duration` in seconds, optional `schedule`, optional `check_in_environment`, optional sanitised `data`, and an optional `error` block with the type and a normalised message. It never carries job payload content by default.
- `strelton.monitor(name, schedule=None, environment=None)` returns a `Monitor`. The same object is a context manager and a decorator. Entering captures `in_progress`; leaving captures `ok` or `error` and the duration. A `SystemExit` with a zero or missing code is `ok`; a non-zero code is `error`.
- Decorated sync and async functions are supported. The monitor never swallows the job exception.
- `strelton run <script> [args]` and `strelton run -m module [args]` initialise from the configured DSN, run the target with `runpy` in the same interpreter, wrap it in a check-in, capture an unhandled crash, flush and close, and return the script exit code. The same launcher is available as `python -m strelton.run` and the `strelton-run` console script.
- `capture_event(event)` is the generic public entry used by check-ins. It returns `None` before `init` and never raises for a normal event.
- The launcher is the supported auto-init path. No `.pth` file or `sitecustomize` hook is installed.

## Consequences and limits

- The check-in field names and the `job` event type are provisional until the cloud wire contract is confirmed.
- `strelton run` executes in the same process so the target sees the real `sys.argv`, imports and working directory. A script that mutates global state can affect the launcher, but the launcher owns the process and exits after it.
- The target's `SystemExit` is returned as the launcher exit code. An unhandled exception returns 1 after a crash event is sent.
- `strelton run` is not a sandbox and does not isolate imports. It also does not retry a failed job.
- Check-in `data` is sanitised locally; secret redaction still runs in the delivery pipeline.

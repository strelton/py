# ADR-0024 — AWS Lambda Wrapper and Cold-Start Basics

Status: accepted
Date: 2026-12-13

## Context

Workbook P-036 requires an AWS Lambda wrapper, a flush that layers and extensions can use, and basic cold-start phase measurement. Lambda freezes the process after a handler returns, so a queued event can be lost unless the wrapper flushes before returning. The wrapper must also preserve the handler's return value and exception.

## Decision

- `strelton.serverless.is_lambda(env=None)` detects the Lambda runtime from `AWS_LAMBDA_FUNCTION_NAME`, `AWS_LAMBDA_RUNTIME_API` or `LAMBDA_TASK_ROOT`.
- `strelton.lambda_handler` is a decorator and a direct wrapper. It supports sync and async handlers and preserves the handler result and exception.
- The wrapper emits one `lambda_cold_start` event on the first invocation. The event is a `job` check-in with `module_ms`, runtime, function name and safe context fields. It is emitted before the handler runs.
- The wrapper calls `strelton.flush` in a `finally` block after every invocation. `strelton.serverless.flush_lambda(timeout)` is the public helper for layers and extensions that need the same flush.
- The wrapper captures an unhandled exception with `capture_exception` and re-raises it.
- Cold-start measurement starts when `strelton.serverless` is imported, not at process start. `module_ms` is therefore a local approximation that includes import and initialisation work before the first invocation.

## Consequences and limits

- The cold-start event shape is provisional until the cloud wire contract is confirmed.
- The wrapper does not implement the Lambda extension registration API. Layers and extensions can call `flush_lambda` directly.
- A flush timeout that is too short can still lose events when the ingest endpoint is slow. The default is two seconds; callers can override it.
- The wrapper does not retry a failed invocation and does not change the handler's return value.
- `is_lambda` is an environment check, not a guarantee that the process is running under the AWS runtime.

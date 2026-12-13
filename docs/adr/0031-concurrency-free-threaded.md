# ADR-0031 — Concurrency and Free-Threaded Interpreter Support

Status: accepted
Date: 2026-12-13

## Context

Workbook P-051 and D-PRM-009 require free-threaded interpreter support and concurrency drills with no lost counters and no deadlocks. The sandbox runs CPython 3.13 with the GIL enabled; a free-threaded build is not installed.

## Decision

- `strelton.concurrency.threading_facts` reports `free_threaded`, `gil_enabled`, interpreter implementation and version. `gil_enabled` uses `sys._is_gil_enabled` when available and falls back to the `Py_GIL_DISABLED` build configuration.
- `is_free_threaded` returns true only when the interpreter reports that the GIL is disabled.
- `ConcurrentCounter` protects its value with an explicit `threading.Lock`; it does not rely on the GIL for atomicity.
- `run_thread_stress` starts a barrier-synchronised set of worker threads, runs an action for every worker and iteration, records exceptions, joins with a timeout and raises `TimeoutError` when a worker does not finish.
- The concurrency drill stresses event capture, metric counters, logs, sessions and isolation scopes with four worker threads. It checks exact delivery counts, unique request identifiers, no worker errors and bounded elapsed time.
- Shared SDK structures continue to use explicit locks, thread-local or context-local state, or immutable snapshots. The stress drill exercises the observable paths rather than asserting implementation details.

## Consequences and limits

- The drill ran on a GIL-enabled CPython 3.13. A free-threaded build must run the same drill before the item is fully proven.
- The stress test is bounded and does not replace a long soak or a race detector.
- Thread stress cannot prove the absence of every race. It proves exact counts for the exercised paths and no observed deadlock.
- Free-threaded support is implemented through explicit locking and thread-local/context-local state, but the free-threaded interpreter path remains unverified in this environment.

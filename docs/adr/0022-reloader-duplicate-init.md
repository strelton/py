# ADR-0022 — Reloader Detection and Duplicate Initialisation

Status: accepted
Date: 2026-12-13

## Context

Workbook P-042 and PCAP-X27 require defined behavior under Django `runserver`, uvicorn `--reload` and the Flask debug reloader. Those launchers start a watcher parent that imports application code, then a child that actually serves requests. Initialising in both processes creates duplicate events and duplicate background threads. A second explicit `init` in one process has the same risk.

## Decision

- `strelton.reloader.detect_reloader` returns a `ReloaderState` with `kind`, `role`, `should_init` and `reason`.
- Django: `RUN_MAIN=true` is the child; `runserver` without `--noreload` is the parent; `--noreload` disables the reloader.
- Flask/Werkzeug: `WERKZEUG_RUN_MAIN=true` or `WERKZEUG_SERVER_FD` is the child; `flask run` with `FLASK_DEBUG` or `FLASK_ENV=development` is the parent.
- uvicorn: `--reload` with a uvicorn command is the parent when `multiprocessing.parent_process()` is `None`, and the child when it is not.
- `strelton.init` returns `False` in a reloader parent and leaves any existing state untouched. The child initialises normally.
- Every `init` call increments an attempt counter. A call made while state already exists increments a duplicate counter and emits a warning before replacing the state. The previous hooks, logging handler and transport are closed by the existing swap path.
- `strelton.get_init_diagnostics()` returns `attempts`, `duplicates`, `initialized` and the current reloader detection. It is a read-only diagnostic, not a control API.
- Detection is local and heuristic. It uses environment markers and process facts; it does not import Django, Flask or uvicorn.

## Consequences and limits

- A programmatic uvicorn reloader without `--reload` in `sys.argv` is not detected. The process will initialise in both parent and child unless the application guards it.
- A custom launcher that reuses `RUN_MAIN` or `WERKZEUG_RUN_MAIN` for another purpose can be misclassified.
- The second `init` still replaces the prior state. Applications that want strict idempotence should call `init` once, or check `is_initialized()` first.
- Counters are process-local and are not reset by `close`. They describe the life of the interpreter.

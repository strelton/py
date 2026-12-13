# ADR 0057 — Launcher detection and drill matrix

Status: accepted (2026-12-13)

## Context

The SDK must behave correctly under gunicorn, uvicorn, uWSGI, hypercorn and
daphne, including threaded and non-threaded uWSGI workers. Operators need the
effective worker and thread counts without importing every launcher package.

## Decision

`strelton.launchers.detect_launcher` reads `sys.argv` and selected environment
variables, then returns immutable `LauncherFacts` for gunicorn, uvicorn, uWSGI,
hypercorn and daphne. It understands short and long option forms, `--opt=value`,
`GUNICORN_CMD_ARGS` and `UWSGI_ORIGINAL_CMD`. uWSGI without an explicit thread
count is reported as a sync worker; an explicit thread count reports the
`threads` worker class.

The launcher drill starts each real server in a subprocess, sends a request,
and verifies the SDK delivered an event to the local ingest simulator. uWSGI is
exercised both without threads (inline delivery) and with two threads (thread
transport). The drill runs on CPython 3.12 because uWSGI 2.0.31 crashes with
CPython 3.13 threads in this environment.

## Consequences

- Detection is cheap and has no optional imports.
- The drill proves launcher compatibility end to end, not only parsing.
- The uWSGI threaded drill is pinned to Python 3.12; this is recorded as an
  environment limitation, not an SDK limitation.

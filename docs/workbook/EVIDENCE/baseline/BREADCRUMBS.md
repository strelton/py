# Baseline — Breadcrumbs, Logging Bridge and Detection (P-031)

Run 2026-12-13 on CPython 3.13.15.

## Drill

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit breadcrumbs
PASS breadcrumbs (704.9 ms)
```

Probe output:

```
{"bad_message": true, "close_clears": true, "close_uninstalls": true,
 "config_sources": true, "db": true, "explicit": true,
 "facade_breadcrumbs": true, "facade_environment": true, "facade_init": true,
 "facade_release": true, "git": true, "http": true, "install": true,
 "logging": true, "manual": true, "platform": true, "recursion_guard": true,
 "redacted": true, "ring": true, "sdk_log_skipped": true, "uninstall": true}
```

Gate:

```
$ bash tools/verify.sh
conformance: 52 files, 0 problems
All checks passed!
Success: no issues found in 22 source files
```

## Covered

- Manual breadcrumbs are added and redacted. A GitHub token in breadcrumb data is removed; a safe field survives.
- The ring keeps the newest three records when five are added.
- The logging handler records an application log as a `log` breadcrumb and redacts `password=...` text.
- The recursion guard suppresses re-entry; SDK logger records are skipped.
- Uninstalling the handler stops new log breadcrumbs.
- HTTP and database recorders produce `http` and `db` categories.
- Explicit release and environment settings win, with sources recorded.
- Vercel, Netlify, CI, pytest and git metadata detection work, including loose refs, packed refs and a `GIT_COMMIT` file.
- Facade events carry breadcrumbs, the auto-detected release and the auto-detected environment.
- Closing the client clears breadcrumbs and uninstalls the logging handler.

## Limits

- HTTP breadcrumbs are emitted by tracing instrumentation; tracing must be enabled.
- Automatic database and framework breadcrumbs are deferred to the integration wave.
- Container runtime labels are not read directly; platform environment variables are used.
- Breadcrumbs are memory-only and cleared on close.

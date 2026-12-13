# Baseline — Public Facade and Lazy Import Gate (P-027)

Run 2026-12-13 on CPython 3.13.15.

## Drill

```
$ PYTHONPATH=tools python3 -m drillkit facade
PASS facade (694.7 ms)
```

Direct probe output:

```
{"closed": true, "dry_run": true, "early": true, "environment": true,
 "exception": true, "exception_id": true, "flush": true, "handler": true,
 "init": true, "json": true, "late": true, "lazy_after": true,
 "lazy_class": true, "lazy_config": true, "lazy_hooks": true,
 "lazy_transport": true, "lazy_urllib": true, "message": true,
 "message_id": true, "no_dsn": true, "process": true, "release": true,
 "scope": true, "scope_export": true, "sdk": true, "version": true}
```

## Covered

- `import strelton` does not load transport, hooks, config or `urllib.request`.
- First access to `strelton.Transport` loads the transport module.
- `init` without a DSN returns `False`; capture before init returns `None`.
- `init` builds state, installs hooks and returns `True`.
- Captured messages carry event id, scope, environment, release, SDK version and process identity.
- Captured exceptions carry `event_type=exception` and an event id.
- `configure_scope` values reach events.
- `flush` and `close` work; capture after close returns `None`.
- Dry run counts events but sends nothing to the server.
- A user handler sees the same enriched events as the transport.
- Events are JSON serialisable.

## Limits

- Facade state is process-wide (ADR-0013).
- Sampling is applied in the pipeline; see `FINGERPRINT.md` (P-016, P-017).

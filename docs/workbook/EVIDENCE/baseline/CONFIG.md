# Baseline — Typed Config and Dry Run (P-023)

Run 2026-12-13 on CPython 3.13.15.

## Drill

```
$ PYTHONPATH=tools python3 -m drillkit config
PASS config (60.5 ms)
```

Direct probe output:

```
{"connection": true, "debug": true, "defaults": true, "dry_run": true,
 "enabled": true, "environment": true, "init": true, "inspect": true,
 "invalid_perf": true, "invalid_rate": true, "log_level": true,
 "logger": true, "no_connection": true, "no_key": true, "perf": true,
 "process_model": true, "queue_dir": true, "rate": true, "region": true,
 "release": true, "service": true}
```

## Covered

- Every stable `STRELTON_*` setting maps to a typed field.
- Sample rate, log level, process model, performance mode and init mode validate.
- Invalid rate and invalid performance mode raise `ConfigError`.
- The debug logger uses the requested level.
- The inspector returns version, redacted config and process facts.
- The serialised inspector output contains no key.
- A config with no DSN has no connection and stays enabled by default.
- The transport dry-run mode counts sends and delivers nothing.

## Limits

- Dry-run wiring into the facade arrives in P-027.

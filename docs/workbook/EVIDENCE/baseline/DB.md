# Baseline — Database Spans (P-048)

Run 2026-12-13 on CPython 3.13.15.

## Drill

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit db
PASS db (720.0 ms)
```

Probe output:

```
{"async_redis": true, "asyncpg": true, "asyncpg_span": true,
 "db_span": true, "django": true, "django_span": true,
 "emit_duration": true, "error_status": true, "fingerprint": true,
 "init": true, "pymongo": true, "pymongo_span": true,
 "redis": true, "redis_span": true, "sanitize": true, "sqlite": true}
```

Gate:

```
$ bash tools/verify.sh
conformance: 75 files, 0 problems
All checks passed!
Success: no issues found in 34 source files
```

## Covered

- SQL literal and parameter sanitisation, including comments, dollar quotes, hex, named, positional and format parameters.
- Stable statement fingerprints across different literal values.
- A `db_span` with sanitised statement and fingerprint.
- Real sqlite3 execution through the DB-API proxy; no parameter values appear in span output.
- Asyncpg-style `fetch` spans.
- Django execute-wrapper spans with the connection alias.
- pymongo filter-key statements without values.
- Sync and async redis command spans without argument values.
- Duration enrichment and error status.

## Limits

- Sanitisation is heuristic rather than a full SQL parser.
- SQLAlchemy is optional and was not exercised in this environment.
- Mongo and redis statements omit values by design.
- Database spans require tracing to be enabled.

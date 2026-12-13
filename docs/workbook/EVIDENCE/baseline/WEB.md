# Baseline — WSGI and ASGI Wrappers (P-026)

Run 2026-12-13 on CPython 3.13.15.

## Drill

```
$ PYTHONPATH=tools python3 -m drillkit web
PASS web (143.1 ms)
```

Direct probe output:

```
{"asgi_error": true, "asgi_framework": true, "asgi_messages": true,
 "asgi_method": true, "asgi_no_query": true, "asgi_path": true,
 "asgi_status": true, "body_untouched": true, "isolated": true,
 "json": true, "lifespan": true, "no_query": true, "request_id": true,
 "wsgi_error": true, "wsgi_framework": true, "wsgi_method": true,
 "wsgi_path": true, "wsgi_status": true}
```

## Covered

- WSGI status is captured through `start_response`; method, path and framework are recorded.
- The `wsgi.input` body stream is untouched.
- WSGI exceptions are captured and re-raised.
- ASGI status is captured through `send`; method, path and framework are recorded.
- The ASGI `receive` callable is never called, so bodies are untouched.
- ASGI exceptions are captured and re-raised.
- Lifespan scopes pass through without an event.
- Handler failures are isolated.
- Query strings never appear in events.
- Events are JSON serialisable.

## Limits

- Paths may contain identifiers; redaction is P-014.
- Framework labels are explicit, not detected (ADR-0012).

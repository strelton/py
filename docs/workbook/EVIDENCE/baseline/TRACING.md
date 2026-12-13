# Baseline — Tracing Core and HTTP Instrumentation (P-030)

Run 2026-12-13 on CPython 3.13.15.

## Drill

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit tracing
PASS tracing (1212.7 ms)
```

Direct probe output:

```
{"asgi": true, "config": true, "context": true, "core": true,
 "decorators": true, "disabled": true, "error": true, "facade": true,
 "http": true, "optional": true, "patched": true,
 "propagation": true, "wsgi": true}
```

Optional-client run in a temporary virtual environment:

```
requests 2.34.2
urllib3 2.8.0
httpx 0.29.0
aiohttp 3.14.5

$ PYTHONPATH=packages/strelton/src:tools /tmp/strelton-http-venv/bin/python tools/drills/tracing_drill.py
{"asgi": true, "config": true, "context": true, "core": true,
 "decorators": true, "disabled": true, "error": true, "facade": true,
 "http": true, "optional": true, "patched": true,
 "propagation": true, "wsgi": true}
```

The temporary environment is not part of the repository and no optional client is a core dependency.

## Covered

- Transactions and child spans keep the trace id, set the parent span id, carry attributes and links, and serialise as `type=span`.
- A finished child restores the parent as the current span.
- W3C `traceparent`, `tracestate` and percent-encoded baggage parse correctly. Invalid traceparents are rejected.
- B3 single-header and X-B3 headers parse, including a not-sampled flag. 64-bit B3 trace ids are normalised to 128 bits.
- Outgoing headers carry W3C, B3 and baggage; baggage survives a round-trip.
- Sync and async decorators create spans without changing return values.
- WSGI server spans continue incoming context and record status 201 as ok.
- ASGI server spans use the templated route, continue incoming context and record status 204 as ok.
- An exception in a WSGI app marks the server span error and the request event still carries the exception snapshot.
- urllib and http.client calls produce outgoing spans with propagation headers, status 200 ok and status 503 error.
- The span name and attributes omit the query string, so a token in the query does not reach the span.
- `STRELTON_TRACING` and `STRELTON_TRACES_SAMPLE_RATE` reach typed config and its redacted inspector.
- Disabling tracing installs no current span and emits no span.
- The public facade `init(tracing=True)` delivers a span through the local ingest server exactly once; the SDK transport itself creates no span.
- `instrument_http()` reports the http.client patch.
- With requests, urllib3, httpx and aiohttp installed, each client produces an outgoing span.

## Limits

- Instrumentation is process-wide and has no unpatch operation (ADR-0015).
- Optional clients imported after `init` require `strelton.instrument_http()`.
- Nested clients such as requests over urllib3 can produce nested client spans.
- No exporter, tail sampling or error-biased sampling yet.
- Query strings, headers, cookies and bodies are not captured.
- No performance claim is made here; the span and instrumented-call budgets are measured in the performance wave.

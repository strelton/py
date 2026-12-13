# ADR-0015 — Tracing Core, Propagation and HTTP Instrumentation

Status: accepted
Date: 2026-12-13

## Context

Workbook P-030 requires spans and transactions (PCAP-T01), W3C trace context and baggage with B3 compatibility (PCAP-T02), WSGI and ASGI server spans with templated routes (PCAP-T06), and outgoing HTTP spans for urllib, http.client, requests, urllib3, httpx and aiohttp (PCAP-T07). The core wheel stays pure Python with no runtime dependencies, and integrations may only auto-enable when the instrumented library is already imported (R-3, R-8).

## Decision

- `strelton/tracing.py` owns `Span`, `TraceContext`, span creation, sampling, a span sink and instrumentation. `strelton/__init__.py` re-exports the stable surface lazily.
- A span has a trace id, span id, optional parent, name, op, status, status message, attributes, links, timestamps, baggage and tracestate. Attributes and links are bounded; values pass through the safe-value sanitiser.
- `start_transaction` creates a root or continued trace. `start_span` creates a child of the current span, or a transaction when there is no current span. The current span lives in a `ContextVar`, so sync, async and thread propagation follow the scope rules already used by the SDK.
- `trace` decorates sync and async functions. It uses the current span as parent and does not alter the wrapped signature.
- Sampling is deterministic from the trace id and inherited by children. A trace context's sampled flag wins. Tracing disabled means no current span is installed and no span is emitted.
- Incoming propagation accepts W3C `traceparent` and `tracestate`, W3C `baggage`, the B3 single header and X-B3 headers. Invalid trace or span ids are rejected. B3 64-bit trace ids are left-padded to 128 bits. Baggage keys and values are percent-decoded on input and percent-encoded on output.
- Outgoing propagation emits `traceparent`, `b3`, `x-b3-traceid`, `x-b3-spanid`, `x-b3-sampled`, `tracestate` when present and `baggage` when present.
- `http.client.HTTPConnection.request` and `getresponse` are patched once. This covers urllib without a second urllib patch. Optional clients are patched only when their modules are already imported; `instrument_http()` can be called again after importing one later.
- Instrumented calls use the URL scheme, host, port and path only. Query strings, headers and bodies are not captured. The outgoing request still receives its original query string and body.
- The SDK's own transport wraps its `urlopen` call in an HTTP-tracing suppression context, so delivery never creates spans or recurses.
- `WSGIMiddleware` and `ASGIMiddleware` create server spans, continue incoming trace context, record method, path, route where ASGI supplies one, status code and duration. HTTP 5xx marks the span error; other non-zero statuses mark it ok. The existing request event is unchanged.
- `init(tracing=..., traces_sample_rate=...)` writes `STRELTON_TRACING` and `STRELTON_TRACES_SAMPLE_RATE`, configures tracing, installs the span sink and instruments HTTP. `close()` removes the sink and disables tracing. `Config` exposes both settings in its redacted inspector.
- The drill covers span parenting and links, W3C/B3/baggage parsing, propagation round-trips, sync and async decorators, WSGI and ASGI spans, templated ASGI routes, error status, urllib and http.client spans, disabled tracing, config parsing and the public facade. Optional clients are drilled in a separate environment when installed.

## Consequences and limits

- Instrumentation is a process-wide monkeypatch. It is idempotent but has no unpatch operation yet.
- Optional clients imported after `init` need an explicit `instrument_http()` call.
- Stacked clients can produce nested client spans, for example requests over urllib3. Both calls are real HTTP calls, but the duplicate shape is not yet collapsed.
- There is no OpenTelemetry exporter, tail sampling or error-biased sampling yet. Those belong to later waves.
- Query strings, headers, cookies and bodies are deliberately absent from span data. This avoids leaking identifiers and secrets but limits debugging detail.
- No performance claim is made for P-030. The workbook budgets for spans and instrumented calls are measured in the performance wave.

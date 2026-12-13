# ADR-0039 — Local Development Server v0 and Inspector

Status: accepted
Date: 2026-12-13

## Context

Workbook P-040 and section 8.5 require a local ingest server with a browser inspector, strict validation, failure injection and replay, bound to loopback with a random token.

## Decision

- `LocalServer` binds a loopback address only and refuses other hosts. It generates a random token unless one is supplied.
- The local store is bounded (default 500 entries) and thread-safe. Entries keep the payload, an identifier, receipt time and a summary.
- `POST /__ingest` accepts JSON objects with a supported `type`, validates envelopes recursively, rejects bodies over 1 MiB and records accepted payloads.
- `GET /api/events` returns summaries, `GET /api/events/<id>` returns the payload and `GET /api/events/<id>/explain` returns the event explanation. `GET /api/findings` returns finding and performance payloads.
- `POST /__fault` sets `ok`, `status500`, `status429`, `slow` or `close`. Faults apply to ingestion.
- `POST /__replay` accepts a captured list or an `events` object and records each valid payload.
- `POST /__clear` empties the store.
- `GET /` serves a dependency-free inspector page. It reads the token from the query string, lists events and shows the selected payload. `GET /__health` is unauthenticated.
- All other endpoints require the `X-Strelton-Token` header or a `token` query parameter, compared in constant time.

## Consequences and limits

- The inspector shows raw payloads and the explain JSON. It does not yet provide separate traces, logs, metrics, jobs or performance tabs, a redaction diff or a host-agent link.
- The local server is a development tool. It is not a replacement for the cloud contract or its retention and access controls.
- The store is in memory and is lost on stop.

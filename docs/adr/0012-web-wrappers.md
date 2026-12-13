# ADR-0012 — WSGI and ASGI Wrappers

Status: accepted
Date: 2026-12-13

## Context

Workbook 3.12 requires generic WSGI and ASGI wrappers. Request bodies are never read. Each request gets an isolation scope, framework detection and response status capture.

## Decision

- `strelton.web` exposes `WSGIMiddleware`, `ASGIMiddleware`, `wsgi_middleware` and `asgi_middleware`.
- Each request opens an isolation scope with `request_id`, `http_method` and `http_path`.
- WSGI wraps `start_response` to record the status. ASGI wraps `send` to record the `http.response.start` status.
- The WSGI `wsgi.input` stream and the ASGI `receive` callable pass through untouched. Request bodies, headers and query strings are never read or captured.
- Exceptions are captured with `capture_exception` and re-raised. The request event still carries status and duration.
- Events go to a handler. Handler failures are swallowed.
- Non-HTTP ASGI scopes such as lifespan and websocket pass through without an event.

## Consequences and limits

- Paths are captured as-is. Query strings and headers are excluded, but paths may contain identifiers. Redaction arrives in P-014.
- The wrapper is framework-neutral. `framework` is a label, not detection. Framework-specific adapters arrive in P-038.
- Streaming responses are forwarded unchanged; only the start message is inspected.

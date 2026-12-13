# ADR-0038 — Litestar, Quart, Sanic, Falcon, Bottle, Pyramid, Tornado and aiohttp

Status: accepted
Date: 2026-12-13

## Context

Workbook P-050 requires framework coverage beyond Django, Flask, FastAPI and Starlette: Litestar, Quart, Sanic, Falcon, Bottle, Pyramid, Tornado and the aiohttp server.

## Decision

- `strelton.frameworks.detect_framework` reports the first supported framework present in `sys.modules`.
- Litestar, Quart and Sanic use the existing ASGI middleware with the framework name attached.
- Falcon, Bottle and Pyramid use the existing WSGI middleware.
- aiohttp uses a native middleware factory that accepts `(request, next_handler)`, preserves the response, records status, duration and exceptions, and emits the same request event shape.
- Tornado uses a handler-method wrapper that reads `request_handler.request`, records method, path, status, duration and exceptions, and can decorate `get`, `post` or other handlers.
- `instrument_framework` dispatches by name. All adapters accept an optional handler and tracing override.
- Request events use the existing `type=request` shape with framework, request id, method, path, status and duration. No headers, cookies or bodies are emitted.

## Consequences and limits

- The adapters were drilled with fake WSGI, ASGI, aiohttp and Tornado request objects, not installed framework applications.
- Falcon's ASGI mode is not separately covered; the WSGI wrapper is used.
- The Tornado adapter wraps handler methods, not a complete Tornado application lifecycle.
- Framework versions are not attached to the request event yet.

# ADR 0056 — Core framework integrations

Status: accepted (2026-12-13)

## Context

The first web wrappers covered generic WSGI and ASGI plus a set of secondary
frameworks. The workbook requires first-class Django, Flask, FastAPI and
Starlette integration with request events and trace continuation.

## Decision

`strelton.frameworks` treats Django and Flask as WSGI frameworks and FastAPI
and Starlette as ASGI frameworks. `instrument_framework` dispatches all four
through the existing `WSGIMiddleware` and `ASGIMiddleware`. Named helpers
(`django_instrument`, `flask_instrument`, `fastapi_instrument`,
`starlette_instrument`) are provided for readable application code.

The core names are exported as `CORE_FRAMEWORKS`, `CORE_WSGI_FRAMEWORKS` and
`CORE_ASGI_FRAMEWORKS`; they are part of `SUPPORTED_FRAMEWORKS`.

## Consequences

- Django and Flask share the WSGI error and status path.
- FastAPI and Starlette share the ASGI error and status path.
- The integration drill exercises real framework applications, not only
  synthetic WSGI/ASGI callables.
- Streaming, websockets and long-running production servers remain outside the
  drill.

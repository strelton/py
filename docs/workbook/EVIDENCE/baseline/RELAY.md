# Browser relay baseline

Date: 2026-12-13T16:39:07Z
Item: P-037
Drill: `PYTHONPATH=packages/strelton/src:tools python3 -m drillkit relay`

## Result

```text
PASS relay
{"asgi": true, "direct": true, "django": true, "empty": true, "fastapi": true,
 "flask": true, "forwarded": true, "headers": true, "method": true,
 "origin": true, "rate": true, "size": true, "starlette": true, "wsgi": true}
```

## Coverage

- Direct relay accepts a valid origin and forwards to `/api/<project>/envelope`.
- Foreign origins return 403; non-POST returns 405; empty bodies return 400; bodies over the limit return 413; excess requests from one client return 429.
- Cookies and authorization headers are stripped. `X-Strelton-Relay` is present and `X-Strelton-Key` is redacted in the recorded evidence.
- Real ASGI, WSGI, Django, Flask, FastAPI and Starlette adapters each return 202 after the ingest simulator accepts the forwarded envelope.
- Wizard detection reports `javascript: true` for `package.json` and front-end marker files; `wizard plan --relay` adds `strelton_relay.py`.

## Assumption

The JavaScript workbook section 13.7 is not in this workspace. The implemented relay rules are the conservative subset listed in ADR 0054. Confirm the exact upstream header allowlist before production use.

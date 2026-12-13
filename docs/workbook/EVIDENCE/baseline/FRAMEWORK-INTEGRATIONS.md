# Baseline — Core framework integrations (P-032)

Run 2026-12-13 on CPython 3.13.15 with Django 6.1.4, Flask 3.1.3,
FastAPI 0.168.0 and Starlette 1.10.0.

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit framework-integrations
PASS framework-integrations (671.7 ms)
```

```
{"asgi_fastapi": true, "asgi_starlette": true, "error": true, "events": true,
 "helpers": true, "real_django": true, "real_events": true,
 "real_fastapi": true, "real_flask": true, "real_starlette": true,
 "registry": true, "wsgi_django": true, "wsgi_flask": true}
```

## Covered

- Django and Flask WSGI requests through real framework applications.
- FastAPI and Starlette ASGI requests through real applications.
- Error paths: Django and Flask return 500; FastAPI and Starlette propagate the
  exception after the middleware records it.
- Every request emits one event with framework name and non-negative duration.

## Limits

- Streaming, websockets and long-running production servers are outside this
  drill.

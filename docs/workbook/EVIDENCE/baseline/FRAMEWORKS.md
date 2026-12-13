# Baseline — Additional Frameworks (P-050)

Run 2026-12-13 on CPython 3.13.15.

## Drill

```
$ PYTHONPATH=packages/strelton/src:tools python3 tools/drills/frameworks_drill.py
{"aiohttp": true, "detect": true, "error": true, "events": true,
 "real_aiohttp": true, "real_bottle": true, "real_events": true,
 "real_falcon": true, "real_litestar": true, "real_pyramid": true,
 "real_quart": true, "real_sanic": true, "real_tornado": true,
 "tornado": true, "tornado_factory": true, "wsgi_bottle": true,
 "wsgi_falcon": true, "wsgi_pyramid": true}
```

## Covered

- Detection of a supported framework from a module list.
- WSGI wrapping for Falcon, Bottle and Pyramid with a real request event.
- ASGI wrapping for Litestar and Quart with a real request event.
- Native aiohttp middleware with a real aiohttp test server.
- Native Tornado handler wrapper with a real Tornado application.
- Native Sanic request/response middleware with a real Sanic test server.
- Error path records status 500 and the exception type.
- Events cover all eight framework names with non-negative durations.

## Not proven

- Long-running production servers, websockets and streaming responses are outside this drill.

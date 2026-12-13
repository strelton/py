# Baseline — Additional Frameworks (P-050, PARTIAL)

Run 2026-12-13 on CPython 3.13.15.

## Drill

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit frameworks
PASS frameworks (158.3 ms)
```

Probe output:

```
{"aiohttp": true, "detect": true, "error": true, "events": true,
 "tornado": true, "tornado_factory": true, "wsgi_bottle": true,
 "wsgi_falcon": true, "wsgi_pyramid": true}
```

Gate:

```
$ bash tools/verify.sh
conformance: 93 files, 0 problems
All checks passed!
Success: no issues found in 44 source files
```

## Covered

- Detection of a supported framework from a module list.
- WSGI wrapping for Falcon, Bottle and Pyramid with a real request event.
- ASGI wrapping for Litestar, Quart and Sanic with a real request event.
- aiohttp middleware returns the response and records the request.
- Tornado handler wrapper returns the handler result and records the request.
- Error path records status 500 and the exception type.
- Events cover all eight framework names with non-negative durations.

## Not proven

- No real framework package was installed; fake WSGI, ASGI, aiohttp and Tornado objects were used.
- Falcon ASGI mode and a complete Tornado application lifecycle are not covered.

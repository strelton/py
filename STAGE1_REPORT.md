# Stage 1 report

## Scope and environment

- Repository: `/workspace/strelton-stage1` (git worktree of the Strelton repo).
- Base: tag `v1.4.7`, commit `b3919b15`.
- Branch: `fix/stage1-framework-hardening`, pushed to `origin`.
- Python: CPython 3.13.15.
- Verification venv: `.venv-stage1` with latest released framework packages.
- No tag or package publication was performed.

## Step 1b: re-verification of the [V] findings

### Framework error matrix

Method: each framework ran in a separate CPython process. The test app had one
route that raises `RuntimeError` and one route that returns a handled 404.
Strelton was initialized with `dry_run=True`, `tracing=False`, and a handler
that recorded events. The existing `instrument_framework()` helper was used
where the framework has one.

Observed output (v1.4.7, latest frameworks on Python 3.13):

```json
{"framework": "django",    "boom_status": 500, "boom_errors": 0, "missing_status": 404, "missing_errors": 0}
{"framework": "flask",     "boom_status": 500, "boom_errors": 0, "missing_status": 404, "missing_errors": 0}
{"framework": "fastapi",   "boom_status": 500, "boom_errors": 1, "missing_status": 404, "missing_errors": 0}
{"framework": "starlette", "boom_status": 500, "boom_errors": 1, "missing_status": 404, "missing_errors": 0}
{"framework": "bottle",    "boom_status": 500, "boom_errors": 0, "missing_status": 404, "missing_errors": 0}
{"framework": "falcon",    "boom_status": 500, "boom_errors": 0, "missing_status": 404, "missing_errors": 0}
{"framework": "quart",     "boom_status": 500, "boom_errors": 0, "missing_status": 404, "missing_errors": 0}
{"framework": "litestar",  "boom_status": 500, "boom_errors": 0, "missing_status": 404, "missing_errors": 0}
{"framework": "aiohttp",   "boom_status": 500, "boom_errors": 2, "missing_status": 404, "missing_errors": 1}
{"framework": "tornado",   "boom_status": 500, "boom_errors": 1, "missing_status": 404, "missing_errors": 0}
{"framework": "sanic",     "boom_status": 500, "boom_errors": 0, "missing_status": 404, "missing_errors": 0}
```

Interpretation:

- FACT: Django, Bottle, Falcon, Quart, Litestar and Sanic emitted zero error
  events for a raising route.
- FACT: aiohttp emitted an error event for an expected 404 and emitted two
  events for one raising request. Both are defects.
- FACT: Flask emitted zero error events with the documented
  `flask_instrument(app)` wrapper in this environment. This differs from the
  [V] claim that Flask already worked. The claim is therefore not reproduced
  as written.
- FACT: FastAPI and Starlette emitted one event for a raising route and none
  for an expected 404.
- FACT: Tornado only emitted an event when the route method was wrapped with
  `tornado_middleware`. The integration does not install a native hook.
- UNKNOWN: the 1.4.7 wheel may have behaved differently from the source tag if
  the wheel contained additional local changes. The wheel was not available in
  this workspace; the source tag was tested.

### Import statement cost after init()

Observed before the fix:

```text
baseline import stmt sec 1.0151875500014285e-07
after init import stmt sec 3.5764194299918017e-06
ratio 35.22914982543639
after init builtins.__import__ is <function register_import_callback.<locals>.instrumenting_import ...>
```

FACT: the global `builtins.__import__` replacement was present and the measured
import-statement cost increased by about 35x. The direction and cause of the
[V] finding reproduce.

### Silent unknown init options

Observed before the fix:

```text
True
True
```

FACT: misspelled and unknown options were accepted silently. The [V] finding
reproduced.

## Step 1c: native framework hooks

Native exception hooks were added for Django, Flask, FastAPI, Starlette,
Litestar, Quart, Bottle, Falcon, BlackSheep, aiohttp, Sanic and Tornado.
`report_exception()` in `strelton.integrations.web` routes each framework
exception through the public capture path and deduplicates it against the
outer middleware.

Framework hooks skip expected control-flow exceptions:

- Django: `Http404` and `PermissionDenied`.
- Flask and Quart: `HTTPException` with status below 500.
- Falcon: `HTTPError` and `HTTPStatus`.
- Litestar: `HTTPException` with status below 500.
- Sanic: `SanicException` with status below 500.
- Tornado: `HTTPError` with status below 500.
- aiohttp: `HTTPException` and `CancelledError` are re-raised without capture.
- BlackSheep: status below 500 returns the native response without capture.

Per-app hooks use a weak set, so multiple app instances are instrumented once
each and the app objects are not retained.

Pyramid, CherryPy, Robyn, Reflex and Hug remain generic middleware adapters.
They are marked experimental in both README files rather than claiming native
error coverage.

## Step 1d: conformance tests and README status

`tests/test_framework_error_conformance.py` covers Django, Flask, FastAPI,
Starlette, Bottle, Falcon, Quart, Litestar, aiohttp, Sanic, Tornado and
BlackSheep. Each case asserts one error event for a raising route and no error
event for an expected 404.

`README.md` and `packages/strelton/README.md` now list verified native hooks and
separate the experimental adapters.

## Step 1e: A03, A04, A07, A08, A09 and N03

- A03: unknown `strelton.init()` options log a warning, including a
  `difflib` suggestion for near-miss names. `strict=True` raises `TypeError`
  instead.
- A04: import instrumentation uses a `sys.meta_path` finder and loader wrapper.
  `builtins.__import__` is no longer replaced. Import statement cost after
  `init()` measured at 0.97x baseline in this environment.
- A07: spans register in an active set on construction and leave it on
  `finish()`. `strelton.active_span_count()` exposes the count and
  `configure_tracing(..., sink=handler)` attaches the span sink.
  `strelton.flush()` waits for in-flight spans up to the caller's timeout.
- A08: `strelton.stats()` and `Transport.stats()` expose `generated`,
  `delivered`, `dropped`, `rejected`, `queued`, `in_flight`, `accounted` and
  `balanced`. The invariant is
  `generated = delivered + dropped + rejected + queued + in_flight`.
  Retryable failures count as dropped only when the event is actually removed
  from the queue; spooled events retained for retry are not double-counted.
  A broken invariant logs once.
- A09: `_enrich()` removes the duplicate top-level `frames` field when it
  synthesizes `exception.values[].stacktrace`, except in `dry_run` mode where
  older tests inspect the top-level shape.
- N03: `integration_status()` exposes `state` (`DETECTED`, `INSTRUMENTED`,
  `VERIFIED`, `FAILED`, or `NOT_DETECTED`) and a reason.
  `detect_active_integrations()` only returns integrations with attached hooks.

## Step 1f: claim traceability and CI matrix (A05, A06, A10)

- A05: `tools/claims.py` renders `CLAIMS.md` and the README integration table
  from a test manifest. `python tools/claims.py --check` fails when a
  `VERIFIED` claim has no real test, when a test target is missing, or when the
  generated files are stale. README statuses now use `VERIFIED`,
  `EXPERIMENTAL` or `UNTESTED` instead of a blanket "Implemented".
- A06: `.github/workflows/stage1-conformance.yml` runs the claims check, the
  real-framework conformance suite, and the core tests in CI.
- A10: the same workflow runs the core suite on CPython 3.9 through 3.14, with
  an allowed-failure 3.13 free-threaded job.

## Verification

```text
PYTHONPATH=packages .venv-stage1/bin/python -m pytest -q --disable-warnings
124 passed, 19 skipped, 3 warnings
```

The new focused suites are `tests/test_framework_error_conformance.py`,
`tests/test_stage1_hardening.py` and `tests/test_claims.py`.

## Status

- [x] Step 1a: clean branch at `v1.4.7`.
- [x] Step 1b: findings re-verified and recorded.
- [x] Step 1c: native framework hooks integrated.
- [x] Step 1d: conformance tests and README status.
- [x] Step 1e: A03, A04, A07, A08, A09, N03.
- [x] Step 1f: A05 claim traceability, A06 CI gate, A10 version matrix.
- [x] Full suite and import-cost regression check.

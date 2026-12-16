# Stage 2 report

## Scope and environment

- Repository: `/workspace/strelton-stage1` (git worktree of `/workspace/project`).
- Branch: `stage2-complete`.
- Python: CPython 3.13.15.
- Verification venv: `.venv-stage1`.
- No tag or package publication was performed.

Stage 2 means zero-configuration capture and a verifiable installation. The
acceptance items were A02, D01, D05, J01, J02, J04 and J05.

## A02: zero-code auto-instrumentation

`strelton.init()` now installs framework hooks by default for Django, Flask,
FastAPI, Starlette, Celery and SQLAlchemy. `default_integrations=False`,
`auto_instrument=False` and `disabled_integrations=[...]` turn the behaviour
off per integration.

- Django wraps `django.core.wsgi.get_wsgi_application` and
  `django.core.asgi.get_asgi_application`.
- Flask wraps `Flask.wsgi_app`.
- FastAPI wraps `FastAPI.build_middleware_stack`.
- Starlette wraps `Starlette.build_middleware_stack`.
- Celery and SQLAlchemy install their existing native hooks.

Each wrapper carries a `_strelton_auto` marker. The marker is what
`strelton verify` checks, so a green framework stage means the application is
actually patched, not merely that an integration is registered.

Regression fixed during Stage 2: when Django was already imported before
`strelton.init()`, the installer imported `django.core.asgi` while holding the
installer lock. The import callback re-entered the same non-reentrant lock and
deadlocked the process. The installer now reserves the integration name before
importing submodules and releases the reservation if installation fails.
`tests/test_zero_code_auto.py::test_init_after_django_import_does_not_deadlock`
covers this.

`strelton init --framework flask --root .` plans and applies the import and
`strelton.init()` call, then verifies the result. The zero-config test asserts
the file rewrite and the verify result.

## D01: `strelton verify`

`strelton verify` runs a real event pipeline and reports one stage per check:

1. `config`: parse the DSN and show project, origin, key prefix and environment.
2. `init`: initialise the SDK.
3. `framework`: optional; check installation, registry state and the real
   `_strelton_auto` marker.
4. `error`: capture an exception.
5. `message`: capture a message.
6. `log`: capture a log record.
7. `metric`: emit a counter.
8. `trace`: start a transaction and a child span.
9. `transport`: flush and require delivery unless the run is a dry run.

Human output is one `[ok]` or `[FAIL]` line per stage with a `fix:` line for
failures. JSON output is available with `--json`. The command exits 0 on PASS
and 1 on FAIL.

## D05: policy-compliant Sentry migration

A Sentry runtime shim would claim drop-in compatibility with another vendor.
`agent.md` forbids that outside a clearly labelled importer or dual-send mode.
Stage 2 therefore ships the labelled importer:

```bash
strelton migrate from-sentry --root .          # preview diff
strelton migrate from-sentry --root . --apply  # rewrite with .strelton.bak
```

The importer rewrites imports and `sentry_sdk.<name>` attribute access. It
refuses to write files that use `sentry_sdk.integrations`, `profiler`,
`metrics`, `crons` or `consts`, and it exits non-zero so the call sites are
reviewed. `docs/migration/sentry.md` documents the one-way path and the
OpenTelemetry dual-send alternative. No compatibility claim is made.

## J01: framework conformance

`tests/test_framework_error_conformance.py` covers all 17 README frameworks:

Django, Flask, FastAPI, Starlette, Litestar, Falcon, Pyramid, Quart, Bottle,
CherryPy, Hug, BlackSheep, Robyn, Reflex, aiohttp, Sanic and Tornado.

The tests assert one error event for a raising route, no error event for an
expected 404, route, method, status, framework and release. The 12 native-hook
frameworks and the 5 generic adapters are both exercised.

`tests/test_framework_presence.py` fails when any of the 17 packages is missing
while `STRELTON_REQUIRE_FRAMEWORKS=1`. The CI framework job sets that variable,
so a missing install fails the build instead of silently skipping tests.

## J02: version matrix

`.github/workflows/stage1-conformance.yml` runs the core, hardening, transport
and framework suites on CPython 3.9, 3.10, 3.11, 3.12, 3.13 and 3.14. The
free-threaded 3.13t and 3.14t builds and the 3.15 prerelease are allowed to
fail.

## J04: deterministic ingest simulator

`tools/ingest/simulator.py` accepts `deterministic=True` or
`--deterministic`. In that mode the auth token and record path are fixed and
`received_at` is the event sequence number instead of wall-clock time.
`tests/test_ingest_simulator_deterministic.py` starts two servers, posts the
same two events, and asserts identical sequence, timestamp and payload
snapshots. The `simulator-canary` CI job runs this test together with the event
ID and canary tests.

## J05: canary SDK profiles

`tools/canary_sdks.py` builds eight deterministic profiles: error, message,
transaction, span, log, metric, session and check-in. `tools/canary.py` also
initialises the real SDK, captures a message, checks the required envelope
fields and prints a stable SHA-256 digest. `tests/test_canary.py` runs the
harness twice and asserts the same digest.

## Verification

```text
PYTHONPATH=packages .venv-stage1/bin/python -m pytest -q --disable-warnings
277 passed, 36 skipped

python3 tools/secret_scan.py packages tests tools README.md CLAIMS.md AUDIT_2026-12-13.md docs/migration/sentry.md
secret-scan: 0 finding(s)

python3 tools/claims.py --check
claims ok: 43 integrations checked

python3 tools/conformance.py
conformance: 403 files, 0 problems

uv run --with ruff ruff check .
All checks passed!

uv run --with mypy mypy packages/strelton
Success: no issues found in 247 source files
```

The 36 skips are optional AI, messaging, orchestration and cloud packages that
are not installed in the local venv. The framework presence gate passes when
`STRELTON_REQUIRE_FRAMEWORKS=1` is set.

## Deliberate exclusions

- No Sentry runtime shim or drop-in compatibility claim. The source importer is
  the policy-compliant replacement.
- No Kafka, ClickHouse, Postgres or horizontal backend deployment. Those are
  server architecture items outside the SDK Stage 2 acceptance list.

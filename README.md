# Strelton Python SDK

Strelton is a pure-Python observability SDK for applications, jobs and AI/ML
workloads. It ships with zero runtime dependencies, typed public APIs, a
privacy-first event model and a drill suite that exercises real framework
packages rather than mocks.

- Python 3.9 through 3.13, including free-threaded 3.13
- No runtime dependencies
- Error, message, log, check-in, session, trace, metric and profile events
- Framework integrations for Django, Flask, FastAPI, Starlette, ASGI, WSGI,
  Celery, queues, databases, HTTP clients, gRPC, GraphQL and serverless runtimes
- AI/ML coverage for model serving, GPU health, vector stores, training runs,
  evaluations, budgets, prompt signals and cloud ML jobs
- Privacy controls: redaction, consent, safe values, count-only AI events and
  bounded capture
- Local-first transport with disk queue, retry, circuit breaker and at-exit
  delivery
- Release gate with SBOM, provenance, size table and interpreter matrix

## Install

```bash
pip install strelton
```

Optional framework extras:

```bash
pip install "strelton[django]"
pip install "strelton[fastapi]"
pip install "strelton[celery]"
pip install "strelton[openai]"
```

Strelton supports Python 3.9 and newer. The package is typed and includes
`py.typed`.

## Quick start

```python
import strelton

strelton.init(
    dsn="http://PUBLIC_KEY@127.0.0.1:8000/demo",
    environment="production",
    release="1.2.0",
)

try:
    1 / 0
except ZeroDivisionError as exc:
    strelton.capture_exception(exc)

strelton.capture_message("checkout completed", severity="info")
strelton.flush(2.0)
strelton.close()
```

`init` reads `STRELTON_DSN` when no DSN is passed. `STRELTON_ENABLED=0`
disables delivery. `dry_run=True` builds events without sending them.

## Tracing

```python
import strelton

with strelton.start_transaction("GET /users", op="http.server"):
    with strelton.start_span("db.query", op="db") as span:
        span.set_attribute("db.system", "postgresql")
```

Use `strelton.trace()` as a decorator, `continue_trace(headers)` to continue an
incoming trace and `instrument_http()` to wrap supported HTTP clients.

## Scopes, hooks and attachments

```python
import strelton

strelton.init(
    dsn="https://bra_pub_example@localhost/1",
    before_send=lambda event, hint: event,
    attach_stacktrace=True,
)
strelton.set_tag("service", "checkout")
strelton.set_context("runtime", {"python": "3.13"})
strelton.set_user({"id": "user-1"})
strelton.add_attachment(b"order=42", filename="order.txt")
strelton.capture_message("payment retried", level="warning")
```

Use `new_scope()` or `isolation_scope()` for temporary values, and
`get_current_scope()` to inspect the active scope. `before_breadcrumb` and
`event_scrubber` provide additional filtering hooks.

## Metrics, logs and profiles

```python
import strelton

strelton.metrics.count("requests", 1, attributes={"route": "/users"})
strelton.metrics.distribution("latency", 12.5, unit="ms")
strelton.logger.info("request handled", attributes={"route": "/users"})
strelton.profiler.start_profiler()
try:
    do_work()
finally:
    strelton.profiler.stop_profiler()
```

Sessions use `start_session("application")` and `end_session()`. Trace helpers
include `new_trace()`, `get_traceparent()`, `get_baggage()` and
`set_transaction_name()`.

## Jobs and check-ins

```python
import strelton

with strelton.monitor("nightly-etl", schedule="0 2 * * *"):
    run_etl()
```

`strelton.monitor` is both a context manager and a decorator, and supports sync
and async functions. A non-zero `SystemExit` or an exception records an error
check-in.

Run an existing script or module without editing it:

```bash
STRELTON_DSN="http://PUBLIC_KEY@127.0.0.1:8000/demo" \
  strelton-run -m mypackage.job -- --batch 42
```

The launcher auto-initialises, wraps the target in a check-in, captures an
unhandled crash, flushes on exit and returns the target exit code. It does not
use a `.pth` file or `sitecustomize`.

## CLI

```bash
strelton doctor
strelton manifest
strelton explain <event-id>
strelton sourcebundle --path src --output source.zip
strelton deps inventory
strelton deps audit
strelton wizard detect --root .
strelton coldstart --importtime build/importtime.txt
```

Every command supports `--json`. Run `strelton --help` for the full list.

## Privacy and safety

- Payloads, headers, query strings and bodies are not captured by default.
- Redaction covers secrets, tokens, credentials, regional identifiers and
  high-entropy values.
- Consent categories gate collection; `set_consent` and `withdraw_consent`
  control the active set.
- AI, data and ML events are count-only by default.
- Attachments and stdout/stderr capture are opt-in and bounded.
- No install-time code runs. The package has no runtime dependencies.

## Compatibility

`docs/workbook/COMPAT.md` records the interpreters that imported every runtime
module:

| Interpreter | Status |
|---|---|
| CPython 3.9 | proven |
| CPython 3.10 | proven |
| CPython 3.11 | proven |
| CPython 3.12 | proven |
| CPython 3.13 | proven |
| CPython 3.13 free-threaded | proven |

The probe imports all 212 runtime modules. It does not claim every optional
third-party integration was exercised on every interpreter.

## Repository layout

```text
packages/strelton/        runtime package and domain packages
packages/strelton/core/   config, redaction, stack, manifest, safe values
packages/strelton/observability/  logs, metrics, sessions, tracing, profiling
packages/strelton/runtime/        jobs, queues, deployment, notebooks, ML jobs
packages/strelton/integrations/   frameworks, databases, HTTP, serverless, GUI
packages/strelton/ai/             model serving, GPU, vectors, training, budgets
packages/strelton/ops/            doctor, explain, playbooks, supply chain
tools/                    conformance, drill-kit, release gate, scorecard
docs/adr/                 architecture decisions
docs/workbook/            ledgers, evidence, scorecard, compatibility, final report
vectors/                  shared conformance vectors
```

## Development

```bash
bash tools/verify.sh
PYTHONPATH=packages:tools python3 -m drillkit all
python3 tools/scorecard.py
python3 tools/compat_matrix.py --write
PYTHONPATH=packages:tools python3 tools/final_report.py --write
uv build packages/strelton
python3 tools/release_gate.py --version 1.2.0 --artifacts-dir dist
```

`tools/verify.sh` runs conformance, Ruff and mypy. The drill suite runs each
capability against real code paths and writes evidence under
`docs/workbook/EVIDENCE/drills/`.

## Release

The release gate checks version alignment across the package, `uv.lock`,
drill-kit, changelog and tag, audits wheel and sdist contents, and writes
`docs/release/SIZE.md`, `PROVENANCE.md`, `SBOM.json` and `provenance.json`.
See `docs/adr/0082-release-gate.md` and `docs/adr/0084-v1-release.md`.

## Documentation

- `docs/reference/API.md` — generated public API reference
- `docs/reference/CONFIG.md` — generated configuration catalog
- `docs/reference/INTEGRATIONS.md` — generated integration index
- `docs/workbook/EDGE-CASES.md` — workbook edge cases mapped to drills
- `docs/workbook/SCORECARD.md` — Sentry baseline and execution counts
- `docs/workbook/FINAL-REPORT.md` — counts, gates and evidence index
- `docs/workbook/COMPAT.md` — interpreter matrix
- `docs/workbook/PROGRESS.md` — plan-item ledger
- `docs/adr/` — architecture decisions
- `CHANGELOG.md` — release history

## License

Proprietary. All rights reserved.

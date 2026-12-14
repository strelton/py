# Strelton Python SDK

[![PyPI](https://img.shields.io/pypi/v/strelton.svg)](https://pypi.org/project/strelton/)
[![Python](https://img.shields.io/pypi/pyversions/strelton.svg)](https://pypi.org/project/strelton/)
[![Typed](https://img.shields.io/badge/typing-py.typed-blue.svg)](https://peps.python.org/pep-0561/)

Strelton is a pure-Python observability SDK for applications, background jobs
and AI/ML workloads. It has zero runtime dependencies, typed public APIs, a
privacy-first event model and integrations that are exercised against real
framework packages.

- Python 3.9 through 3.13, including free-threaded 3.13
- No runtime dependencies
- Errors, messages, logs, check-ins, sessions, traces, metrics and profiles
- Framework integrations for Django, Flask, FastAPI, Starlette, ASGI, WSGI,
  Celery, queues, databases, HTTP clients, gRPC, GraphQL and serverless runtimes
- AI/ML coverage for model serving, GPU health, vector stores, training runs,
  evaluations, budgets, prompt signals and cloud ML jobs
- Privacy controls: redaction, consent, safe values, count-only AI events and
  bounded capture
- Local-first transport with disk queue, retry, circuit breaker and at-exit
  delivery

## Requirements

- Python 3.9 or newer
- A Strelton-compatible DSN, or `dry_run=True` for local verification

## Install

Install the wheel from PyPI:

```bash
python -m pip install --upgrade strelton
```

The PyPI artifact is a pure-Python wheel (`py3-none-any`). It works on every
supported Python version and platform and does not need a compiler or native
build tools. `pip` installs the wheel directly.

Optional integrations have extras:

```bash
python -m pip install "strelton[django]"
python -m pip install "strelton[fastapi]"
python -m pip install "strelton[celery]"
python -m pip install "strelton[openai]"
python -m pip install "strelton[apscheduler]"
```

Verify the installation:

```bash
python -c "import strelton; print(strelton.__version__)"
strelton --help
```

## Configure

`strelton.init()` reads `STRELTON_DSN` when no DSN is passed. The DSN format is:

```text
https://PUBLIC_KEY@HOST/PROJECT_ID
```

Runtime ingest keys start with `bra_pub_`, `bra_live_` or `bra_test_`.
Management keys with `bra_pat_` or `bra_sa_` are rejected by `init`.

Set the DSN in the environment rather than committing it:

```bash
export STRELTON_DSN="https://bra_live_your_key@strelton.io/42"
export STRELTON_ENVIRONMENT="production"
export STRELTON_RELEASE="$(git rev-parse --short HEAD)"
```

For a self-hosted endpoint, add its host to the allowlist. The default
allowlist contains `strelton.io`, `*.strelton.io`, `localhost`, `127.0.0.1`
and `::1`:

```bash
export STRELTON_ALLOWED_HOSTS="ingest.example.com,telemetry.example.com"
```

`STRELTON_ALLOWED_HOSTS` extends the default allowlist. The `allowed_hosts`
argument replaces it:

```python
strelton.init(
    dsn="https://bra_live_your_key@ingest.example.com/42",
    allowed_hosts=("ingest.example.com",),
)
```

Then initialise once, as early as possible in the process:

```python
import os
import strelton

strelton.init(
    dsn=os.environ["STRELTON_DSN"],
    environment=os.getenv("STRELTON_ENVIRONMENT", "production"),
    release=os.getenv("STRELTON_RELEASE"),
    traces_sample_rate=0.1,
)
```

`STRELTON_ENABLED=0` disables delivery. `dry_run=True` builds events without
sending them, which is useful in tests and CI.

## Quick start

Capture an exception and a message:

```python
import strelton

try:
    1 / 0
except ZeroDivisionError as exc:
    strelton.capture_exception(exc)

strelton.capture_message("checkout completed", severity="info")
strelton.flush(2.0)
```

Every event is sent through the configured transport. Call `strelton.flush()`
before a short-lived process exits, or use `strelton.close()` to flush and
release resources.

### Local smoke test without a server

```python
import strelton

events = []
strelton.init(
    dsn="https://bra_pub_example@localhost/1",
    dry_run=True,
    handler=events.append,
)

strelton.capture_message("hello from Strelton", severity="info")
strelton.flush(1.0)

assert events, "no event was built"
print(events[0]["message"])
strelton.close()
```

`handler` receives every event before transport. It is a convenient hook for
tests, debugging and local pipelines.

## Errors, logs and breadcrumbs

```python
import strelton

strelton.init(dsn="https://bra_pub_example@localhost/1", dry_run=True)

strelton.set_tag("service", "checkout")
strelton.set_user({"id": "user-1"})
strelton.set_context("runtime", {"python": "3.13"})
strelton.add_breadcrumb(
    message="payment retried",
    category="payment",
    level="warning",
)

strelton.logger.info("request handled", attributes={"route": "/users"})
strelton.capture_message("payment failed", level="error")
```

Use `new_scope()` or `isolation_scope()` for temporary values and
`get_current_scope()` to inspect the active scope. `before_send`,
`before_breadcrumb` and `event_scrubber` provide filtering hooks.

## Tracing

```python
import strelton

strelton.init(dsn="https://bra_pub_example@localhost/1", dry_run=True)

with strelton.start_transaction("GET /users", op="http.server"):
    with strelton.start_span("db.query", op="db") as span:
        span.set_attribute("db.system", "postgresql")
        run_query()
```

`strelton.trace()` works as a decorator, `continue_trace(headers)` continues an
incoming trace, and `instrument_http()` wraps supported HTTP clients. HTTP
server middleware records standard request attributes such as
`http.request.method`, `url.path`, `url.full`, `server.address` and
`user_agent.original`.

## Jobs, cron monitors and check-ins

Use the context manager or decorator form:

```python
import strelton

with strelton.monitor("nightly-etl", schedule="0 2 * * *"):
    run_etl()
```

`strelton.monitor` supports sync and async functions. A non-zero `SystemExit`
or an exception records an error check-in.

The Sentry-compatible cron helpers are also available:

```python
from strelton.crons import MonitorStatus, capture_checkin

check_in_id = capture_checkin(
    monitor_slug="nightly-etl",
    status=MonitorStatus.IN_PROGRESS,
    monitor_config={
        "schedule": {"type": "crontab", "value": "0 2 * * *"},
        "timezone": "UTC",
    },
)

try:
    run_etl()
except Exception:
    capture_checkin(check_in_id, MonitorStatus.ERROR, monitor_slug="nightly-etl")
    raise
else:
    capture_checkin(check_in_id, MonitorStatus.OK, monitor_slug="nightly-etl")
```

For APScheduler, install the extra and register the integration:

```python
import strelton
from strelton.integrations.apscheduler import APSchedulerIntegration

strelton.init(
    dsn="https://bra_pub_example@localhost/1",
    integrations=[APSchedulerIntegration()],
)
```

Jobs with cron or whole-minute interval triggers get automatic in-progress,
ok and error check-ins. Triggers that Sentry Cron monitors cannot express are
skipped instead of guessed.

Run an existing script or module without editing it:

```bash
STRELTON_DSN="https://bra_pub_example@localhost/1" \
  strelton-run -m mypackage.job -- --batch 42
```

The launcher initialises Strelton, wraps the target in a check-in, captures an
unhandled crash, flushes on exit and returns the target exit code. It does not
use a `.pth` file or `sitecustomize`.

## Web frameworks

FastAPI and Starlette use ASGI middleware; Flask and Django use WSGI
middleware. Initialise Strelton before creating or serving the app.

```python
import strelton
from strelton.integrations.frameworks import fastapi_instrument

strelton.init(dsn="https://bra_pub_example@localhost/1")
app = fastapi_instrument(app, tracing=True)
```

```python
from strelton.integrations.frameworks import flask_instrument

app = flask_instrument(app, tracing=True)
```

```python
from strelton.integrations.frameworks import django_instrument

application = django_instrument(application, tracing=True)
```

The middleware captures request context, status and timing without recording
headers, query strings or bodies by default.

## Metrics and profiles

```python
import strelton

strelton.metrics.count("requests", 1, attributes={"route": "/users"})
strelton.metrics.distribution("latency", 12.5, unit="ms")

strelton.profiler.start_profiler()
try:
    do_work()
finally:
    strelton.profiler.stop_profiler()
```

Sessions use `start_session("application")` and `end_session()`. Trace helpers
include `new_trace()`, `get_traceparent()`, `get_baggage()` and
`set_transaction_name()`.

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

## Troubleshooting

**No events arrive**

Check that `STRELTON_DSN` is set and has a valid key prefix, that
`STRELTON_ENABLED` is not `0`, and that `dry_run` is not enabled. Call
`strelton.flush(2.0)` before the process exits.

**Importing an optional integration fails**

Install the matching extra, for example `pip install "strelton[fastapi]"` or
`pip install "strelton[apscheduler]"`. Integrations raise a clear error when
their optional package is missing.

**Wrong version is installed**

```bash
python -m pip install --upgrade --force-reinstall strelton
python -c "import strelton; print(strelton.__version__)"
```

**Check the local configuration**

```bash
strelton doctor --json
```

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

The probe imports every runtime module. It does not claim every optional
third-party integration was exercised on every interpreter.

## Development

```bash
bash tools/verify.sh
PYTHONPATH=packages:tools python3 -m drillkit all
python3 tools/scorecard.py
python3 tools/compat_matrix.py --write
PYTHONPATH=packages:tools python3 tools/final_report.py --write
uv build packages/strelton
python3 tools/release_gate.py --version 1.3.1 --artifacts-dir dist
```

`tools/verify.sh` runs conformance, Ruff and mypy. The drill suite runs each
capability against real code paths and writes evidence under
`docs/workbook/EVIDENCE/drills/`.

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

## Release

The release gate checks version alignment across the package, `uv.lock`,
drill-kit, changelog and tag, audits wheel and sdist contents, and writes
`docs/release/SIZE.md`, `PROVENANCE.md`, `SBOM.json` and `provenance.json`.
See `docs/adr/0082-release-gate.md` and `docs/adr/0084-v1-release.md`.

## License

Proprietary. See `LICENSE`.

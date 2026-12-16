# Strelton

**Pure-Python observability SDK for applications, jobs and AI/ML workloads.**

[![PyPI](https://img.shields.io/pypi/v/strelton.svg)](https://pypi.org/project/strelton/)
[![Python](https://img.shields.io/badge/python-3.9%20%7C%203.10%20%7C%203.11%20%7C%203.12%20%7C%203.13%20%7C%203.14%20%7C%203.15-blue.svg)](https://pypi.org/project/strelton/)
[![Typed](https://img.shields.io/badge/typing-py.typed-blue.svg)](https://peps.python.org/pep-0561/)

Strelton is a lightweight, unified Python observability SDK for applications,
APIs, background jobs, and AI/ML workloads. It combines structured logging,
exception tracking, event collection, application monitoring, performance
metrics, distributed tracing, job check-ins, and AI/ML telemetry behind one
small, typed API.

The core package is pure Python and has no runtime dependencies. Optional
integrations load only when you enable them and the corresponding third-party
package is installed.

## What is Strelton?

Strelton is an in-process SDK. You initialise it once, instrument the code paths
that matter, and send structured events to a Strelton-compatible ingest
endpoint. The SDK owns collection, privacy filtering, local buffering, retry,
and delivery; your application owns the event shape and the decision about what
to capture.

The same API covers:

- application and API errors
- structured logs and breadcrumbs
- request and job traces
- counters, gauges, distributions, and timings
- background job and cron check-ins
- AI/LLM calls, training runs, model serving, GPUs, and vector stores
- operational diagnostics through the `strelton` CLI

## Why Strelton?

- **One SDK for the whole process.** Errors, logs, traces, metrics, jobs, and
  AI telemetry share scopes, trace context, redaction, and transport.
- **Lightweight by default.** The wheel is `py3-none-any`, the core uses only
  the standard library, and heavy integrations are optional.
- **Privacy first.** Redaction is always on. Request bodies, headers, query
  strings, prompts, and local variables are not collected by default.
- **Local-first delivery.** Events are buffered, retried, and flushed on exit;
  a disk queue keeps short-lived processes from losing work.
- **Typed and testable.** Public APIs are typed, `py.typed` is shipped, and
  dry-run capture gives you an event stream in tests and CI.
- **Built for more than web requests.** First-class check-ins, job launchers,
  serverless wrappers, and AI/ML telemetry cover batch and model workloads.

## Core features

| Capability | Public API | Status |
|---|---|---|
| Exception tracking | `capture_exception` | VERIFIED |
| Messages and custom events | `capture_message`, `capture_event` | VERIFIED |
| Structured logs | `capture_log`, `strelton.logger`, stdlib logging bridge | VERIFIED |
| Breadcrumbs and scopes | `add_breadcrumb`, `set_tag`, `set_context`, `set_user`, `new_scope`, `isolation_scope` | VERIFIED |
| Distributed tracing | `start_transaction`, `start_span`, `trace`, `continue_trace`, `instrument_http` | VERIFIED |
| Metrics | `strelton.metrics.count`, `gauge`, `distribution`, `timing` | VERIFIED |
| Profiling | `strelton.profiler.start_profiler`, `stop_profiler`, `current_profiler` | EXPERIMENTAL |
| Sessions | `start_session`, `end_session`, `request_session`, `process_session` | VERIFIED |
| Background jobs | `monitor`, `capture_check_in`, `capture_checkin` | VERIFIED |
| Web frameworks | Django, Flask, FastAPI, Starlette, ASGI, WSGI, aiohttp, Sanic, Tornado | VERIFIED for native hooks; EXPERIMENTAL for middleware-only adapters (see table) |
| Job and queue integrations | Celery, APScheduler, RQ, Dramatiq, Huey, ARQ, Kafka, RabbitMQ | EXPERIMENTAL, optional |
| Data integrations | DB-API, SQLite, psycopg, PyMySQL, asyncpg, SQLAlchemy, Django ORM, pymongo, Redis | VERIFIED for SQLite; EXPERIMENTAL for the rest, optional |
| Serverless | AWS Lambda, Azure Functions | EXPERIMENTAL |
| AI/ML telemetry | PyTorch, TensorFlow and JAX runtime facts, AI clients, model serving, GPU health, vector stores, training runs, evaluations, budgets, prompt signals, cloud ML jobs | VERIFIED, optional |
| Plotting | Matplotlib figure save/show spans and plot events | VERIFIED, optional |
| Custom services | `start_span`, `trace`, `instrument_http` for protocols without a dedicated adapter | VERIFIED |
| Operations | `strelton doctor`, `manifest`, `explain`, `deps inventory`, `deps audit`, `sourcebundle`, `wizard`, `coldstart` | VERIFIED |

Optional integrations are real integrations, not placeholders. They require
the third-party package they instrument; Strelton does not bundle or eagerly
import those packages.

The integration table below is generated from the test manifest by
`python tools/claims.py --write`. See [CLAIMS.md](CLAIMS.md) for the same
evidence with the last green run date. `VERIFIED` means a real-library test
exercises the adapter; `EXPERIMENTAL` means the adapter exists but has no
real-library conformance test.

<!-- claims:start -->
| Integration | Status | Test evidence | Versions tested |
|---|---|---|---|
| Django | VERIFIED | `tests/test_framework_error_conformance.py::test_django_native_signal` | Python 3.13; latest Django |
| Flask | VERIFIED | `tests/test_framework_error_conformance.py::test_flask_native_signal` | Python 3.13; latest Flask |
| FastAPI | VERIFIED | `tests/test_framework_error_conformance.py::test_fastapi_middleware` | Python 3.13; latest FastAPI |
| Starlette | VERIFIED | `tests/test_framework_error_conformance.py::test_starlette_middleware` | Python 3.13; latest Starlette |
| Bottle | VERIFIED | `tests/test_framework_error_conformance.py::test_bottle_plugin` | Python 3.13; latest Bottle |
| Falcon | VERIFIED | `tests/test_framework_error_conformance.py::test_falcon_error_handler` | Python 3.13; latest Falcon |
| Quart | VERIFIED | `tests/test_framework_error_conformance.py::test_quart_signal` | Python 3.13; latest Quart |
| Litestar | VERIFIED | `tests/test_framework_error_conformance.py::test_litestar_after_exception` | Python 3.13; latest Litestar |
| aiohttp | VERIFIED | `tests/test_framework_error_conformance.py::test_aiohttp_middleware_skips_expected_http` | Python 3.13; latest aiohttp |
| Tornado | VERIFIED | `tests/test_framework_error_conformance.py::test_tornado_native_hook` | Python 3.13; latest Tornado |
| BlackSheep | VERIFIED | `tests/test_framework_error_conformance.py::test_blacksheep_exception_handler` | Python 3.13; latest BlackSheep |
| Sanic | VERIFIED | `tests/test_framework_error_conformance.py::test_sanic_exception_handler` | Python 3.13; latest Sanic |
| ASGI middleware | VERIFIED | `tests/test_phase1_integrations.py::test_asgi_route_websocket_and_lifespan` | Python 3.13 |
| WSGI middleware | VERIFIED | `tests/test_phase1_integrations.py::test_wsgi_correlation_route_and_slow` | Python 3.13 |
| Pyramid | EXPERIMENTAL | none | generic middleware only |
| CherryPy | EXPERIMENTAL | none | generic middleware only |
| Robyn | EXPERIMENTAL | none | generic middleware only |
| Reflex | EXPERIMENTAL | none | generic middleware only |
| Hug | EXPERIMENTAL | none | generic middleware only |
| Celery | EXPERIMENTAL | none | manual instrumentation only |
| APScheduler | EXPERIMENTAL | none | manual instrumentation only |
| RQ | EXPERIMENTAL | none | manual instrumentation only |
| Dramatiq | EXPERIMENTAL | none | manual instrumentation only |
| Huey | EXPERIMENTAL | none | manual instrumentation only |
| ARQ | EXPERIMENTAL | none | manual instrumentation only |
| Kafka | EXPERIMENTAL | none | manual instrumentation only |
| RabbitMQ | EXPERIMENTAL | none | manual instrumentation only |
| SQLite | VERIFIED | `tests/test_phase1_integrations.py::test_sqlite_and_search_proxies` | Python 3.13; stdlib sqlite3 |
| SQLAlchemy | EXPERIMENTAL | none | manual engine instrumentation |
| DB-API | EXPERIMENTAL | none | manual instrumentation |
| psycopg | EXPERIMENTAL | none | manual instrumentation |
| PyMySQL | EXPERIMENTAL | none | manual instrumentation |
| asyncpg | EXPERIMENTAL | none | manual instrumentation |
| Django ORM | EXPERIMENTAL | none | manual instrumentation |
| pymongo | EXPERIMENTAL | none | manual instrumentation |
| Redis | EXPERIMENTAL | none | manual instrumentation |
| AWS Lambda | EXPERIMENTAL | none | handler wrapper |
| Azure Functions | EXPERIMENTAL | none | handler wrapper |
| AI/ML telemetry | VERIFIED | `tests/test_ai_instrumentation.py`, `tests/test_agent_frameworks_real.py` | Python 3.13; latest providers |
| Plotting | VERIFIED | `tests/test_matplotlib_integration.py` | Python 3.13; latest Matplotlib |
| Operations CLI | VERIFIED | `tests/test_public_api.py::test_cli_help` | Python 3.13 |
<!-- claims:end -->

## Installation

Install the wheel from PyPI:

```bash
python -m pip install --upgrade strelton
```

The primary artifact is a pure-Python wheel (`py3-none-any`). It works on every
supported Python version and platform and needs no compiler or native build
tools. A source distribution is also published for source builds and auditing.

Install optional integrations with extras:

```bash
python -m pip install "strelton[all]"
python -m pip install "strelton[web]"
python -m pip install "strelton[http]"
python -m pip install "strelton[jobs]"
python -m pip install "strelton[databases]"
python -m pip install "strelton[queues]"
python -m pip install "strelton[ai]"
python -m pip install "strelton[vector]"
python -m pip install "strelton[cloud]"
python -m pip install "strelton[infra]"
python -m pip install "strelton[opentelemetry]"
python -m pip install "strelton[ml]"
python -m pip install "strelton[plotting]"
python -m pip install "strelton[torch]"
python -m pip install "strelton[matplotlib]"
```

| Extra | Includes |
|---|---|
| `all` | Django, FastAPI, Flask, Starlette, aiohttp, Sanic, Tornado, Celery, APScheduler, RQ, Dramatiq, Huey, ARQ, SQLAlchemy, Redis, PyMongo, asyncpg, psycopg, PyMySQL, Kafka, RabbitMQ, gRPC, GraphQL, Scrapy, OpenTelemetry, MCP, GPU, PyTorch, OpenAI and Matplotlib |
| `web` | Django, FastAPI, Uvicorn, Flask, Starlette, aiohttp, Sanic, Tornado, Litestar, Falcon, Pyramid, Quart, Bottle, CherryPy, BlackSheep, Robyn, Reflex, requests and httpx |
| `http` | requests, httpx, urllib3, httpcore, curl_cffi and niquests |
| `jobs` | Celery, APScheduler, RQ, Dramatiq, Huey, ARQ |
| `databases` | SQLAlchemy, Redis, PyMongo, asyncpg, psycopg, PyMySQL, DuckDB, Elasticsearch, OpenSearch, Cassandra, Neo4j, Couchbase, ClickHouse, Snowflake, Oracle, MySQL and MariaDB |
| `queues` | Kafka, RabbitMQ (`pika`, `aio-pika`), Celery, RQ, Dramatiq, Huey, ARQ, Prefect, Dagster, Airflow, Luigi, Temporal, Dask, Ray, Beam, Taskiq, Procrastinate, NATS, SQS/SNS, Pub/Sub, Service Bus and Pulsar |
| `cloud` | boto3, Google Cloud Pub/Sub and BigQuery, Azure Functions, Service Bus and Cosmos DB, Modal, Hugging Face Hub and Replicate |
| `ai`, `llm` | OpenAI, Anthropic, Gemini, Bedrock, Mistral, Cohere, Groq, Together, Fireworks, Ollama, vLLM, LiteLLM, LangChain, LangGraph, LlamaIndex, Haystack, DSPy, CrewAI, AutoGen, Pydantic AI, Semantic Kernel, Agno and OpenAI Agents |
| `vector` | Qdrant, Weaviate, Chroma, Milvus, Pinecone and FAISS |
| `infra` | Prometheus, Datadog, New Relic, StatsD, InfluxDB, Kubernetes, Docker, psutil and OpenTelemetry |
| `notifications` | Slack, Discord webhooks, PagerDuty, Jira, GitHub and GitLab |
| `profiling` | pyinstrument, memory-profiler, psutil and yappi |
| `ml`, `torch`, `pytorch` | PyTorch runtime and training instrumentation |
| `plotting`, `matplotlib`, `plots` | Matplotlib figure instrumentation |
| `opentelemetry`, `mcp`, `gpu`, `grpc`, `graphql`, `scrapy` | Individual service integrations |

Data app and orchestration adapters are included in the SDK. Install the
framework directly, for example Streamlit, Gradio, Airflow or Prefect, when you
use those adapters.

Real-package integration tests live in `tests/` for Dagster, Airflow, Temporal,
Prefect, NATS, SQS, Google Pub/Sub, Azure Service Bus, Weaviate, LangChain,
LlamaIndex, CrewAI, Pydantic AI, AutoGen, Semantic Kernel, Agno and OpenAI
Agents. They skip when the upstream client is absent. Install the client and run
the matching test before relying on an adapter in production; a passing
structural test alone is not treated as support evidence.

For a service without a dedicated adapter, use `start_span`, `trace` or
`instrument_http` to emit the same traces, metrics and events.

Verify the installation:

```bash
python -c "import strelton; print(strelton.__version__)"
strelton --help
```

Supported Python versions are 3.9 through 3.15, including the CPython 3.13,
3.14 and 3.15 free-threaded builds for module imports. The contract suite runs
on CPython 3.9 through 3.15. See the compatibility matrix for the evidence.

## Quick start

The following script is self-contained. It uses `dry_run=True` and a local
handler so you can run it without a Strelton server:

```python
import strelton

events = []

strelton.init(
    dsn="https://bra_pub_example@localhost/1",
    environment="development",
    release="local",
    dry_run=True,
    handler=events.append,
)

try:
    1 / 0
except ZeroDivisionError as exc:
    event_id = strelton.capture_exception(exc)
    print("captured", event_id)

strelton.capture_message("checkout completed", severity="info")
strelton.flush(1.0)

assert events
print(events[0]["event_type"], events[0]["message"])
strelton.close()
```

`handler` receives each event after privacy filtering and before transport. It
is useful for tests, local pipelines, and debugging. In production, omit
`dry_run` and `handler` and configure a real DSN.

### Delivery tuning and reliability

The default transport uses four worker threads, batches up to ten events into
a Sentry envelope, compresses envelope bodies with gzip, and keeps up to 10,000
events in memory. It posts a raw event when only one event is queued, and falls
back to raw event requests when a receiver rejects envelopes or gzip. That
keeps older receivers working while reducing HTTP overhead for compatible ones.

```python
import strelton

strelton.init(
    dsn="https://bra_live_your_key@strelton.io/42",
    workers=8,
    batch_size=25,
    max_queue=50_000,
    queue_dir="/var/lib/myapp/strelton-spool",
    wire_format="auto",   # auto, event or envelope
    compress=True,
)
```

`queue_dir` enables a durable disk spool. Events that do not fit in the memory
queue are written atomically to that directory and drained by the transport.
Spooled events are also drained on the next `init`, so a short-lived or crashed
process can recover work. Use a private directory owned by the process; the SDK
does not encrypt spool files unless you provide your own encryption layer.

`flush(timeout)` waits for the memory queue and spool to drain. It returns
`False` when the timeout expires, leaving undelivered events queued.
`flush_report(timeout)` returns the same wait as a dictionary with `flushed`,
`remaining`, `queued`, `timed_out`, `dropped`, `drop_reasons`, `elapsed` and
`active` or `spool_events`. `close(timeout)` uses a five-second deadline by
default and returns the flush report plus `stopped` and `shutdown_remaining`.

Envelopes post to `/api/<project>/envelope/` with
`Accept: application/x-sentry-envelope`. If a receiver returns 404 or 405, the
transport retries the no-slash path once. Native JSON requests send
`Accept: application/json`. Envelope items use the standard Sentry types for
transactions, spans, sessions, check-ins, profiles and replay events; other
events use the generic `event` item type. Session items use the standard
Sentry session fields (`sid`, `did`, `init`, `started`, `timestamp`, `status`,
`errors`, `duration`, `attrs`); the internal `errored` outcome maps to `exited`
with an error count. Check-ins expose `environment` and `release` at the
standard top-level keys. Attachments that include content are sent as native
binary `attachment` items with a filename, content type and length;
metadata-only attachments stay inside the event body.

Transient failures (connection errors, timeouts, 408, 425, 429 and 5xx) are
retried with backoff and jitter. Permanent 4xx responses are treated as
terminal rejections and are not retried. A long `Retry-After` opens a
rate-limit window instead of blocking a worker. `X-Strelton-Event-Id` is sent
on every request so a receiver can deduplicate retries.

When the memory queue is full, the transport spools the event if `queue_dir`
is configured. Without a spool, `queue_policy="drop_newest"` drops the new
event and `queue_policy="drop_oldest"` removes the oldest queued event first.
Set `enqueue_timeout` to a positive number of seconds to apply blocking
backpressure before dropping. Every drop is counted by reason and exposed by
`flush_report()`.

`transport.stats()` reports `attempted`, `rejected`, `never_attempted`,
`dropped`, `drop_reasons`, `last_status`, `last_error`, `last_retry_after`,
`http_attempts`, `rate_limit_reason` and queue configuration. Set
`client_reports=True` to send a batched Sentry `client_report` item with
`discarded_events` after local drops.

SIGTERM and SIGINT flush queued events before the previous handler runs. Forked
children reset their transport and dedupe state, so the child can send its own
events without duplicating the parent's queue. `os._exit()` and fatal signals
such as SIGSEGV cannot run Python cleanup; call `strelton.flush()` before
`os._exit()` and use crash files for fatal-signal diagnostics.

Duplicate suppression is disabled by default, so repeated identical
exceptions are sent every time. Enable it explicitly when you want a short
suppression window:

```python
strelton.init(dsn="...", dedupe_window=60)
```

Email addresses are redacted from event strings by default, alongside card
numbers, API keys, passwords, IP addresses and other configured PII patterns.

## API usage

### Errors, messages, and events

```python
import strelton


def process_payment():
    raise RuntimeError("payment failed")


strelton.init(dsn="https://bra_pub_example@localhost/1", dry_run=True)

try:
    process_payment()
except Exception as exc:
    strelton.capture_exception(exc, order_id="order-42")

strelton.capture_message("payment retried", severity="warning")
strelton.capture_event(
    {
        "type": "deployment",
        "event_type": "deployment",
        "message": "checkout v2 deployed",
        "level": "info",
        "attributes": {"service": "checkout"},
    }
)
strelton.flush(2.0)
```

`capture_exception` returns an event id. `capture_message` and `capture_event`
do the same. `flush()` waits for buffered events; `close()` flushes and releases
resources.

### Structured logs and breadcrumbs

```python
import strelton

strelton.init(dsn="https://bra_pub_example@localhost/1", dry_run=True)

strelton.set_tag("service", "checkout")
strelton.set_user({"id": "user-1"})
strelton.set_context("runtime", {"python": "3.15"})
strelton.add_breadcrumb(
    message="payment retried",
    category="payment",
    level="warning",
)

strelton.logger.info("request handled", attributes={"route": "/users"})
strelton.capture_log("cache miss", level="debug", attributes={"key": "users"})
```

`strelton.logger` provides `trace`, `debug`, `info`, `warning`, `error`, and
`fatal`. The stdlib logging bridge is installed by `init()` when logging
breadcrumbs are enabled. `new_scope()` and `isolation_scope()` keep temporary
values out of global state.

### Tracing

```python
import strelton


def run_query():
    return [1, 2, 3]


strelton.init(
    dsn="https://bra_pub_example@localhost/1",
    dry_run=True,
    tracing=True,
    traces_sample_rate=1.0,
)

with strelton.start_transaction("GET /users", op="http.server"):
    with strelton.start_span("db.query", op="db") as span:
        span.set_attribute("db.system", "sqlite")
        rows = run_query()

strelton.flush(2.0)
```

`strelton.trace()` works as a decorator. `continue_trace(headers)` continues an
incoming W3C trace, `get_traceparent()` and `get_baggage()` expose the active
context, and `instrument_http()` wraps supported HTTP clients.

### Metrics

```python
import strelton

strelton.init(dsn="https://bra_pub_example@localhost/1", dry_run=True)

strelton.metrics.count("requests", 1, attributes={"route": "/users"})
strelton.metrics.gauge("queue_depth", 12, attributes={"queue": "email"})
strelton.metrics.distribution("latency", 12.5, unit="ms")
strelton.metrics.timing("db.query", 4.2, unit="ms")
```

Counters, gauges, distributions, and timings are all sent as metric events.
`strelton.metrics` also exposes `timer`, `capture_histogram`, and
`capture_metric` for lower-level use.

### Sessions and profiling

```python
import strelton


def do_work():
    return sum(range(10))


strelton.init(dsn="https://bra_pub_example@localhost/1", dry_run=True)

strelton.start_session("application")
try:
    do_work()
finally:
    strelton.end_session("ok")

strelton.profiler.start_profiler()
try:
    do_work()
finally:
    strelton.profiler.stop_profiler()
    print(strelton.profiler.current_profiler().summary())
```

`request_session()` and `process_session()` create request- and process-scoped
sessions. The profiler is a bounded sampling profiler; it does not capture
application data.

### Privacy and consent

```python
import strelton

strelton.init(
    dsn="https://bra_pub_example@localhost/1",
    dry_run=True,
    before_send=lambda event, hint: None if event.get("level") == "debug" else event,
)

strelton.set_consent(("errors", "logs", "traces"))
strelton.capture_message("checkout failed", severity="error")
strelton.withdraw_consent(("logs",))
```

Redaction runs before `before_send` and cannot be disabled. Use
`STRELTON_REDACTION_*` variables or a `RedactionPolicy` to extend the default
deny list. `set_consent`, `withdraw_consent`, `consent_scope`, and
`get_consent` control the active consent categories.

## Configuration

`strelton.init()` reads `STRELTON_DSN` when no DSN is passed. The DSN format is:

```text
https://PUBLIC_KEY@HOST/PROJECT_ID
```

Runtime ingest keys start with `bra_pub_`, `bra_live_`, or `bra_test_`.
Management keys with `bra_pat_` or `bra_sa_` are rejected by `init`.

```bash
export STRELTON_DSN="https://bra_live_your_key@strelton.io/42"
export STRELTON_ENVIRONMENT="production"
export STRELTON_RELEASE="$(git rev-parse --short HEAD)"
```

For a self-hosted endpoint, extend the host allowlist. The default allowlist
contains `strelton.io`, `*.strelton.io`, `localhost`, `127.0.0.1`, and `::1`:

```bash
export STRELTON_ALLOWED_HOSTS="ingest.example.com,telemetry.example.com"
```

`STRELTON_ALLOWED_HOSTS` extends the defaults. The `allowed_hosts` argument
replaces them:

```python
import os
import strelton

strelton.init(
    dsn=os.environ["STRELTON_DSN"],
    allowed_hosts=("ingest.example.com",),
    environment=os.getenv("STRELTON_ENVIRONMENT", "production"),
    release=os.getenv("STRELTON_RELEASE"),
    traces_sample_rate=0.1,
)
```

| Variable | Purpose |
|---|---|
| `STRELTON_DSN` | Ingest DSN when `dsn` is not passed |
| `STRELTON_ENVIRONMENT` | Deployment environment |
| `STRELTON_RELEASE` | Release identifier |
| `STRELTON_ENABLED` | Set to `0` to disable delivery |
| `STRELTON_DEBUG` | Enable SDK debug logging |
| `STRELTON_DRY_RUN` | Build events without sending |
| `STRELTON_SAMPLE_RATE` | Error and message sampling rate |
| `STRELTON_TRACING` | Enable tracing |
| `STRELTON_TRACES_SAMPLE_RATE` | Trace sampling rate |
| `STRELTON_PROFILING` | Start the sampling profiler during `init()` |
| `STRELTON_ALLOWED_HOSTS` | Extra DSN hosts |
| `STRELTON_REDACTION_KEYS_ADD` | Extra redacted keys |
| `STRELTON_REDACTION_PATTERNS_ADD` | Extra redaction patterns |
| `STRELTON_CONSENT_DEFAULT` | Default consent categories |
| `STRELTON_BREADCRUMBS_LOGGING` | Enable logging breadcrumbs |
| `STRELTON_BREADCRUMBS_HTTP` | Enable HTTP breadcrumbs |
| `STRELTON_BREADCRUMBS_DB` | Enable database breadcrumbs |
| `STRELTON_MAX_BREADCRUMBS` | Breadcrumb limit |
| `STRELTON_IGNORE_ERRORS` | Exception types to ignore |
| `STRELTON_DEDUPE_WINDOW` | Duplicate suppression window; `0` disables it |
| `STRELTON_DEDUPE_MAX_ENTRIES` | Maximum fingerprints retained by the deduplicator |
| `STRELTON_QUEUE_DIR` | Durable spool directory for overflow and restart recovery |
| `STRELTON_PROCESS_MODEL` | `inline`, `thread`, `at_exit`, or `auto` |
| `STRELTON_LOG_LEVEL` | SDK log level |

## Integration examples

### Generic WSGI and ASGI middleware

Every WSGI or ASGI app can use the generic middleware. It propagates
`x-request-id` or `x-correlation-id`, records route patterns and slow requests,
monitors WebSocket close codes and ASGI lifespan phases, and suppresses
duplicate exception reports between the middleware and global hooks.

```python
from strelton.web import asgi_middleware, wsgi_middleware

app = asgi_middleware(app, framework="litestar", slow_ms=500)
wsgi_app = wsgi_middleware(wsgi_app, framework="falcon", slow_ms=500)
```

Native error hooks are verified for Django, Flask, FastAPI, Starlette, Litestar,
Quart, Bottle, Falcon, BlackSheep, aiohttp, Sanic and Tornado through
`strelton.frameworks`. Pyramid, CherryPy, Robyn, Reflex and Hug have generic
middleware adapters only and remain experimental: they do not yet report every
framework-native exception. The Hug adapter is included; install `hug` directly
because it pins Falcon 2.0 and conflicts with modern Falcon releases.
Background work can opt into exception capture with `capture_background` from
`strelton.web`.

### FastAPI

```python
import strelton
from fastapi import FastAPI
from strelton.integrations.frameworks import fastapi_instrument

strelton.init(tracing=True, traces_sample_rate=1.0)
app = FastAPI()
app = fastapi_instrument(app, tracing=True)


@app.get("/health")
def health():
    return {"ok": True}
```

### Flask

```python
import strelton
from flask import Flask
from strelton.integrations.frameworks import flask_instrument

strelton.init(tracing=True, traces_sample_rate=1.0)
app = Flask(__name__)
app = flask_instrument(app, tracing=True)


@app.get("/health")
def health():
    return {"ok": True}
```

### Django

```python
import os

import strelton
from django.core.wsgi import get_wsgi_application
from strelton.integrations.frameworks import django_instrument

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "myproject.settings")
strelton.init(tracing=True, traces_sample_rate=0.1)
application = django_instrument(get_wsgi_application(), tracing=True)
```

### Celery

```python
import strelton
from celery import Celery
from strelton.integrations.celery_integration import instrument_celery

strelton.init()
app = Celery("tasks", broker="redis://localhost:6379/0")
instrument_celery(app)


@app.task
def add(a, b):
    return a + b
```

### APScheduler

```python
import strelton
from apscheduler.schedulers.background import BackgroundScheduler
from strelton.integrations.apscheduler import APSchedulerIntegration

strelton.init(integrations=[APSchedulerIntegration()])
scheduler = BackgroundScheduler()
scheduler.start()
```

### Serverless

```python
import strelton

strelton.init()


@strelton.lambda_handler
def handler(event, context):
    return {"statusCode": 200, "body": "ok"}
```

```python
import strelton

strelton.init()


@strelton.azure_function_handler
def main(req):
    return "ok"
```

### Database and HTTP clients

```python
import strelton
from strelton.integrations.db import (
    instrument_elasticsearch,
    instrument_sqlite3_module,
)

strelton.init(tracing=True, traces_sample_rate=0.1)
instrument_sqlite3_module()
client = instrument_elasticsearch(elasticsearch_client, target="search")
patched = strelton.instrument_http()
print("patched", patched)
```

`init` installs HTTP client and SQLite instrumentation by default.
`instrument_sqlite3_module()` patches the stdlib SQLite driver; `init` also
calls it. The database module provides DB-API patching plus adapters for
DuckDB, ClickHouse, Snowflake, Oracle, MySQL, MariaDB, CockroachDB, TiDB,
psycopg, PyMySQL, asyncpg, SQLAlchemy, Django, pymongo, Redis, Elasticsearch,
OpenSearch, Cassandra, Neo4j and Couchbase. HTTP instrumentation covers
`http.client`, `requests`, `urllib3`, `httpx`, `aiohttp`, `httpcore`,
`curl_cffi` and `niquests`, and records duration, status, retry count and error
type even when tracing is disabled.

### OpenTelemetry

`OTelBridge` exports spans, metrics and logs. `OTLPHTTPExporter` sends OTLP/JSON
to an HTTP collector without extra dependencies.

```python
from strelton.integrations.otel_bridge import OTLPHTTPExporter

exporter = OTLPHTTPExporter(
    "http://localhost:4318",
    resource={"service.name": "checkout"},
)
exporter.send_spans(spans)
exporter.send_metrics(metrics)
exporter.send_logs(logs)
```

## Error handling

Strelton is designed not to raise into application code. Transport failures,
handler failures, and optional integration failures are contained and recorded
in SDK telemetry. Initialisation returns `False` when the SDK is disabled or no
usable DSN is configured.

Use `before_send` to drop or rewrite events, `event_scrubber` to remove fields,
and `STRELTON_IGNORE_ERRORS` to ignore exception types:

```python
import strelton


def before_send(event, hint):
    if event.get("event_type") == "log" and event.get("level") == "debug":
        return None
    event.setdefault("tags", {})["team"] = "checkout"
    return event


strelton.init(
    dsn="https://bra_pub_example@localhost/1",
    dry_run=True,
    before_send=before_send,
)

print(strelton.get_telemetry())
strelton.flush(2.0)
```

`capture_exception()` raises `TypeError` only when it is called with something
that is not an exception or exception tuple. Use `flush()` before a short-lived
process exits, or `close()` to flush and release resources.

## AI/ML observability use cases

### LLM and model calls

`instrument_ai_client()` wraps supported provider client paths in place and
returns the list of wrapped paths. It records model, provider, operation, token
usage, finish reason, latency, and estimated cost when a price table is given.
Prompt and completion content is disabled by default.

```python
import strelton
from strelton.ai import Price, PriceTable, instrument_ai_client


class Completions:
    def create(self, **kwargs):
        return {
            "model": kwargs["model"],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5},
            "choices": [
                {"message": {"content": "ok"}, "finish_reason": "stop"}
            ],
        }


class Chat:
    completions = Completions()


class Client:
    chat = Chat()


prices = PriceTable()
prices.set("openai", "demo", Price(input_per_million=1.0, output_per_million=2.0))

strelton.init(
    dsn="https://bra_pub_example@localhost/1",
    dry_run=True,
    tracing=True,
    traces_sample_rate=1.0,
)

client = Client()
print(instrument_ai_client(client, provider="openai", price_table=prices))
client.chat.completions.create(model="demo", messages=[{"role": "user", "content": "hi"}])
strelton.flush(2.0)
```

### Training runs and budgets

```python
from strelton.ai.ai_budgets import AIBudgetManager
from strelton.ai.training_runs import training_run

with training_run("run-1", "pytorch", handler=print) as run:
    run.step(12.5, samples=32)
    run.checkpoint(200.0)

budget = AIBudgetManager(token_limit=1000, cost_limit=1.0, handler=print)
status = budget.record(tokens=100, cost=0.01, user_hash="user-1")
print(status.exceeded, status.snapshot())
```

### GPU, serving, and vector stores

```python
from strelton.ai import (
    collect_gpu_health,
    collect_model_serving_health,
    vector_store_span,
)

print(collect_gpu_health())
print(collect_model_serving_health({"queue_depth": 3, "tokens_per_second": 1200}))

with vector_store_span("chroma", "query") as state:
    state.result_count = 5
```

Training, serving, GPU, vector, evaluation, prompt-signal, and cloud ML job
events are count- and metadata-oriented by default. Data, weights, prompts, and
file contents are not collected unless an explicit allowlist enables a field.

### Matplotlib plots

```python
import matplotlib.pyplot as plt

from strelton.integrations.plotting import instrument_matplotlib

plots = instrument_matplotlib(print)
try:
    figure, axis = plt.subplots()
    axis.plot([1, 2, 3], [1, 4, 9])
    figure.savefig("plot.png")
finally:
    plots.uninstall()
    plt.close(figure)
```

`instrument_matplotlib` records `savefig` and `show` duration, output format and
errors as `plot` events and spans. It does not capture image data.

## Background job monitoring

Use `strelton.monitor` as a context manager or a sync/async decorator:

```python
import strelton


def run_etl():
    return 42


with strelton.monitor("nightly-etl", schedule="0 2 * * *"):
    run_etl()
```

A non-zero `SystemExit` or an exception records an error check-in. The
Wire-compatible cron helpers are also available:

```python
from strelton.crons import MonitorStatus, capture_checkin


def run_etl():
    return 42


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

Run an existing script or module without editing it:

```bash
STRELTON_DSN="https://bra_pub_example@localhost/1" \
  strelton-run -m mypackage.job -- --batch 42
```

The launcher initialises Strelton, wraps the target in a check-in, captures an
unhandled crash, flushes on exit, and returns the target exit code. It does not
use a `.pth` file or `sitecustomize`.

## Documentation

- [API reference](https://github.com/strelton/py/blob/HEAD/docs/reference/API.md)
- [Compatibility matrix](https://github.com/strelton/py/blob/HEAD/docs/workbook/COMPAT.md)
- [Architecture decisions](https://github.com/strelton/py/tree/HEAD/docs/adr)
- [Changelog](https://github.com/strelton/py/blob/HEAD/CHANGELOG.md)
- [Roadmap and progress](https://github.com/strelton/py/blob/HEAD/docs/workbook/PROGRESS.md)
- [Issue tracker](https://github.com/strelton/py/issues)

The `strelton` CLI exposes operational checks:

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

## Scope and planned work

This README documents capabilities present in the published wheel. Optional
integrations require their third-party packages; they are not bundled. The SDK
does not ship a hosted dashboard, alerting service, or a general-purpose
auto-instrumentation agent. Planned work is tracked in
[`docs/workbook/PROGRESS.md`](https://github.com/strelton/py/blob/HEAD/docs/workbook/PROGRESS.md)
and is not presented here as available until its drill passes.

## Contributing

See [CONTRIBUTING.md](https://github.com/strelton/py/blob/HEAD/CONTRIBUTING.md)
for development setup, the verification gate and pull request expectations.
Repository rules live in
[`agent.md`](https://github.com/strelton/py/blob/HEAD/agent.md).

## License

MIT. See [LICENSE](https://github.com/strelton/py/blob/HEAD/LICENSE).

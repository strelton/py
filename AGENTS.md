# AGENTS.md

The permanent rules for this repository are in [agent.md](agent.md). Read it first; it overrides this file wherever they conflict.

Development secrets are managed with `tools/secret_manager.py` and stored in the git-ignored `.secrets/` directory. Never commit credentials.

Work is tracked in `docs/workbook/PROGRESS.md`. Assurance comes from practical drills, not code-based tests.

## Commands

Gate: `bash tools/verify.sh` (conformance, ruff, mypy).

Drill: `PYTHONPATH=packages:tools python3 -m drillkit <name>`.

Redaction is always-on in `_facade._deliver`; configure it with `STRELTON_REDACTION_*` and verify it with the `redaction` drill.

Consent is checked before redaction in `_facade._deliver`; use `STRELTON_CONSENT_DEFAULT`, `set_consent`, `consent_scope` and `withdraw_consent`; verify with the `consent` drill.

Ed25519 verification and signed key bundle loading live in `strelton._remote`; verify with the `ed25519` drill. The bundle schema and trust anchor are provisional pending CR-PY-16.

Breadcrumbs are bounded and redacted in `strelton.breadcrumbs`; `init` installs the logging bridge and attaches breadcrumbs to events. Release/environment detection lives in `strelton.environment`; explicit settings win. Verify with the `breadcrumbs` drill.

Ignore lists and control-flow policy live in `strelton.filters`; deduplication and local fingerprints live in `strelton.dedupe`. `_deliver` applies them before consent and redaction. Verify with the `filters` drill.

ExceptionGroup trees and `__notes__` are captured by `strelton.stack` with bounded breadth, depth and notes. The `exceptions` and `notes` keys are provisional until CR-PY-02. Verify with the `exception-groups` drill.

Reloader detection lives in `strelton.reloader`; `init` skips watcher parents and `get_init_diagnostics()` reports attempts, duplicates and the detected role. Verify with the `reloader` drill.

Check-ins live in `strelton.jobs`; `strelton.monitor` is a context manager and sync/async decorator, and `strelton run` executes scripts or modules with auto-init, a check-in and a flush. Verify with the `jobs` drill.

AWS Lambda support lives in `strelton.serverless`: `lambda_handler` preserves the handler, emits one cold-start event and flushes after every invocation. Verify with the `serverless` drill.

Runtime health lives in `strelton.health`: interpreter, memory, descriptor, cgroup, GC callback and asyncio loop-lag facts. Importing the module does not start observers. Verify with the `health` drill.

Structured logs live in `strelton.logs`: `capture_log`, template extraction, an allowlisted standard logging handler, sampling and structlog/loguru/JSON adapters. Verify with the `logs` drill.

Metrics live in `strelton.metrics`: counters, gauges, sets, mergeable exponential histograms, cardinality guard, exemplars and sync/async timers. Verify with the `metrics` drill.

Sessions live in `strelton.sessions`: request and process modes, stale-marker crash detection, sampling and consent gating. Verify with the `sessions` drill.

Crash files live in `strelton.crashfiles`: faulthandler enablement, bounded crash-file parsing and delivery, watchdog dumps and exit classification. Verify with the `crashfiles` drill.

Database spans live in `strelton.db`: sanitised statements, fingerprints, DB-API/asyncpg/SQLAlchemy/Django/pymongo/redis adapters. Verify with the `db` drill.

Concurrency facts and stress helpers live in `strelton.concurrency`. The `concurrency` drill passes on the GIL build; free-threaded execution is still unproven in this sandbox.

Queue spans live in `strelton.queues`: publish/consume propagation, RQ/Dramatiq/Huey/ARQ/Kafka/RabbitMQ adapters. Verify with the `queues` drill.

Locals and source context are opt-in in `strelton.source_context`; `strelton sourcebundle` creates tenant-secret ZIPs. Verify with the `source-context` drill.

`strelton doctor` and `strelton manifest` are backed by `doctor.py` and `manifest.py`. Verify with the `doctor-manifest` drill.

N+1 detection and slow span markers live in `strelton.n_plus_one`. Verify with the `n-plus-one` drill.

Event explanation and import/dependency inventory live in `strelton.explain` and `strelton.inventory`. Verify with the `explain-inventory` drill.

Scheduler adapters and catch-up policy live in `strelton.schedulers`. Verify with the `schedulers` drill.

Framework adapters live in `strelton.frameworks`: Django and Flask use WSGI, FastAPI and Starlette use ASGI, plus aiohttp, Sanic, Tornado and secondary frameworks. Verify with the `frameworks` and `framework-integrations` drills.

Launcher detection for gunicorn, uvicorn, uWSGI, hypercorn and daphne lives in `strelton.launchers`. Verify with the `launchers` drill (pinned to CPython 3.12 for uWSGI threads).

Celery task instrumentation lives in `strelton.celery_integration`; `instrument_celery(app)` wraps each task's `run` and continues trace headers. Verify with the `celery` drill.

Performance-loop findings and explanations live in `strelton.performance_loop`; sampling and `sys.monitoring` profilers live in `strelton.profiling`. Verify with the `performance-loop` and `perf` drills.

The loopback local ingest server and inspector live in `strelton.local`. Verify with the `local-server` drill.

The framework wizard lives in `strelton.wizard`. Verify with the `wizard` drill.

Signed remote configuration and dynamic sampling live in `strelton.remote_config`. Verify with the `remote-config` drill.

Impact hashing lives in `strelton.impact` (`impact` drill). Dependency and configuration auditing lives in `strelton.dependency_audit` (`dependency-audit` drill). Cold-start analysis lives in `strelton.coldstart` (`coldstart` drill).

Disk spooling lives in `strelton.diskqueue` (`diskqueue` drill). Feature flags live in `strelton.feature_flags` (`feature-flags` drill). Pool observations live in `strelton.pools` (`pools` drill). Loop stall sampling lives in `strelton.loopwatch` (`loopwatch` drill).

Request accounting lives in `strelton.accounting` (`accounting` drill). Memory growth and OOM prediction live in `strelton.memory` (`memory` drill). The OpenTelemetry bridge lives in `strelton.otel_bridge` (`otel-bridge` drill).

Host agent identity, correlation and deploy envelopes live in `strelton.hostagent` (`hostagent` drill).

Git does not consume `GITHUB_TOKEN` by itself. Push with an inline credential helper:

```sh
python3 tools/secret_manager.py run -- bash -c 'git -c credential.helper="!f() { echo username=x-access-token; echo password=$GITHUB_TOKEN; }; f" push origin <branch>'
```

Tail sampling lives in `strelton.tail_sampling`; GraphQL and gRPC spans live in `strelton.graphql` and `strelton.grpc`. Verify with the `tail-sampling`, `graphql` and `grpc` drills.

AI provider telemetry lives in `strelton.ai` and agent/tool/retriever spans in `strelton.ai_agents`. Content is opt-in and tool arguments are never captured. Verify with the `ai` and `ai-agents` drills.

Orchestrator task spans live in `strelton.orchestration`. Database and concurrency advisors live in `strelton.db_advisor` and `strelton.concurrency_advisor`; guard metrics, refusal, approval and undo live in `strelton.verification`. Verify with the `orchestration`, `db-advisor`, `concurrency-advisor` and `verification` drills.

Security signals live in `strelton.security_signals`: audit-hook counts, secret names, `.env` modes, outbound destinations and unsafe import presence. Values and file contents are never collected. Verify with the `security-signals` drill.

Profiler breadth lives in `strelton.profiling`: sampling, async stacks, allocations, locks, monitoring and profile links. MCP instrumentation lives in `strelton.mcp`. Verify with the `profiling` and `mcp` drills.

Azure Functions support lives in `strelton.serverless.azure_function_handler`. Scrapy callbacks and Streamlit/Gradio app spans live in `strelton.scrapy_integration` and `strelton.data_apps`. Event replay lives in `strelton.replay`. Verify with the `azure-functions`, `data-apps` and `replay` drills.

Optional content capture lives in `strelton.attachments` and `strelton.print_capture`. Attachments are metadata-only unless the caller explicitly includes content; print capture is a context manager with redaction and caps. Verify with the `attachments` and `print-capture` drills.

Streaming and websocket spans live in `strelton.streaming`; SLO helpers in `strelton.slo`; worker health in `strelton.worker_health`; bounded disk usage in `strelton.disk_usage`; threshold alarms in `strelton.health_alarms`. Verify with the `streaming`, `slo`, `worker-health`, `disk-usage` and `health-alarms` drills.

AI token and cost budgets plus stream abort tracking live in `strelton.ai_budgets`. Provider feature flag adapters and flag change breadcrumbs live in `strelton.feature_flags`. Verify with the `ai-budgets` and `feature-flags` drills.

Luigi, Kedro, Snakemake and dbt adapters plus dataset counts live in `strelton.orchestration`. Verify with the `orchestration` drill.

Runtime modules are grouped by domain under `packages/strelton/`: `core`, `observability`, `runtime`, `integrations`, `ai` and `ops`. Put new code in the matching domain package. Compatibility shims for old top-level paths live in `packages/strelton/_compat/`; the package `__path__` includes it. Do not add logic there.

Internal imports are absolute (`from strelton.observability.tracing import start_span`) except within one domain. Run `bash tools/verify.sh` and the full drill suite after any move.

Training run summaries live in `strelton.ai.training_runs`: step time, throughput, checkpoint time, failure categories, restarts and status; no data or weights. Verify with the `training-runs` drill.

Data loading bottlenecks live in `strelton.ai.data_loading`: GPU idle ratio, input wait time and worker starvation hints; no input contents. Verify with the `data-loading` drill.

Opt-in threat pattern counters live in `strelton.ops.threat_signals`: SQL injection and SSRF-shaped counts with route and method totals; payloads are never stored. Verify with the `threat-signals` drill.

GUI exception hooks live in `strelton.integrations.gui`: detection by loaded module names, `sys.excepthook`, Tkinter callback and Qt notify wrappers, metadata-only by default. Verify with the `gui-frameworks` drill.

Host-agent out-of-process profiling lives in `strelton.observability.remote_profile`: explicit approval id, injected sender, bounded stack-only samples, denied and error statuses. Verify with the `remote-profile` drill.

Cloud ML job wrappers live in `strelton.runtime.ml_jobs`: Databricks, SageMaker, Vertex AI and Azure ML detection, driver and task counts, failure status, counts only. Verify with the `ml-jobs` drill.

Constrained runtimes live in `strelton.runtime.constrained`: Pyodide and Cloudflare Workers detection, capability record and `FetchTransport` for host-runtime fetch delivery. Verify with the `constrained-runtime` drill.

Release checks live in `tools/release_gate.py`: version alignment, clean tree, tag commit, wheel and sdist audit, generated `docs/release/SIZE.md`, `PROVENANCE.md`, `SBOM.json` and `provenance.json`. Verify with the `release-gate` drill.

Python 3.9 is the runtime floor. Runtime modules use `from __future__ import annotations` where PEP 604 unions appear. Verify with `python3 tools/compat_matrix.py --write` and the `py39-compat` drill.

`tools/final_report.py --write` refreshes `docs/workbook/FINAL-REPORT.md` from the ledgers, drill registry and compatibility matrix.

`tools/pack_release.py --version 1.1.0 --artifacts-dir dist` builds the release bundle with docs, artifacts, `RELEASE.json` and `SHA256SUMS`; add `--evidence` for the full drill evidence bundle.

Sentry 3.1.0 parity lives in `strelton.crons` and `strelton.integrations.apscheduler`: monitor configs, generated check-in ids, APScheduler cron and interval conversion. HTTP server spans set standard request attributes at start in `strelton.integrations.web`. Verify with the `sdk-parity`, `jobs` and `schedulers` drills.

`tools/conformance.py` rejects comments, docstrings and static third-party imports anywhere under `packages/strelton`. Use `importlib.import_module` for optional dependencies and keep runtime modules comment-free.

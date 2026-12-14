# PROGRESS — STRELTON-PY

Workbook: `STRELTON_PY_ULTIMATE_SDK_WORKBOOK.txt`
Permanent rules: `agent.md` (overrides `AGENTS.md` where they conflict).

Status values: `done`, `in_progress`, `todo`, `partial`, `blocked`.

## Bootstrap (outside workbook waves)

| Item | Description | Status | Evidence |
|---|---|---|---|
| B-001 | Local secret manager (`tools/secret_manager.py`), GitHub token injected | done | `.secrets/` (git-ignored, 0600) |
| B-002 | Rebrand Brasier -> Strelton across repo and workbook filename | done | `docs/adr/0001-rebrand-to-strelton.md` |

## Wave PW0 — Discovery and foundations

| Item | Description | Status | Evidence |
|---|---|---|---|
| P-001 | `agent.md` with R-1..R-15; pointer in `AGENTS.md`; commit first | done | `agent.md`, `AGENTS.md` |
| P-002 | Ledgers and `docs/workbook` structure | done | `docs/workbook/` |
| P-003 | Discovery of section 1.1 recorded in `EVIDENCE/baseline/` | done | `docs/workbook/EVIDENCE/baseline/` |
| P-004 | ADRs for repository layout and tooling | done | `docs/adr/0002-repository-layout.md`, `0003-tooling-and-gates.md` |
| P-005 | Conformance tool (tokenize-based) as first gate | done | `tools/conformance.py`, `tools/verify.sh`, `EVIDENCE/baseline/TOOLING.md` |
| P-006 | Drill-kit (runner, evidence writer, venv sandboxes, canary, probes) | done | `tools/drillkit/`, `EVIDENCE/drills/hello/` |
| P-007 | Fault ingest simulator + Python adapter | done | `tools/ingest/`, `tools/drillkit/ingest.py`, `EVIDENCE/baseline/INGEST-SIM.md` |
| P-008 | Build Sentry Python packages for baseline | done | `EVIDENCE/comparison/baseline/SENTRY.md`; wheel built from `getsentry/sentry-python` 5f9ef55 |
| P-009 | Scorecard generator + capability counter | done | `tools/scorecard.py`, `docs/workbook/SCORECARD.md`, `EVIDENCE/scorecard/scorecard.json` |
| P-010 | Cloud requests in `CLOUD-REQUESTS.md`; align key model | done | `CLOUD-REQUESTS.md`, `docs/adr/0053-cloud-contract-alignment.md` |
| P-011 | Shared conformance vector pack wired into a drill | done | `vectors/conformance.json`, `tools/drills/vectors_drill.py`, `vectors` drill |
| P-012 | Trusted publishing config + release dry run; PyPI name list | done | `.github/workflows/publish.yml`, `docs/release/TRUSTED-PUBLISHING.md`, `tools/release_dry_run.sh`, `EVIDENCE/baseline/RELEASE-DRY-RUN.md` |
| P-013 | Safe value handling and serialisation with hostile object drills | done | `packages/strelton/safe_value.py`, `tools/drills/safe_values_drill.py`, `EVIDENCE/baseline/SAFE-VALUES.md` |
| P-014 | Redaction engine with key rules, regional validators, entropy detection, structural caps and IP modes | done | `packages/strelton/redaction.py`, `tools/drills/redaction_drill.py`, `EVIDENCE/baseline/REDACTION.md` |
| P-015 | Stack extraction, in-app detection, filename normalisation and exception chains | done | `packages/strelton/stack.py`, `tools/drills/stack_drill.py`, `EVIDENCE/baseline/STACK-CAPTURE.md` |
| P-016 | Fingerprint and message normalisation matching the shared vectors (PCAP-E13) | done | `packages/strelton/dedupe.py`, `vectors/conformance.json`, `tools/drills/vectors_drill.py`, `EVIDENCE/baseline/FINGERPRINT.md` |
| P-017 | Deterministic sampling matching the shared vectors (PCAP-T03) | done | `packages/strelton/tracing.py`, `vectors/conformance.json`, `tools/drills/vectors_drill.py`, `EVIDENCE/baseline/FINGERPRINT.md` |
| P-018 | Queue, priority lanes, retry, breaker and stdlib transport (thread, inline, at-exit) | done | `packages/strelton/transport.py`, `tools/drills/transport_drill.py`, `EVIDENCE/baseline/TRANSPORT.md` |
| P-019 | Process model detection and fork handling with per-process identity and sequence | done | `packages/strelton/process.py`, `tools/drills/process_drill.py`, `EVIDENCE/baseline/PROCESS-MODEL.md` |
| P-020 | Contextvars scopes (global, isolation, current) and propagation helpers | done | `packages/strelton/scopes.py`, `tools/drills/scopes_drill.py`, `EVIDENCE/baseline/SCOPES.md` |
| P-022 | Connection string, environment variables, allowlist and key safety | done | `packages/strelton/connection.py`, `tools/drills/connection_drill.py`, `EVIDENCE/baseline/CONNECTION.md` |
| P-023 | Typed configuration, dry run, debug logger and basic inspector | done | `packages/strelton/config.py`, `tools/drills/config_drill.py`, `EVIDENCE/baseline/CONFIG.md` |
| P-024 | In-package Ed25519 verifier and key bundle loading with vector drills | done | `packages/strelton/_remote/`, `tools/drills/ed25519_drill.py`, `EVIDENCE/baseline/ED25519.md` |
| P-025 | Consent basics; purge API (PCAP-Q03, Q07) | done | `packages/strelton/consent.py`, `tools/drills/consent_drill.py`, `EVIDENCE/baseline/CONSENT.md` |
| P-026 | Generic WSGI and ASGI wrappers; bodies never read; isolation scope and status capture | done | `packages/strelton/web.py`, `tools/drills/web_drill.py`, `EVIDENCE/baseline/WEB.md` |
| P-027 | Public API facade, lazy loading and import-time gate | done | `packages/strelton/__init__.py`, `packages/strelton/_facade.py`, `tools/drills/facade_drill.py`, `EVIDENCE/baseline/FACADE.md` |
| P-028 | CLI skeleton: login, whoami, init, doctor (basic), send-event, config show | done | `packages/strelton/cli.py`, `packages/strelton/__main__.py`, `tools/drills/cli_drill.py`, `EVIDENCE/baseline/CLI.md` |
| P-029 | Privacy and process-model drill suite (D-CTR, D-PRV, D-PRM, D-PRF) | done | `tools/drills/privacy_process_drill.py`, `EVIDENCE/baseline/PRIVACY_PROCESS.md` |
| P-070 | Workbook drill suite: soak start, performance, contract, host and first D-LOOP drills | done | `tools/drills/soak_drill.py`, `perf_drill.py`, `performance_loop_drill.py`, `contract_drill.py`, `hostagent_drill.py`, `EVIDENCE/baseline/SOAK.md`, `PERF.md`, `PERFORMANCE_LOOP.md`; seven-day soak remains a release activity |
| P-030 | Tracing core, W3C/B3 propagation, WSGI/ASGI server spans and outgoing HTTP spans | done | `packages/strelton/tracing.py`, `packages/strelton/web.py`, `tools/drills/tracing_drill.py`, `EVIDENCE/baseline/TRACING.md` |
| P-031 | Breadcrumbs, logging handler, release and environment detection (PCAP-E30, L02, C05, C06) | done | `packages/strelton/breadcrumbs.py`, `logging_bridge.py`, `environment.py`, `tools/drills/breadcrumbs_drill.py`, `EVIDENCE/baseline/BREADCRUMBS.md` |
| P-032 | Django, Flask, FastAPI and Starlette integrations | done | `packages/strelton/frameworks.py`, `tools/drills/framework_integrations_drill.py`, `EVIDENCE/baseline/FRAMEWORK-INTEGRATIONS.md` |
| P-033 | Launcher drills for gunicorn, uvicorn, uWSGI, hypercorn and daphne | done | `packages/strelton/launchers.py`, `tools/drills/launchers_drill.py`, `EVIDENCE/baseline/LAUNCHERS.md`; uWSGI with and without threads |
| P-034 | Celery integration | done | `packages/strelton/celery_integration.py`, `tools/drills/celery_drill.py`, `EVIDENCE/baseline/CELERY.md` |
| P-038 | Storm collapse and deduplication, ignore lists, control-flow policy (PCAP-E15, E16, E22, E23) | done | `packages/strelton/filters.py`, `dedupe.py`, `tools/drills/filters_drill.py`, `EVIDENCE/baseline/FILTERS.md` |
| P-021 | Exception hooks: excepthook, threading, unraisable, asyncio, chained | done | `packages/strelton/hooks.py`, `tools/drills/hooks_drill.py`, `EVIDENCE/baseline/EXCEPTION-HOOKS.md` |
| P-041 | ExceptionGroup trees, `__notes__` and `except*` handling with bounded traversal | done | `packages/strelton/stack.py`, `tools/drills/exception_groups_drill.py`, `EVIDENCE/baseline/EXCEPTION-GROUPS.md` |
| P-042 | Reloader and duplicate init detection (PCAP-X27) | done | `packages/strelton/reloader.py`, `tools/drills/reloader_drill.py`, `EVIDENCE/baseline/RELOADER.md` |
| P-035 | Check-ins, `strelton.monitor` and `strelton run` (PCAP-J01 to J03) | done | `packages/strelton/jobs.py`, `packages/strelton/cli.py`, `tools/drills/jobs_drill.py`, `EVIDENCE/baseline/JOBS.md` |
| P-036 | AWS Lambda wrapper, layer and extension flush, cold-start basics | done | `packages/strelton/serverless.py`, `tools/drills/serverless_drill.py`, `EVIDENCE/baseline/SERVERLESS.md` |
| P-046 | Runtime health: loop lag, GC, memory, descriptors, cgroups, interpreter | done | `packages/strelton/health.py`, `tools/drills/health_drill.py`, `EVIDENCE/baseline/HEALTH.md` |
| P-044 | Structured logs, templates, sampling and logger adapters | done | `packages/strelton/logs.py`, `tools/drills/logs_drill.py`, `EVIDENCE/baseline/LOGS.md` |
| P-045 | Metrics, mergeable exponential histograms, cardinality guard, exemplars and timers | done | `packages/strelton/metrics.py`, `tools/drills/metrics_drill.py`, `EVIDENCE/baseline/METRICS.md` |
| P-047 | Sessions, process crash markers, sampling and release health inputs | done | `packages/strelton/sessions.py`, `tools/drills/sessions_drill.py`, `EVIDENCE/baseline/SESSIONS.md` |
| P-052 | faulthandler crash files, watchdog dumps and exit classification | done | `packages/strelton/crashfiles.py`, `tools/drills/crashfiles_drill.py`, `EVIDENCE/baseline/CRASHFILES.md` |
| P-048 | Database spans, sanitised statements and client adapters | done | `packages/strelton/db.py`, `tools/drills/db_drill.py`, `EVIDENCE/baseline/DB.md` |
| P-051 | Free-threaded detection and concurrency stress | done | `packages/strelton/concurrency.py`, `tools/drills/concurrency_drill.py`, `EVIDENCE/baseline/CONCURRENCY.md`; CPython 3.13.18 free-threaded |
| P-049 | Queue spans, trace continuation and client adapters | done | `packages/strelton/queues.py`, `tools/drills/queues_drill.py`, `EVIDENCE/baseline/QUEUES.md` |
| P-053 | Opt-in locals, source context and source bundles | done | `packages/strelton/source_context.py`, `sourcebundle` CLI, `EVIDENCE/baseline/SOURCE_CONTEXT.md`; local upload endpoint exercised |
| P-054 | Full doctor and data manifest | done | `packages/strelton/doctor.py`, `manifest.py`, `EVIDENCE/baseline/DOCTOR_MANIFEST.md`; network, TLS and clock probes measured |
| P-056 | N+1 detection and slow span enrichment | done | `packages/strelton/n_plus_one.py`, `tools/drills/n_plus_one_drill.py`, `EVIDENCE/baseline/N_PLUS_ONE.md` |
| P-057 | Interactive explain and import-time inventory | done | `packages/strelton/explain.py`, `inventory.py`, `EVIDENCE/baseline/EXPLAIN_INVENTORY.md`; remote lookup and automatic exit hook |
| P-055 | Scheduler adapters and catch-up policy | done | `packages/strelton/schedulers.py`, `tools/drills/schedulers_drill.py`, `EVIDENCE/baseline/SCHEDULERS.md`; real APScheduler, schedule, Celery and Django classes |
| P-050 | Additional frameworks | done | `packages/strelton/frameworks.py`, `tools/drills/frameworks_drill.py`, `EVIDENCE/baseline/FRAMEWORKS.md`; all eight tested with real packages |
| P-040 | Local server v0 and inspector | done | `packages/strelton/local.py`, `tools/drills/local_server_drill.py`, `EVIDENCE/baseline/LOCAL_SERVER.md`; trace/log/metric/job/performance tabs |
| P-037 | Relay handlers for browser SDKs in each framework | done | `packages/strelton/relay.py`, `tools/drills/relay_drill.py`, `EVIDENCE/baseline/RELAY.md`, `docs/adr/0054-relay-and-wire-negotiation.md`; ASGI, WSGI, Django, Flask, FastAPI, Starlette |
| P-039 | Wizard v1 for Django, Flask, FastAPI, Celery and Lambda | done | `packages/strelton/wizard.py`, `tools/drills/wizard_drill.py`, `tools/drills/wizard_real_drill.py`, `EVIDENCE/baseline/WIZARD.md`; JavaScript detection and `--relay` |
| P-043 | Framework and wizard drills | done | `tools/drills/frameworks_drill.py`, `wizard_drill.py`, `wizard_real_drill.py`, `contract_drill.py`, `relay_drill.py`, `EVIDENCE/baseline/CONTRACT.md`; D-CTR-011 to D-CTR-016 and D-PRM-014 to D-PRM-019 pass |
| P-058 | Signed remote configuration and dynamic sampling | done | `packages/strelton/remote_config.py`, `remote_config_wiring_drill.py`, `EVIDENCE/baseline/REMOTE_CONFIG.md`, `REMOTE_CONFIG_WIRING.md`, `docs/adr/0055-remote-config-application.md`; applied at init and runtime with local ceilings |
| P-067 | User impact and tenant hashing | done | `packages/strelton/impact.py`, `tools/drills/impact_drill.py`, `EVIDENCE/baseline/IMPACT.md` |
| P-064 | Dependency inventory, configuration audit and end-of-life detection | done | `packages/strelton/dependency_audit.py`, `deps audit` CLI, `EVIDENCE/baseline/DEPENDENCY_AUDIT.md`; bundled Python and Django EOL data |
| P-069 | Cold start and import time analysis | done | `packages/strelton/coldstart.py`, `coldstart` CLI, `EVIDENCE/baseline/COLDSTART.md`; automatic importtime capture |
| P-060 | Crash-safe disk queue with optional encryption | done | `packages/strelton/diskqueue.py`, `tools/drills/diskqueue_drill.py`, `EVIDENCE/baseline/DISKQUEUE.md` |
| P-066 | Feature flags and OpenFeature-style resolution | done | `packages/strelton/feature_flags.py`, `tools/drills/feature_flags_drill.py`, `EVIDENCE/baseline/FEATURE_FLAGS.md`; remote provider with ETag and cache |
| P-068 | Pool saturation signals | done | `packages/strelton/pools.py`, `tools/drills/pools_drill.py`, `EVIDENCE/baseline/POOLS.md`; SQLAlchemy adapter optional |
| P-062 | Loop stall sampler | done | `packages/strelton/loopwatch.py`, `tools/drills/loopwatch_drill.py`, `EVIDENCE/baseline/LOOPWATCH.md`; thread and asyncio heartbeats |
| P-061 | Per-request CPU and allocation accounting | done | `packages/strelton/accounting.py`, `tools/drills/accounting_drill.py`, `EVIDENCE/baseline/ACCOUNTING.md` |
| P-063 | Memory growth, OOM prediction and health snapshots | done | `packages/strelton/memory.py`, `tools/drills/memory_drill.py`, `EVIDENCE/baseline/MEMORY.md`; cgroup detection opt-in |
| P-065 | OpenTelemetry bridge | done | `packages/strelton/otel_bridge.py`, `tools/drills/otel_bridge_drill.py`, `EVIDENCE/baseline/OTEL_BRIDGE.md`; real SDK span export, optional dependency |
| P-059 | Host agent link: identity, correlation and deploy ids | done | `packages/strelton/hostagent.py`, `tools/drills/hostagent_drill.py`, `EVIDENCE/baseline/HOSTAGENT.md`; Unix socket sender with permission checks |

## Wave PW5 — Observability breadth

| Item | Description | Status | Evidence |
|---|---|---|---|
| P-071 | Tail-based error sampling with bounded buffer and deterministic release (PCAP-T05) | done | `packages/strelton/tail_sampling.py`, `tools/drills/tail_sampling_drill.py`, `docs/adr/0061-tail-sampling.md` |
| P-072 | GraphQL operation, field timing and variable exclusion (PCAP-T10) | done | `packages/strelton/graphql.py`, `tools/drills/graphql_drill.py` |
| P-073 | gRPC client and server spans with trace propagation (PCAP-T11) | done | `packages/strelton/grpc.py`, `tools/drills/grpc_drill.py` |
| P-074 | AI provider instrumentation, tokens, latency, streaming, cost and opt-in content (PCAP-A01, A03, A04) | done | `packages/strelton/ai.py`, `tools/drills/ai_drill.py`, `docs/adr/0062-ai-telemetry.md` |
| P-075 | Agent, tool, retriever and chain spans without arguments (PCAP-A02, A05) | done | `packages/strelton/ai_agents.py`, `tools/drills/ai_agents_drill.py` |
| P-076 | Airflow, Dagster and Prefect task spans with freshness | done | `packages/strelton/orchestration.py`, `tools/drills/orchestration_drill.py` |
| P-077 | Security signals: audit hooks, secret names, `.env` modes, outbound summary and unsafe imports (PCAP-X05, X06, X07) | done | `packages/strelton/security_signals.py`, `tools/drills/security_signals_drill.py` |
| P-078 | Database advisor with N+1 proposals and read-only EXPLAIN guards | done | `packages/strelton/db_advisor.py`, `tools/drills/db_advisor_drill.py` |
| P-079 | Concurrency advisor for pools, workers and queues | done | `packages/strelton/concurrency_advisor.py`, `tools/drills/concurrency_advisor_drill.py` |
| P-080 | Guard metrics, refusal beyond headroom, approval and undo (D-LOOP-013, D-LOOP-014) | done | `packages/strelton/verification.py`, `tools/drills/verification_drill.py`, `docs/adr/0063-advisors-and-verification.md` |

## Wave PW6 — Platform breadth

| Item | Description | Status | Evidence |
|---|---|---|---|
| P-081 | Sampling, async-stack and allocation profilers, lock analysis and monitoring | done | `packages/strelton/profiling.py`, `tools/drills/profiling_drill.py` |
| P-082 | Profile links between traces, spans and profiles | done | `packages/strelton/profiling.py`, `tools/drills/profiling_drill.py` |
| P-083 | MCP client and server instrumentation without arguments (PCAP-A12) | done | `packages/strelton/mcp.py`, `tools/drills/mcp_drill.py`, `docs/adr/0064-profiler-and-platform-breadth.md` |
| P-084 | Azure Functions wrapper, detection and per-invocation flush | done | `packages/strelton/serverless.py`, `tools/drills/azure_functions_drill.py` |
| P-085 | Scrapy callbacks and Streamlit/Gradio app spans | done | `packages/strelton/scrapy_integration.py`, `data_apps.py`, `tools/drills/data_apps_drill.py` |
| P-086 | Deterministic event stream replay for the inspector (PCAP-X29) | done | `packages/strelton/replay.py`, `tools/drills/replay_drill.py` |

## Wave PW5/PW6 gap closure — capture, streams and operational signals

| Item | Description | Status | Evidence |
|---|---|---|---|
| P-087 | Opt-in typed attachments with size and count caps (PCAP-E32) | done | `packages/strelton/attachments.py`, `tools/drills/attachments_drill.py`, `docs/adr/0065-opt-in-capture.md` |
| P-088 | Streaming and websocket spans with timing and counts (PCAP-T14) | done | `packages/strelton/streaming.py`, `tools/drills/streaming_drill.py`, `docs/adr/0066-operational-signals.md` |
| P-089 | Opt-in bounded stdout and stderr capture with redaction (PCAP-L08) | done | `packages/strelton/print_capture.py`, `tools/drills/print_capture_drill.py`, `docs/adr/0065-opt-in-capture.md` |
| P-090 | Success ratio, latency SLO and error-budget burn (PCAP-M06) | done | `packages/strelton/slo.py`, `tools/drills/slo_drill.py` |
| P-091 | Worker restart, timeout, kill and recycle health (PCAP-H09) | done | `packages/strelton/worker_health.py`, `tools/drills/worker_health_drill.py` |
| P-092 | Bounded working-directory disk and tmp usage (PCAP-H15) | done | `packages/strelton/disk_usage.py`, `tools/drills/disk_usage_drill.py` |
| P-093 | Rate-limited health threshold alarms (PCAP-H12) | done | `packages/strelton/health_alarms.py`, `tools/drills/health_alarms_drill.py` |
| P-094 | Provider flag adapters and flag change breadcrumbs (PCAP-F03, F04) | done | `packages/strelton/feature_flags.py`, `tools/drills/feature_flags_drill.py` |
| P-095 | Token and cost budgets with per-user attribution and stream abort tracking (PCAP-A07, A08) | done | `packages/strelton/ai_budgets.py`, `tools/drills/ai_budgets_drill.py` |
| P-096 | Luigi, Kedro, Snakemake and dbt adapters plus dataset counts (PCAP-J05, J07) | done | `packages/strelton/orchestration.py`, `tools/drills/orchestration_drill.py` |

| P-097 | Domain package layout with compatibility re-exports (P-001, P-003) | done | `packages/strelton/{core,observability,runtime,integrations,ai,ops}`, `docs/adr/0067-domain-packages.md` |

| P-098 | Deployment and frozen application detection (PCAP-J11, PW6 serverless breadth) | done | `runtime/deployment.py`, `tools/drills/deployment_drill.py` |
| P-099 | Cron timer parsing for uninstrumented jobs (PCAP-J11) | done | `runtime/timers.py`, `tools/drills/timers_drill.py` |
| P-100 | Data app breadth: Dash, Panel, NiceGUI, Reflex and Shiny decorators (PW6) | done | `integrations/data_apps.py`, `tools/drills/data_apps_drill.py` |

| P-101 | Release 0.4.1: absolute stack frame paths and changelog order | done | `core/stack.py`, `CHANGELOG.md`, `tools/drills/stack_drill.py` |

| P-102 | PW7 model serving detection and health for vLLM, Triton, TorchServe, BentoML, Ray Serve and TGI (PCAP-A13) | done | `ai/model_serving.py`, `tools/drills/model_serving_drill.py`, `docs/adr/0068-model-serving-gpu.md` |
| P-103 | PW7 GPU health counters through optional NVML with provider injection (PCAP-A15) | done | `ai/gpu_health.py`, `tools/drills/gpu_health_drill.py`, `docs/adr/0068-model-serving-gpu.md` |

| P-104 | PW7 notebook environment detection and strict notebook privacy (PCAP-J10) | done | `runtime/notebooks.py`, `tools/drills/notebooks_drill.py`, `docs/adr/0069-notebooks-batch.md` |
| P-105 | PW7 batch runtime detection and count-only job summaries (PCAP-J12) | done | `runtime/batch.py`, `tools/drills/batch_drill.py`, `docs/adr/0069-notebooks-batch.md` |

| P-106 | PW7 continuous profiling with bounded recent windows (PCAP-P05) | done | `observability/continuous_profile.py`, `tools/drills/continuous_profile_drill.py`, `docs/adr/0070-continuous-profile.md` |

| P-107 | PW7 tuning playbooks with canary, approval, receipts and undo (D-LOOP-014) | done | `ops/playbooks.py`, `tools/drills/playbooks_drill.py`, `docs/adr/0071-tuning-playbooks.md` |

| P-108 | PW7 cost per endpoint arithmetic and assumptions (D-LOOP-015) | done | `observability/endpoint_cost.py`, `tools/drills/endpoint_cost_drill.py`, `docs/adr/0072-endpoint-cost.md` |

| P-109 | PW7 prompt-injection and jailbreak signal counts without content (PCAP-A06) | done | `ai/prompt_signals.py`, `tools/drills/ai_signals_drill.py`, `docs/adr/0073-ai-safety-evaluation-resilience.md` |
| P-110 | PW7 evaluation hooks linking feedback to call ids (PCAP-A09) | done | `ai/evaluations.py`, `tools/drills/ai_signals_drill.py`, `docs/adr/0073-ai-safety-evaluation-resilience.md` |
| P-111 | PW7 model fallback, retry and rate-limit visibility (PCAP-A11) | done | `ai/model_resilience.py`, `tools/drills/ai_signals_drill.py`, `docs/adr/0073-ai-safety-evaluation-resilience.md` |

| P-112 | PW7 vector database spans with counts and latencies only (PCAP-A10) | done | `ai/vector_stores.py`, `tools/drills/vector_stores_drill.py`, `docs/adr/0074-vector-stores-ml-runtime.md` |
| P-113 | PW7 PyTorch, TensorFlow and JAX runtime facts without heavy imports (PCAP-A14) | done | `ai/ml_runtime.py`, `tools/drills/ml_runtime_drill.py`, `docs/adr/0074-vector-stores-ml-runtime.md` |

| P-114 | PW7 supply-chain metadata checks for duplicates, typosquats and unowned entries (PCAP-X08) | done | `ops/supply_chain.py`, `tools/drills/supply_chain_drill.py`, `docs/adr/0075-supply-chain-checks.md` |

| P-115 | PW7 pandas and polars operation timing with sampling and no data contents (PCAP-D11) | done | `runtime/data_jobs.py`, `tools/drills/data_jobs_drill.py`, `docs/adr/0076-data-jobs.md` |
| P-116 | PW7 Spark and Ray job wrappers with driver and task counts only (PCAP-J12) | done | `runtime/data_jobs.py`, `tools/drills/data_jobs_drill.py`, `docs/adr/0076-data-jobs.md` |

| P-117 | PW8 training run step, throughput, checkpoint, failure and restart summaries (PCAP-A16) | done | `ai/training_runs.py`, `tools/drills/training_runs_drill.py`, `docs/adr/0078-pw8-training-data-threats.md` |
| P-118 | PW8 data loading GPU idle and worker starvation hints (PCAP-A17) | done | `ai/data_loading.py`, `tools/drills/data_loading_drill.py`, `docs/adr/0078-pw8-training-data-threats.md` |
| P-119 | PW8 opt-in SQL injection and SSRF pattern counters without payloads (PCAP-X10) | done | `ops/threat_signals.py`, `tools/drills/threat_signals_drill.py`, `docs/adr/0078-pw8-training-data-threats.md` |
| P-120 | PW8 flat package source at `packages/strelton` with wheel force-include | done | `packages/strelton/pyproject.toml`, `tools/verify.sh`, `tools/drillkit/sandbox.py`, `docs/adr/0077-flat-package-layout.md` |

| P-121 | PW8 GUI framework exception hooks with metadata-only privacy (PW8 GUI scope) | done | `integrations/gui.py`, `tools/drills/gui_frameworks_drill.py`, `docs/adr/0079-gui-and-remote-profile.md` |
| P-122 | PW8 host-agent out-of-process profiling with approval and stack-only results (PCAP-P10) | done | `observability/remote_profile.py`, `tools/drills/remote_profile_drill.py`, `docs/adr/0079-gui-and-remote-profile.md` |

| P-123 | PW8 Databricks, SageMaker, Vertex AI and Azure ML job wrappers with counts only (PCAP-J12, PW8) | done | `runtime/ml_jobs.py`, `tools/drills/ml_jobs_drill.py`, `docs/adr/0080-cloud-ml-jobs.md` |

| P-124 | PW9 Pyodide and Cloudflare Workers constrained runtime with fetch delivery (PCAP-D12, PW9) | done | `runtime/constrained.py`, `tools/drills/constrained_runtime_drill.py`, `docs/adr/0081-constrained-runtimes.md` |

| P-125 | PW10 release gate with aligned versions, artifact audit, provenance, SBOM and size table (PCAP-M16, PW10) | done | `tools/release_gate.py`, `tools/drills/release_gate_drill.py`, `docs/adr/0082-release-gate.md`, `docs/release/` |

| P-126 | Python 3.9 floor proven: postponed annotations in all runtime modules, generated interpreter matrix and `py39-compat` drill | done | `packages/strelton`, `tools/compat_matrix.py`, `tools/drills/py39_compat_drill.py`, `docs/adr/0083-python39-compat.md`, `docs/workbook/COMPAT.md` |

| P-127 | Version 1.0.0 release: README, licence, package metadata, launcher exit-code fidelity, release bundle and tag | done | `README.md`, `LICENSE`, `tools/pack_release.py`, `docs/adr/0084-v1-release.md`, `CHANGELOG.md` |

| P-128 | Close DEC-P1..DEC-P10 in the decision ledger with accepted ADR links | done | `docs/workbook/DECISIONS.md` |

| P-129 | Add an SDK soak harness with memory and thread bounds, plus the `sdk-soak` drill | done | `tools/soak.py`, `tools/drills/sdk_soak_drill.py`, `docs/adr/0085-sdk-soak-harness.md`, `EVIDENCE/baseline/SDK-SOAK.md` |

| P-130 | Generate the configuration, public API and integration reference, with a drift-check drill | done | `tools/gen_reference.py`, `docs/reference/`, `tools/drills/reference_drill.py`, `docs/adr/0086-generated-reference.md`, `EVIDENCE/drills/reference/` |
| P-131 | Map every workbook edge case to a registered drill and add the `edge-catalog` coverage gate | done | `docs/workbook/EDGE-CASES.md`, `tools/edge_catalog.py`, `tools/drills/edge_catalog_drill.py`, `docs/adr/0087-edge-case-catalog.md`, `EVIDENCE/drills/edge-catalog/` |
| P-132 | Populate the Sentry baseline columns in the scorecard and add the `scorecard` gate | done | `tools/scorecard.py`, `docs/workbook/SCORECARD.md`, `docs/workbook/EVIDENCE/scorecard/scorecard.json`, `tools/drills/scorecard_drill.py`, `docs/adr/0088-scorecard-baseline.md`, `EVIDENCE/drills/scorecard/` |
| P-133 | Add runtime drills for symlinked frames, warning errors, MemoryError capture and spawn/forkserver children | done | `tools/drills/edge_runtime_drill.py`, `docs/workbook/EDGE-CASES.md`, `docs/adr/0089-edge-runtime-cases.md`, `EVIDENCE/drills/edge-runtime/` |
| P-134 | Expand `edge-runtime` to editable installs, fork-in-thread, double fork, gevent, PyPy, subinterpreters, pytest and Docker | done | `tools/drills/edge_runtime_drill.py`, `docs/workbook/EDGE-CASES.md`, `docs/adr/0090-expanded-edge-runtime.md`, `EVIDENCE/drills/edge-runtime/` |
| P-135 | Add resumable seven-day soak runner and smoke evidence | done | `tools/soak_week.py`, `docs/workbook/SOAK-RUNBOOK.md`, `docs/workbook/EVIDENCE/soak/weekly-smoke.json`, `docs/adr/0091-owner-run-release-activities.md` |
| P-136 | Add signed release attestation tool and development-key signature | done | `tools/sign_release.py`, `docs/workbook/SIGNING.md`, `docs/adr/0091-owner-run-release-activities.md` |
| P-137 | Add external review packet with scope, evidence, questions and sign-off | done | `docs/workbook/EXTERNAL-REVIEW.md`, `docs/adr/0091-owner-run-release-activities.md` |
| P-138 | Verify spawn on Linux, macOS and Windows through GitHub Actions | done | `.github/workflows/edge-os.yml`, `tools/drills/os_spawn_drill.py`, `docs/workbook/EVIDENCE/os-spawn/`, `docs/adr/0092-cross-os-and-gpu-validation.md` |
| P-139 | Add GPU-shaped OOM and NCCL error drill with CPU PyTorch | done | `tools/drills/gpu_soft_drill.py`, `docs/workbook/EDGE-CASES.md`, `docs/adr/0092-cross-os-and-gpu-validation.md` |
| P-140 | Sign release checksums with Sigstore keyless GitHub OIDC | done | `.github/workflows/sign-release.yml`, `docs/workbook/SIGNING.md`, `docs/workbook/EVIDENCE/sigstore/`, `docs/adr/0093-sigstore-keyless-signing.md` |
| P-141 | Record all owner decisions with status and evidence | done | `docs/workbook/OWNER-DECISIONS.md`, `docs/adr/0094-owner-decision-record.md` |
| P-142 | Release version 1.1.0 on a new branch with signed artifacts | done | `CHANGELOG.md`, `tools/sign_release.py`, `.github/workflows/sign-release.yml`, `docs/workbook/EXTERNAL-REVIEW.md` |

| P-143 | Sentry 3.1.0 parity: crons module, APScheduler monitor conversion, HTTP server span attributes, longest rate-limit window and safe regex matching | done | `packages/strelton/crons.py`, `packages/strelton/integrations/apscheduler.py`, `packages/strelton/integrations/web.py`, `packages/strelton/core/matching.py`, `tools/drills/sdk_parity_drill.py`, `docs/adr/0095-sentry-3-1-parity.md` |
| P-144 | Publish 1.3.0 and 1.3.1 wheels to PyPI, complete the wheel contents, add the APScheduler extra, rewrite the README and support self-hosted DSN allowlists | done | `packages/strelton/pyproject.toml`, `packages/strelton/core/config.py`, `packages/strelton/_facade.py`, `README.md`, `CHANGELOG.md`, `https://pypi.org/project/strelton/` |

## Checkpoints

| Wave | Report | Status |
|---|---|---|
| PW0–PW10 | `docs/workbook/FINAL-REPORT.md` | complete; release activities listed in the final report |

## Open owner questions

See `docs/workbook/DECISIONS.md` and workbook section 1.4 (Q-P1..Q-P11).

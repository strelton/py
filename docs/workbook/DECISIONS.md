# DECISIONS — ADR Index

Architecture Decision Records live in `docs/adr/`. Each file is `NNNN-short-title.md`.

## Owner decisions from the workbook (section 1.2)

Each is accepted and recorded in an existing ADR. The links below point to the
implementation record; no duplicate ADR files were created.

| ID | Decision | ADR | Status |
|---|---|---|---|
| DEC-P1 | One cloud, one contract shared with the JavaScript SDK | [0053](../adr/0053-cloud-contract-alignment.md) | accepted |
| DEC-P2 | One pure-Python core wheel (`strelton`), companion distributions | [0002](../adr/0002-repository-layout.md) | accepted |
| DEC-P3 | Support Python 3.9+ for the first stable line; 3.13/3.14 free-threaded first-class from Wave 3 | [0083](../adr/0083-python39-compat.md) | accepted |
| DEC-P4 | Transport uses the standard library in a worker thread | [0009](../adr/0009-transport.md) | accepted |
| DEC-P5 | Pure-Python Ed25519 verifier, no hard dependency | [0018](../adr/0018-ed25519-key-bundle.md) | accepted |
| DEC-P6 | `contextvars` as the context mechanism on every version | [0007](../adr/0007-scope-stack.md) | accepted |
| DEC-P7 | Performance product is a first-class deliverable | [0064](../adr/0064-profiler-and-platform-breadth.md) | accepted |
| DEC-P8 | Source context off by default; locals never collected by default | [0033](../adr/0033-locals-source-context.md) | accepted |
| DEC-P9 | No-docstring rule is deliberate; docs generated from type hints/schemas | [0003](../adr/0003-tooling-and-gates.md) | accepted |
| DEC-P10 | Monorepo `strelton-py`, hatchling, uv, ruff (no suppressions), strict type checker, tokenize conformance tool | [0002](../adr/0002-repository-layout.md) | accepted |

## ADRs created

| ADR | Title | Status | Date |
|---|---|---|---|
| [0001](../adr/0001-rebrand-to-strelton.md) | Rebrand Brasier to Strelton | accepted | 2026-12-13 |
| [0002](../adr/0002-repository-layout.md) | Repository layout (uv workspace, src core) | accepted | 2026-12-13 |
| [0003](../adr/0003-tooling-and-gates.md) | Tooling and gates (hatchling, uv, ruff, mypy, conformance) | accepted | 2026-12-13 |
| [0004](../adr/0004-safe-value-handling.md) | Safe value handling and serialisation | accepted | 2026-12-13 |
| [0005](../adr/0005-stack-extraction.md) | Stack extraction and exception chains | accepted | 2026-12-13 |
| [0006](../adr/0006-exception-hooks.md) | Exception hook chaining | accepted | 2026-12-13 |
| [0007](../adr/0007-scope-stack.md) | Scope stack (global, isolation, current) | accepted | 2026-12-13 |
| [0008](../adr/0008-process-model.md) | Process model and fork handling | accepted | 2026-12-13 |
| [0009](../adr/0009-transport.md) | Queue and transport | accepted | 2026-12-13 |
| [0010](../adr/0010-connection-key-safety.md) | Connection string and key safety | accepted | 2026-12-13 |
| [0011](../adr/0011-config-dry-run-inspector.md) | Typed config, dry run and inspector | accepted | 2026-12-13 |
| [0012](../adr/0012-web-wrappers.md) | WSGI and ASGI wrappers | accepted | 2026-12-13 |
| [0013](../adr/0013-public-facade.md) | Public facade and lazy import gate | accepted | 2026-12-13 |
| [0014](../adr/0014-cli-skeleton.md) | CLI skeleton | accepted | 2026-12-13 |
| [0015](../adr/0015-tracing.md) | Tracing core, propagation and HTTP instrumentation | accepted | 2026-12-13 |
| [0016](../adr/0016-redaction-engine.md) | Always-on redaction engine | accepted | 2026-12-13 |
| [0017](../adr/0017-consent-and-purge.md) | Consent categories, request scopes and withdrawal purge | accepted | 2026-12-13 |
| [0018](../adr/0018-ed25519-key-bundle.md) | In-package Ed25519 verification and key bundle loading | accepted | 2026-12-13 |
| [0019](../adr/0019-breadcrumbs-logging-detection.md) | Bounded breadcrumbs, logging bridge and release detection | accepted | 2026-12-13 |
| [0020](../adr/0020-ignore-control-flow-dedupe.md) | Ignore lists, control-flow policy and deduplication | accepted | 2026-12-13 |
| [0021](../adr/0021-exception-groups-notes.md) | ExceptionGroup trees and notes | accepted | 2026-12-13 |
| [0022](../adr/0022-reloader-duplicate-init.md) | Reloader detection and duplicate initialisation | accepted | 2026-12-13 |
| [0023](../adr/0023-check-ins-monitor-run.md) | Check-ins, monitor and launcher | accepted | 2026-12-13 |
| [0024](../adr/0024-aws-lambda-wrapper.md) | AWS Lambda wrapper and cold-start basics | accepted | 2026-12-13 |
| [0025](../adr/0025-runtime-health.md) | Runtime health facts | accepted | 2026-12-13 |
| [0026](../adr/0026-structured-logs.md) | Structured logs and adapters | accepted | 2026-12-13 |
| [0027](../adr/0027-metrics-histograms.md) | Metrics and mergeable histograms | accepted | 2026-12-13 |
| [0028](../adr/0028-sessions.md) | Sessions and release health inputs | accepted | 2026-12-13 |
| [0029](../adr/0029-crash-files.md) | faulthandler crash files | accepted | 2026-12-13 |
| [0030](../adr/0030-database-spans.md) | Database spans and statement sanitisation | accepted | 2026-12-13 |
| [0031](../adr/0031-concurrency-free-threaded.md) | Concurrency and free-threaded interpreter support | accepted | 2026-12-13 |
| [0032](../adr/0032-queues.md) | Queue spans and trace continuation | accepted | 2026-12-13 |
| [0033](../adr/0033-locals-source-context.md) | Opt-in locals, source context and source bundles | accepted | 2026-12-13 |
| [0034](../adr/0034-doctor-manifest.md) | Full doctor and data manifest | accepted | 2026-12-13 |
| [0035](../adr/0035-n-plus-one.md) | N+1 detection and slow span enrichment | accepted | 2026-12-13 |
| [0036](../adr/0036-explain-inventory.md) | Interactive explain and import-time inventory | accepted | 2026-12-13 |
| [0037](../adr/0037-schedulers.md) | Scheduler adapters and catch-up policy | accepted | 2026-12-13 |
| [0038](../adr/0038-more-frameworks.md) | Additional framework adapters | accepted | 2026-12-13 |
| [0039](../adr/0039-local-server.md) | Local development server v0 and inspector | accepted | 2026-12-13 |
| [0040](../adr/0040-wizard.md) | Wizard v1 detection, preview, apply, verify and undo | accepted | 2026-12-13 |
| [0041](../adr/0041-remote-config.md) | Signed remote configuration and dynamic sampling | accepted | 2026-12-13 |
| [0042](../adr/0042-impact-hashing.md) | User impact and tenant hashing | accepted | 2026-12-13 |
| [0043](../adr/0043-dependency-audit.md) | Dependency inventory and configuration audit | accepted | 2026-12-13 |
| [0044](../adr/0044-coldstart.md) | Cold start and import time analysis | accepted | 2026-12-13 |
| [0045](../adr/0045-diskqueue.md) | Crash-safe disk queue | accepted | 2026-12-13 |
| [0046](../adr/0046-feature-flags.md) | Feature flags | accepted | 2026-12-13 |
| [0047](../adr/0047-pools.md) | Pool saturation observations | accepted | 2026-12-13 |
| [0048](../adr/0048-loopwatch.md) | Event-loop stall sampling | accepted | 2026-12-13 |
| [0049](../adr/0049-accounting.md) | Per-request CPU and allocation accounting | accepted | 2026-12-13 |
| [0050](../adr/0050-memory.md) | Memory growth and OOM prediction | accepted | 2026-12-13 |
| [0051](../adr/0051-otel-bridge.md) | OpenTelemetry bridge | accepted | 2026-12-13 |
| [0052](../adr/0052-hostagent.md) | Host agent link | accepted | 2026-12-13 |
| [0053](../adr/0053-cloud-contract-alignment.md) | Cloud contract alignment with the JavaScript SDK | accepted | 2026-12-13 |
| [0061](../adr/0061-tail-sampling.md) | Tail sampling with bounded error priority | accepted | 2026-12-13 |
| [0062](../adr/0062-ai-telemetry.md) | AI telemetry, agent steps and content policy | accepted | 2026-12-13 |
| [0063](../adr/0063-advisors-and-verification.md) | Advisors, verification and approval boundaries | accepted | 2026-12-13 |
| [0064](../adr/0064-profiler-and-platform-breadth.md) | Profiler breadth and platform integrations | accepted | 2026-12-13 |
| [0065](../adr/0065-opt-in-capture.md) | Opt-in attachments and print capture | accepted | 2026-12-13 |
| [0066](../adr/0066-operational-signals.md) | Streaming, SLO and operational health signals | accepted | 2026-12-13 |
| [0067](../adr/0067-domain-packages.md) | Domain packages with compatibility re-exports | accepted | 2026-12-13 |
| [0068](../adr/0068-model-serving-gpu.md) | Model serving and GPU health | accepted | 2026-12-13 |
| [0069](../adr/0069-notebooks-batch.md) | Notebooks and batch platforms | accepted | 2026-12-13 |
| [0070](../adr/0070-continuous-profile.md) | Continuous profiling windows | accepted | 2026-12-13 |
| [0071](../adr/0071-tuning-playbooks.md) | Tuning playbooks with approvals and receipts | accepted | 2026-12-13 |
| [0072](../adr/0072-endpoint-cost.md) | Cost per endpoint method and assumptions | accepted | 2026-12-13 |
| [0073](../adr/0073-ai-safety-evaluation-resilience.md) | AI safety, evaluation and resilience signals | accepted | 2026-12-13 |
| [0074](../adr/0074-vector-stores-ml-runtime.md) | Vector stores and ML runtime facts | accepted | 2026-12-13 |
| [0075](../adr/0075-supply-chain-checks.md) | Supply-chain metadata checks | accepted | 2026-12-13 |
| [0076](../adr/0076-data-jobs.md) | Data operations and distributed job summaries | accepted | 2026-12-13 |
| [0077](../adr/0077-flat-package-layout.md) | Flat package source under packages | accepted | 2026-12-13 |
| [0078](../adr/0078-pw8-training-data-threats.md) | Training runs, data loading and threat signals | accepted | 2026-12-13 |
| [0079](../adr/0079-gui-and-remote-profile.md) | GUI hooks and host-agent profiling | accepted | 2026-12-13 |
| [0080](../adr/0080-cloud-ml-jobs.md) | Cloud ML job wrappers | accepted | 2026-12-13 |
| [0081](../adr/0081-constrained-runtimes.md) | Constrained runtimes and fetch delivery | accepted | 2026-12-13 |
| [0082](../adr/0082-release-gate.md) | Release gate, provenance and size table | accepted | 2026-12-13 |
| [0083](../adr/0083-python39-compat.md) | Python 3.9 compatibility and matrix refresh | accepted | 2026-12-13 |
| [0085](../adr/0085-sdk-soak-harness.md) | SDK soak harness | accepted | 2026-12-13 |
| [0086](../adr/0086-generated-reference.md) | Generated configuration, API and integration reference | accepted | 2026-12-13 |
| [0087](../adr/0087-edge-case-catalog.md) | Edge-case catalog coverage ledger | accepted | 2026-12-13 |
| [0088](../adr/0088-scorecard-baseline.md) | Scorecard baseline columns | accepted | 2026-12-14 |
| [0089](../adr/0089-edge-runtime-cases.md) | Runtime cases for feasible edge cases | accepted | 2026-12-14 |
| [0090](../adr/0090-expanded-edge-runtime.md) | Expanded edge-runtime matrix | accepted | 2026-12-14 |
| [0091](../adr/0091-owner-run-release-activities.md) | Owner-run release activities | accepted | 2026-12-14 |
| [0092](../adr/0092-cross-os-and-gpu-validation.md) | Cross-OS and GPU-shaped validation | accepted | 2026-12-14 |
| [0093](../adr/0093-sigstore-keyless-signing.md) | Sigstore keyless release signature | accepted | 2026-12-14 |
| [0094](../adr/0094-owner-decision-record.md) | Owner decision record | accepted | 2026-12-14 |

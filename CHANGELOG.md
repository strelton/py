# Changelog

All notable changes to the Strelton Python SDK are recorded here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
The project uses [Semantic Versioning](https://semver.org/spec/v2.0.0.html).
Entries are newest first and describe work landed in this repository.

## [1.3.1] - 2026-12-14

### Added

- `allowed_hosts` on `strelton.init` and the `STRELTON_ALLOWED_HOSTS`
  environment variable, so self-hosted endpoints outside the default
  `strelton.io` allowlist can be configured without patching the SDK.

### Fixed

- README DSN examples now use an allowlisted host and explain that `bra_pat_`
  and `bra_sa_` credentials are management keys, not runtime ingest keys.

### Verification

- `config` and `facade` drills cover the new host allowlist paths.
- Conformance, Ruff, mypy and the full drill suite pass.

## [1.3.0] - 2026-12-14

### Added

- Sentry 3.1.0 parity for cron monitors: `strelton.crons` with
  `capture_checkin`, `MonitorStatus` and `monitor`, generated check-in ids,
  `monitor_slug`, `monitor_config`, and `APSchedulerIntegration` with crontab
  and interval conversion, timezone names and executor patching.
- HTTP server spans now carry standard request attributes at span start,
  including `http.request.method`, `url.path`, `url.full`,
  `network.protocol.name`, `server.address`, `server.port`,
  `client.address` and `user_agent.original`.
- Rate-limit parsing keeps the longest window across all categories in a
  single `X-Sentry-Rate-Limits` header.
- `strelton.core.matching.match_regex_list` tolerates empty and invalid
  patterns without raising `IndexError` or `re.error`.
- `apscheduler` package extra.
- PyPI-ready README with install, DSN, tracing, cron, framework, CLI and
  troubleshooting guidance.

### Changed

- `strelton.init` runs `setup` or `setup_once` on integration objects passed
  through `integrations=[...]`.
- `capture_check_in` accepts an omitted check-in id and reference-compatible
  monitor fields while preserving the existing positional API.
- Version aligned to `1.3.0` across the package, workspace, `uv.lock`,
  drill-kit and release drill.

### Fixed

- The wheel now includes the top-level `crons`, `logger`, `metrics` and
  `profiler` modules. Earlier wheels omitted them because only a fixed list of
  top-level files was mapped into the wheel.
- Scheduler wrappers are marked so APScheduler monitor integration does not
  create duplicate check-ins when `instrument_apscheduler` is also used.

### Verification

- Conformance, Ruff and mypy pass.
- The full drill suite passes, including `sdk-parity`, `jobs`, `schedulers`,
  `web`, `scopes`, `reference`, `py39-compat` and `release-pack`.
- A clean virtual environment installs the wheel and exercises the public
  package, CLI and cron modules.

## [1.2.0] - 2026-12-14

### Added

- Top-level scope API: `get_current_scope`, `get_global_scope`,
  `get_isolation_scope`, `new_scope`, `isolation_scope`, `set_tag`, `set_tags`,
  `set_context`, `set_extra`, `set_user`, `set_level`, `set_attribute`,
  `set_attributes` and `remove_attribute`.
- Lifecycle hooks: `before_send`, `before_send_transaction`,
  `before_breadcrumb`, `event_scrubber` and `attach_stacktrace`.
- Attachments through `add_attachment` and the scope, with metadata, SHA-256
  and optional base64 payload.
- `strelton.metrics` with `count`, `gauge`, `distribution`, histogram and
  cardinality helpers; `strelton.logger` with severity helpers; and
  `strelton.profiler` with process-wide start and stop.
- Application sessions with `start_session`, `end_session` and
  `capture_session`.
- Trace helpers: `new_trace`, `get_traceparent`, `get_baggage`,
  `get_current_span` and `set_transaction_name`.
- `start_timestamp` on spans and transactions, plus `traces_sampler`.
- Public `Scope` with tag, context, extra, user, level, attribute,
  fingerprint and attachment accessors; scope context managers now yield the
  active scope.
- `configure_scope` accepts a callback or works as a context manager.
- `trace` works both as `@trace` and `@trace(...)`; spans accept `parent_span`,
  `bind`, `source`, `start_timestamp` and the `transaction` keyword, and bind
  to the current context on creation.
- Span helpers: `get_attributes`, `set_attributes`, `remove_attribute`,
  `add_links`, `end`, `active`, `start_timestamp` and `end_timestamp`.
- `last_event_id`, `flush_async` and tuple exception capture.
- Transport rate-limit state that honours `Retry-After` and rate-limit headers
  and keeps the longest active window.
- List fingerprints for custom grouping.
- `metrics.timing`, profiler sampling constants and a `running` state; the
  profiler starts automatically when `profiles_sample_rate` is positive.
- `before_send` and `before_send_transaction` now drop events when the hook
  returns `None`.
- `sdk-parity` drill covering the new surface.

### Changed

- Scope values now apply tags, contexts, extras, user, level, attributes,
  transaction and attachments directly to events.
- Message and exception events carry an explicit level before scope merge.
- Attachment metadata bypasses generic value redaction while the rest of the
  event is still redacted.
- Version aligned to `1.2.0` across the package, workspace, `uv.lock` and
  drill-kit.

### Verification

- Existing facade, filter, attachment, metric, log, trace, session, profiling,
  scope and transport drills pass.
- The new `sdk-parity` drill passes.

## [1.1.0] - 2026-12-14

### Added

- Cross-OS spawn workflow for Linux, macOS and Windows with committed runner
  evidence.
- GPU-shaped OOM and NCCL timeout drill using CPU PyTorch error classes in the
  main process and a spawned worker.
- Sigstore keyless signing of the release checksums through the GitHub Actions
  OIDC identity.
- Owner decision record for `Q-P1` to `Q-P11`.
- ADRs 0092 to 0094.

### Changed

- `tools/sign_release.py --verify` recomputes every artifact size and SHA-256
  named in the attestation, so a signed but modified artifact fails.
- The soak runner retries a failed chunk instead of counting it as completed.
- The release signing workflow takes the tag as a dispatch input and derives
  the certificate identity from the branch that runs it.
- Release version aligned to `1.1.0` across the package, workspace, `uv.lock`
  and drill-kit.

### Verification

- 119 drills pass, including cross-OS spawn and GPU-shaped errors.
- 54 edge cases: 53 covered, 1 simulated, 0 partial.
- Conformance, Ruff and mypy pass.
- Release gate reports zero problems for the 1.1.0 wheel and sdist.

## [1.0.0] - 2026-12-13

### Added

- User README at the repository root and in the package, covering install,
  quick start, tracing, jobs, CLI, privacy, compatibility and development.
- `LICENSE` with the proprietary notice.
- `tools/pack_release.py` release bundles with wheel, sdist, docs, ADRs,
  compatibility matrix, `RELEASE.json` and `SHA256SUMS`.
- Optional full evidence bundle for review.
- ADR 0084 recording the 1.0 stability and packaging decisions.
- Project URLs, keywords and Python 3.9-3.13 classifiers in package metadata.

### Changed

- Version aligned to `1.0.0` across the package, workspace, `uv.lock` and
  drill-kit.
- `strelton-run` now returns the target exit code and writes no result text to
  stdout.
- The release gate ignores release bundle archives when auditing the wheel and
  sdist.

### Verification

- 111 drills pass, including the new launcher exit-code and quiet-output checks.
- Conformance, Ruff and mypy pass.
- Six interpreters import every runtime module.
- Release gate reports zero problems for the 1.0.0 wheel and sdist.

## [0.5.6] - 2026-12-13

### Fixed

- Python 3.9 imports for all runtime modules. PEP 604 union annotations now use
  postponed evaluation, so importing `strelton`, domain packages and `_compat`
  shims no longer raises `TypeError` on the 3.9 floor.

### Added

- `tools/compat_matrix.py` importing every runtime module on CPython 3.9–3.13
  and free-threaded 3.13, and generating `docs/workbook/COMPAT.md`.
- `py39-compat` drill guarding the 3.9 floor.

## [0.5.5] - 2026-12-13

### Added

- `tools/release_gate.py` checking version alignment across the package,
  `uv.lock`, drill-kit, changelog and tag, plus artifact metadata, `py.typed`,
  `.pth` files and package-root metadata.
- Generated release `SIZE.md`, `PROVENANCE.md`, SPDX `SBOM.json` and
  `provenance.json` with artifact hashes and evidence counts.
- `release-gate` drill covering clean artifacts and common packaging faults.

## [0.5.4] - 2026-12-13

### Added

- Pyodide and Cloudflare Python Workers detection as constrained runtimes with
  no threads, sockets, subprocesses or filesystem access.
- `FetchTransport` for host-runtime `fetch` delivery with bounded bodies,
  optional retries and sent/failed/dropped counters.
- `constrained-runtime` drill covering detection, delivery, failures, body caps
  and capability reporting.

## [0.5.3] - 2026-12-13

### Added

- Databricks, SageMaker, Vertex AI and Azure ML job detection and wrappers.
  Summaries cover driver flag, task, worker, stage and record counts, failures,
  status and duration. Environment values, hyperparameters and data are never
  included.
- `ml-jobs` drill covering detection, wrappers, failure paths and privacy.

## [0.5.2] - 2026-12-13

### Added

- GUI exception hooks for Qt (PySide and PyQt), Tkinter, Kivy and wxPython.
  Hooks cover `sys.excepthook`, Tkinter callback errors and Qt `notify` without
  importing GUI libraries. The default event is metadata-only.
- Host-agent out-of-process profiling requests with an explicit approval id,
  bounded sample counts, stack-only results and denied/error statuses.
- `gui-frameworks` and `remote-profile` drills.

## [0.5.1] - 2026-12-13

### Added

- Training run summaries for step time, throughput, checkpoint time, failure
  categories, restarts and status. No data, weights or exception messages.
- Data loading bottleneck detection with GPU idle ratio, input wait time and
  worker starvation hints. No input contents.
- Opt-in SQL injection and SSRF-shaped pattern counters with route and method
  totals. Patterns are counted; payloads are never stored.
- `training-runs`, `data-loading` and `threat-signals` drills.

### Changed

- Package source is flat at `packages/strelton/` instead of
  `packages/strelton/src/strelton/`. Wheel force-includes the package root.
- Drill and gate commands use `PYTHONPATH=packages:tools` and
  `mypy packages/strelton`.

## [0.5.0] - 2026-12-13

### Added

- Data-operation timing summaries for pandas and polars with opt-in sampling.
  Records library, operation, duration, row count and status only.
- `instrument_data_operation` decorator with synchronous and asynchronous
  support and bounded retention.
- Spark, Ray and Dask job summaries for tasks, stages, partitions, records,
  failures, status and duration. Counts only; no data contents.
- `data-jobs` drill covering sampling, row counts, asynchronous calls, job
  counters, exception accounting, privacy and bounds.
- Compatibility re-export for `strelton.data_jobs`.

## [0.4.9] - 2026-12-13

### Added

- Supply-chain audit for duplicate distribution names, missing metadata,
  typosquat candidates against a trusted name list and top-level site-packages
  entries not owned by an installed distribution.
- `audit_distributions` works on injected metadata; `scan_installed` reads
  distribution metadata and optional directory entry names without reading file
  contents.
- Findings are bounded by `max_findings`, report truncation, and emit a
  `supply_chain` event with names, versions and kinds only.
- `supply-chain` drill covering normalisation, duplicate names, typosquat
  detection, missing metadata, unowned entries, truncation and installed scan.
- Compatibility re-export for `strelton.supply_chain`.

## [0.4.8] - 2026-12-13

### Added

- Vector-store spans and call summaries for pgvector, Qdrant, Weaviate,
  Pinecone, Chroma and FAISS. Records store, operation, duration, result count,
  status and error type only; no vectors, ids or query content.
- `instrument_vector_call` decorator and `vector_store_span` context manager,
  with synchronous and asynchronous support.
- ML runtime facts for PyTorch, TensorFlow and JAX without importing them.
  Records device count, CUDA availability, compilation and recompilation
  counts, DataLoader workers and starvation, OOM counts and last memory summary.
- `vector-stores` and `ml-runtime` drills.
- Compatibility re-exports for `strelton.vector_stores` and
  `strelton.ml_runtime`.

## [0.4.7] - 2026-12-13

### Added

- Prompt-injection and jailbreak signal counts without prompt content. Signals
  cover instruction override, system-prompt requests, role escape, jailbreak,
  tool abuse and encoded payloads.
- Evaluation hooks that link user feedback labels and optional scores to call
  ids, with bounded retention and label summaries.
- Model resilience counters for attempts, retries, rate limits, errors,
  timeouts, fallback paths, average latency and maximum retry delay.
- `ai-signals` drill covering signal counts, content-free events, evaluation
  linking, bounded retention, resilience summaries and invalid inputs.
- Compatibility re-exports for `strelton.prompt_signals`,
  `strelton.evaluations` and `strelton.model_resilience`.

## [0.4.6] - 2026-12-13

### Added

- Cost per endpoint arithmetic from CPU milliseconds and an explicit price per
  CPU hour.
- `EndpointCostTable` merges requests by templated endpoint, bounds cardinality
  and collapses the smallest endpoint into `other` when the table is full.
- `normalise_endpoint` removes query strings and fragments and replaces UUIDs,
  long hexadecimal values and numeric path segments with stable placeholders.
- `calculate_endpoint_cost` and `endpoint_cost_event` return CPU hours, cost,
  cost per thousand requests and stated assumptions.
- `endpoint-cost` drill covering known CPU and price inputs, endpoint merging,
  cardinality collapse, sanitisation, request accounting, event shape and reset.
- Compatibility re-export for `strelton.endpoint_cost`.

## [0.4.5] - 2026-12-13

### Added

- Tuning playbooks with a typed action allowlist, value bounds, canary plans,
  headroom refusal and named approvals.
- `TuningPlaybook` proposals move through proposed, approved, applied, verified,
  inconclusive or undone states.
- Receipts record proposal, approval, apply, verification and undo steps.
- Verification reuses the existing guard-metric method and automatically undoes
  regressed or refused changes.
- Optional host-agent notifications carry proposal names, action kinds, phases,
  canary percent and receipt counts. Notification failures do not fail the
  playbook.
- `playbooks` drill covering approval enforcement, headroom refusal, canary
  ceilings, improved, regressed and inconclusive verdicts, receipts and undo.
- Compatibility re-export for `strelton.playbooks`.

## [0.4.4] - 2026-12-13

### Added

- Continuous profiling windows with a bounded ring of recent summaries.
- `ContinuousProfile` aggregates stack samples per window, caps unique stacks,
  counts dropped samples and keeps only the configured number of windows.
- `ContinuousProfiler` connects `SamplingProfiler` samples to the window
  aggregator through an optional observer.
- `continuous_profile_event` emits window counts and top stacks without source
  text or local values.
- `continuous-profile` drill covering window rotation, retention, drops,
  summaries, reset and sampler wiring.
- Compatibility re-export for `strelton.continuous_profile`.

## [0.4.3] - 2026-12-13

### Added

- Notebook environment detection for Jupyter, Papermill, Databricks, SageMaker,
  Vertex AI, Azure ML, Kaggle and Colab, using environment keys and imported
  modules.
- `notebook_job_event` with cell and execution counts, duration and status.
  Notebook metadata drops source, code, input, output, stdout and stderr keys.
- Strict notebook privacy defaults: source, outputs and locals stay off and
  consent defaults to strict.
- Batch runtime detection for Spark, Ray, Dask, Flink and Beam.
- `batch_job_event` and `BatchJobMetrics` with task, stage, partition, record,
  failure and duration counts. Payload, dataset and schema metadata are
  dropped.
- `batch` and `notebooks` drills, plus compatibility re-exports for
  `strelton.batch` and `strelton.notebooks`.

## [0.4.2] - 2026-12-13

### Added

- Model serving detection for vLLM, Triton, TorchServe, BentoML, Ray Serve and
  Hugging Face TGI. Detection uses environment keys and imported modules and
  records only the matched key or module names.
- `ModelServingHealth` for queue depth, batch size, tokens per second, time to
  first token, GPU memory, request and error totals, with negative and
  non-finite values dropped.
- `instrument_model_serving` for serving call spans, status, duration and
  caller-supplied numeric metrics.
- GPU health collection for NVML-style devices: utilisation, memory,
  temperature, power, ECC errors, throttle reasons and process attribution.
  The NVML provider is optional and loaded only when collection runs.
- `gpu_health` and `model_serving` drills, including provider injection for
  hosts without a GPU.
- Compatibility re-exports for `strelton.gpu_health` and
  `strelton.model_serving`.

## [0.4.1] - 2026-12-13

### Fixed

- Stack frames now keep parent directories outside the application. Every frame
  carries `filename` and `abs_path`; external frames no longer collapse to a
  bare basename.
- In-app frames keep a path relative to the configured root with parent
  directories intact.
- SDK frames stay outside the application after the move into domain packages;
  `core.stack` resolves the whole `strelton` package root.
- The transport `User-Agent` reads the package version instead of a hard-coded
  string.

## [0.4.0] - 2026-12-13

### Added

- Domain package layout: `core`, `observability`, `runtime`, `integrations`,
  `ai` and `ops`, with generated compatibility re-exports for the original
  top-level module paths.
- Deployment detection for AWS Lambda, Azure Functions, Vercel, Netlify, Modal,
  Cloud Run, Fly, Railway, Render, Heroku, Kubernetes, GitHub Actions and
  Docker, including flush policy and frozen-application detection.
- Five-field cron parsing and timer events for uninstrumented jobs reported by
  the host agent.
- Data app decorators for Streamlit, Gradio, Dash, Panel, NiceGUI, Reflex and
  Shiny.

### Changed

- Runtime modules are grouped by domain. New code belongs in the matching
  domain package; compatibility shims contain no logic.

### Fixed

- Compatibility shims preserve lazy loading, including `strelton.transport`
  after `strelton.Transport` is accessed.
- Private-name drills import from domain packages instead of shim internals.

## [0.3.0] - 2026-12-13

### Added

- Tail-based error sampling, GraphQL operation spans and gRPC client and server
  spans.
- AI provider instrumentation, agent, tool, retriever and chain spans, token and
  cost budgets, and model serving prerequisites.
- Airflow, Dagster, Prefect, Luigi, Kedro, Snakemake and dbt adapters.
- MCP client and server instrumentation, Azure Functions wrapper, Scrapy
  callbacks and data app spans.
- Security signals, database advisor, concurrency advisor and the verification
  method with guard metrics, approvals and undo.
- Typed attachments, bounded stdout and stderr capture, streaming and websocket
  spans, service-level objectives, worker health, disk usage and health alarms.
- Feature flag providers and flag-change breadcrumbs.
- OpenTelemetry bridge, remote feature flag provider, signed remote
  configuration and dynamic sampling.
- Unix socket host-agent transport, source bundles, dependency audit,
  cold-start analysis and local inspector tabs.

## [0.1.0] - 2026-12-13

### Added

- Initial workspace, `strelton` distribution, conformance gate and drill kit.
- Public facade with lazy imports, typed configuration, connection strings,
  scopes, process model detection and transport.
- Exception hooks, stack capture, safe value sanitisation, breadcrumbs, release
  and environment detection.
- Redaction and consent policy.
- Tracing, structured logs, metrics, WSGI and ASGI wrappers and framework
  adapters.
- Database, queue, scheduler and Celery integrations.
- Job check-ins, crash files, sessions, runtime health, profiling and the
  performance loop.
- Doctor checks, explain, inventory, wizard and CLI commands.
- Evidence store, scorecard and trusted publishing configuration.

[0.5.6]: https://github.com/strelton/py/releases/tag/v0.5.6
[0.5.5]: https://github.com/strelton/py/releases/tag/v0.5.5
[0.5.4]: https://github.com/strelton/py/releases/tag/v0.5.4
[0.5.3]: https://github.com/strelton/py/releases/tag/v0.5.3
[0.5.2]: https://github.com/strelton/py/releases/tag/v0.5.2
[0.5.1]: https://github.com/strelton/py/releases/tag/v0.5.1
[0.5.0]: https://github.com/strelton/py/releases/tag/v0.5.0
[0.4.9]: https://github.com/strelton/py/releases/tag/v0.4.9
[0.4.8]: https://github.com/strelton/py/releases/tag/v0.4.8
[0.4.7]: https://github.com/strelton/py/releases/tag/v0.4.7
[0.4.6]: https://github.com/strelton/py/releases/tag/v0.4.6
[0.4.5]: https://github.com/strelton/py/releases/tag/v0.4.5
[0.4.4]: https://github.com/strelton/py/releases/tag/v0.4.4
[0.4.3]: https://github.com/strelton/py/releases/tag/v0.4.3
[0.4.2]: https://github.com/strelton/py/releases/tag/v0.4.2
[0.4.1]: https://github.com/strelton/py/releases/tag/v0.4.1
[0.4.0]: https://github.com/strelton/py/releases/tag/v0.4.0
[0.3.0]: https://github.com/strelton/py/releases/tag/v0.3.0
[0.1.0]: https://github.com/strelton/py/releases/tag/v0.1.0

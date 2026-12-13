# Changelog

All notable changes to the Strelton Python SDK are recorded here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
The project uses [Semantic Versioning](https://semver.org/spec/v2.0.0.html).
Until the first stable release, minor versions may include breaking changes
covered by an ADR, a codemod and a migration note.

## [Unreleased]

### Added

- Domain package layout: `core`, `observability`, `runtime`, `integrations`,
  `ai` and `ops`, with compatibility re-exports for the original top-level
  module paths.
- Deployment detection for AWS Lambda, Azure Functions, Vercel, Netlify, Modal,
  Cloud Run, Fly, Railway, Render, Heroku, Kubernetes, GitHub Actions and
  Docker, including flush policy and frozen-application detection.
- Five-field cron schedule parsing and timer events for uninstrumented jobs
  reported by the host agent.
- Data app decorators for Streamlit, Gradio, Dash, Panel, NiceGUI, Reflex and
  Shiny.
- Typed attachments with metadata-only defaults and size, type and count caps.
- Bounded stdout and stderr capture with redaction and stream restoration.
- Streaming spans with chunk counts, first-token timing and abort tracking.
- Service-level objectives: success ratio, latency thresholds and error-budget
  burn.
- Worker health, bounded disk and tmp usage, and health alarms.
- Token and cost budgets with tenant and user attribution.
- Feature flag context, provider adapters and flag-change breadcrumbs.
- Orchestration adapters for Luigi, Kedro, Snakemake and dbt.
- OpenTelemetry bridge and coexistence checks.
- Remote feature flag provider, signed remote configuration and dynamic
  sampling.
- Unix socket transport for the host agent.
- Source bundles, opt-in locals and source context.
- Dependency end-of-life data, configuration audit and cold-start analysis.
- Local inspector tabs for traces, logs, metrics, jobs and performance.

### Changed

- Runtime modules are grouped by domain. New code belongs in the matching
  domain package; top-level compatibility shims contain no logic.
- Internal imports are absolute and name the domain package, except within a
  single domain.
- The vectors and breadcrumbs drills import private implementation names from
  the domain package instead of the compatibility shim.
- `python -m strelton.run` remains available through the compatibility path.

### Fixed

- Compatibility shims preserve lazy loading, including `strelton.transport`
  after `strelton.Transport` is accessed.
- Circular imports between configuration, process identity and tracing are
  removed by the domain layout.
- Private-name drills no longer depend on shim internals.

### Security

- Global rename to Strelton; the conformance gate rejects legacy tokens.
- Redaction covers keys, patterns, entropy and hostile objects.
- Data collection is allowlisted and recorded in the manifest.
- Remote configuration signatures use a pure-Python Ed25519 verifier.
- Runtime code imports no third-party packages and contains no install-time
  code.

## [0.0.1] - unreleased

### Added

- Initial workspace, `strelton` distribution and conformance gate.
- Public facade with lazy imports, event enrichment and a controlled shutdown.
- Typed configuration, connection strings, key safety and dry-run mode.
- Scope handling, process model detection, transport and disk queue.
- Exception hooks for `excepthook`, threads, unraisable exceptions and asyncio.
- Stack capture, in-app detection and bounded `ExceptionGroup` trees.
- Safe value sanitisation and privacy drills.
- Breadcrumbs, logging bridge and release and environment detection.
- Redaction engine and consent policy with request scopes and purge.
- Tracing spans, W3C and B3 propagation and HTTP instrumentation.
- Structured logs, templates, adapters, metrics, counters, histograms,
  cardinality guards and timers.
- WSGI and ASGI wrappers with request isolation and status capture.
- Framework adapters for Django, Flask, FastAPI, Starlette, Litestar, Quart,
  Sanic, Falcon, Bottle, Pyramid, Tornado and aiohttp.
- Database spans and statement sanitisation.
- Queue spans and trace continuation.
- Celery integration, schedulers and catch-up policy.
- AWS Lambda wrapper and cold-start basics.
- Job check-ins, monitors and the run launcher.
- Reloader detection, crash files and exit classification.
- Request and process sessions with crash markers.
- Runtime health facts, cgroup limits, GC and loop lag.
- Profiling, loop watching, memory growth and N+1 detection.
- Performance loop and concurrency advisors.
- Doctor checks, data manifest, explain command and import inventory.
- Wizard with framework detection, preview, apply, verify and undo.
- CLI login, whoami, init, doctor, send-event and config commands.
- Local ingest simulator, adapter and evidence store.
- Drill kit, capability scorecard, trusted publishing configuration and wheel
  audit.

### Security

- No `eval`, `exec`, `pickle.loads`, `subprocess` or third-party imports in the
  runtime package.
- No comments or docstrings in runtime code; documentation lives in the
  workbook and ADRs.

[Unreleased]: https://github.com/strelton/py/compare/main...HEAD

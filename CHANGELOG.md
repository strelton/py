# Changelog

All notable changes to the Strelton Python SDK are recorded here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
The project uses [Semantic Versioning](https://semver.org/spec/v2.0.0.html).
Entries are newest first.

## [0.4.1] - 2026-12-13

### Fixed

- Stack traces now keep parent directories for frames outside the application.
  Frames carry both `filename` and `abs_path`; external frames no longer
  collapse to a bare basename.
- SDK frames stay outside the application after the move into domain packages;
  `core.stack` now resolves the whole `strelton` package root.
- The SDK version in the `User-Agent` header now comes from the package version
  instead of a hard-coded string.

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
- Typed attachments, bounded stdout and stderr capture, streaming spans, SLOs,
  worker health, disk usage, health alarms, token and cost budgets, feature flag
  context, orchestration adapters and the OpenTelemetry bridge.
- Remote configuration, dynamic sampling, Unix socket transport, source
  bundles, dependency audit, cold-start analysis and local inspector tabs.

### Security

- Global rename to Strelton; the conformance gate rejects legacy tokens.
- Redaction covers keys, patterns, entropy and hostile objects.
- Runtime code imports no third-party packages and contains no install-time
  code.

## [0.4.0]

### Changed

- Changed how integrations are initialized. Integrations are now configured
  and enabled per client.

## [0.3.11]

### Fixed

- Fixed an issue with certain deployment tools and the AWS Lambda integration.

## [0.3.10]

### Changed

- Set transactions for Django like in Raven. The transaction behaviour is
  configurable.

### Fixed

- Fixed a bug which omitted frame local variables from stack traces in Celery.

### Added

- New option: `attach_stacktrace`.

## [0.3.9]

### Fixed

- AWS Lambda integration: using Zappa did not catch any exceptions.

## [0.3.8]

### Changed

- Nicer log level for internal errors.

## [0.3.7]

### Changed

- Removed the `repos` configuration option. There was never a way to make use
  of this feature.
- The Django integration no longer sets user attributes when they are already
  set.
- Report the correct SDK version to Sentry.

### Fixed

- Fixed a bug in `last_event_id`.
- Added Django SQL queries to breadcrumbs.

## [0.3.6]

### Added

- Integration for Sanic.

## [0.3.5]

### Added

- Integration for AWS Lambda.

### Fixed

- Fixed mojibake when encoding local variable values.

## [0.3.4]

### Changed

- Performance improvement when storing breadcrumbs.

## [0.3.3]

### Fixed

- Fixed a crash when breadcrumbs had to be truncated.

## [0.3.2]

### Fixed

- Some paths were not sent as absolute paths. Stack frames now carry an
  absolute path and keep their parent directories.

## [0.1.0]

### Added

- Initial workspace, `strelton` distribution and conformance gate.
- Public facade with lazy imports, typed configuration, connection strings,
  scopes, process model detection and transport.
- Exception hooks, stack capture, safe value sanitisation, breadcrumbs and
  release and environment detection.
- Redaction and consent policy.
- Tracing, structured logs, metrics, WSGI and ASGI wrappers and framework
  adapters.
- Database, queue, scheduler and Celery integrations.
- Job check-ins, crash files, sessions, runtime health, profiling and the
  performance loop.
- Doctor checks, explain, inventory, wizard and CLI commands.
- Drill kit, evidence store, scorecard and trusted publishing configuration.

[0.4.1]: https://github.com/strelton/py/releases/tag/v0.4.1
[0.4.0]: https://github.com/strelton/py/releases/tag/v0.4.0
[0.3.11]: https://github.com/strelton/py/releases/tag/v0.3.11
[0.3.10]: https://github.com/strelton/py/releases/tag/v0.3.10
[0.3.9]: https://github.com/strelton/py/releases/tag/v0.3.9
[0.3.8]: https://github.com/strelton/py/releases/tag/v0.3.8
[0.3.7]: https://github.com/strelton/py/releases/tag/v0.3.7
[0.3.6]: https://github.com/strelton/py/releases/tag/v0.3.6
[0.3.5]: https://github.com/strelton/py/releases/tag/v0.3.5
[0.3.4]: https://github.com/strelton/py/releases/tag/v0.3.4
[0.3.3]: https://github.com/strelton/py/releases/tag/v0.3.3
[0.3.2]: https://github.com/strelton/py/releases/tag/v0.3.2
[0.1.0]: https://github.com/strelton/py/releases/tag/v0.1.0

# ADR-0019 — Bounded Breadcrumbs, Logging Bridge and Release Detection

Status: accepted
Date: 2026-12-13

## Context

Workbook P-031 covers PCAP-E30 (breadcrumbs), PCAP-L02 (standard logging integration), PCAP-C05 (release detection) and PCAP-C06 (environment detection). Breadcrumbs must be bounded and redacted, logging integration must not recurse, and detection must work from CI/platform variables and git metadata without running a subprocess.

## Decision

- `strelton.breadcrumbs` owns a process-wide ring buffer with a default of 100 items. `STRELTON_MAX_BREADCRUMBS` and `limits.max_breadcrumbs` are bounded to 0–10000.
- Breadcrumb records carry `timestamp`, `category`, `message`, `level` and optional `data`. Messages are capped at 2048 characters and categories at 64 characters.
- Every breadcrumb is passed through the always-on `Redactor` configured for the client. Data is first normalised by `safe_value.sanitize`. Redaction failures do not escape and never drop the breadcrumb silently into an exception.
- `add_breadcrumb`, `get_breadcrumbs` and `clear_breadcrumbs` are public facade functions. Events delivered by the facade receive a snapshot under `breadcrumbs`.
- `strelton.logging_bridge.StreltonLoggingHandler` attaches to the root logger when `breadcrumbs.logging` is true. It ignores the `strelton` logger namespace, guards re-entry with thread-local state, and never raises from `emit`.
- The handler records a breadcrumb for each accepted log record. It does not send a log event or replace the application's handlers.
- HTTP breadcrumbs are recorded by `tracing._mark_status` when the tracing HTTP instrumentation observes a response. `record_http` is also available for integrations. Database and framework breadcrumbs have the `record_db` and generic `add_breadcrumb` paths; automatic database and framework adapters remain in the integration wave.
- `strelton.environment.detect` resolves release and environment with a deterministic precedence:
  - explicit `STRELTON_RELEASE` or `STRELTON_ENVIRONMENT`;
  - a non-default connection environment or connection release;
  - CI and platform variables (`VERCEL_*`, `NETLIFY_CONTEXT`, `RAILWAY_*`, `RENDER`, `DYNO`, `FLY_APP_NAME`, `K_SERVICE`, `K_REVISION`, `AWS_LAMBDA_FUNCTION_NAME`, `GITHUB_SHA`, `CI_COMMIT_SHA`, `CIRCLE_SHA1`, `TRAVIS_COMMIT`, `BUILD_SOURCEVERSION`, `CODEBUILD_RESOLVED_SOURCE_VERSION`);
  - git metadata files (`.git/HEAD`, loose refs, `packed-refs`, `GIT_COMMIT`) walked up to six parent directories;
  - `production` for environment and empty release as the final default.
- Release detection never invokes `git` or another subprocess. It reads at most 4 KiB per metadata file and accepts only 40- or 64-character hexadecimal commit ids from git metadata.
- `Config` records `release_source` and `environment_source` so the inspector can explain where a value came from. Explicit settings always win.
- `breadcrumbs.logging`, `breadcrumbs.http`, `breadcrumbs.db` and `limits.max_breadcrumbs` are represented by `STRELTON_BREADCRUMBS_*` and `STRELTON_MAX_BREADCRUMBS`.

## Consequences and limits

- The ring buffer is in memory. It is cleared on `strelton.close`; it is not persisted and is not a substitute for the event queue.
- HTTP breadcrumbs depend on the tracing HTTP instrumentation. A future HTTP integration can call `record_http` when tracing is disabled.
- Automatic database and framework breadcrumbs are deferred to the integration wave. The recorder and configuration flags exist so those adapters can share the same bound and redaction path.
- Container labels and the Kubernetes downward API are represented by environment variables (`K_REVISION`, `K_SERVICE`, `KUBERNETES_SERVICE_HOST`). Reading container runtime labels directly would require a runtime API and is not part of the SDK process.
- Detection is heuristic. Explicit release and environment settings always override it, and `release_source`/`environment_source` make the heuristic visible.
- A connection environment of `production` is treated as the connection default, so platform detection can supply `preview` or `staging`. A non-default connection environment still wins.

# 0055 — Applying signed remote configuration

## Context

P-058 already verifies signed configuration documents, disk caching and expiry. The missing piece was applying a verified document to runtime behaviour. The SDK must not let a remote document increase collection beyond local configuration.

## Decision

- `init(remote_config=...)` accepts an already verified `RemoteConfig`.
- Remote error and trace rates are ceilings, not overrides: the effective rate is `min(local, remote)`. A remote document cannot raise the local rate.
- The same ceiling rule applies to `max_breadcrumbs`.
- Error and message events are sampled deterministically from `event_id` when the effective error rate is below 1.0. Dropped events increment the `sample` telemetry counter.
- `apply_remote_config()` updates sampling and breadcrumb limits at runtime. `get_remote_config()` reports the version, expiry, remote sampling and effective rates.
- Fetching remains the caller's job: callers use `SignedConfigClient` with a key bundle and cache, then pass the verified result. There is no background refresh loop in this version.

## Consequences

- Remote configuration can only reduce collection. A bad or hostile document cannot turn on tracing or raise sampling.
- Runtime updates are explicit and observable.
- A periodic refresh loop and revocation feed remain future work (risk R41).

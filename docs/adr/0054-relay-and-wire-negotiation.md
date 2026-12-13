# 0054 — Browser relay and wire version negotiation

## Context

Workbook P-037 requires first-party relay handlers for browser SDKs in every supported Python framework. P-043 also requires drills for wire v2 negotiation, relay forwarding and self-telemetry (D-CTR-014 to D-CTR-016). The JavaScript workbook is not available in this workspace, so the Python implementation records the assumptions it makes and keeps them behind one module and one transport setting.

## Decision

- `strelton.relay` provides `RelayASGI`, `RelayWSGI`, `django_view`, `flask_blueprint`, `fastapi_router` and `starlette_route`.
- A relay requires an explicit origin allowlist. An empty allowlist rejects every request; `"*"` is available only as an explicit operator choice.
- A relay accepts only `POST`, enforces a body limit, rate-limits by client address, forwards only `Content-Type`, `Content-Encoding` and a bounded `User-Agent`, and never forwards cookies or authorization headers. The key is sent as `X-Strelton-Key`; relay evidence redacts it.
- The transport sends `X-Strelton-Wire: <version>` and `X-Strelton-Wire-Supported: 1,2`. The default is `auto`: start at v1 and switch to v2 only when the ingest response returns `X-Strelton-Wire: 2`. A response of `X-Strelton-Wire: 1` falls back to v1. Operators can pin `wire_version="1"` or `"2"`.
- Self-telemetry is local counters plus transport counters. `strelton.get_telemetry()` exposes events enqueued, sent, failed, queued, retries, dropped totals and drops by reason.

## Consequences

- Relay deployments fail closed when an origin allowlist is missing.
- Wire negotiation is observable through `Transport.stats()["wire_version"]` and is exercised against a local ingest simulator.
- The wire header names are a Python-side assumption until the JavaScript workbook confirms them (risk R107). Changing them is a one-module change.

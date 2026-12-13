# ADR-0051 — OpenTelemetry Bridge

Status: accepted
Date: 2026-12-13

## Context

Workbook P-065 and PCAP-T16 require an OpenTelemetry bridge.

## Decision

- `to_otel_span` converts a Strelton span mapping, or any object exposing `to_dict`, into an OpenTelemetry-shaped payload.
- Trace and span identifiers must be 32 and 16 hexadecimal characters. Parent and link identifiers are validated the same way.
- Timestamps become Unix nanoseconds; operation names map to OpenTelemetry span kinds; status names map to status codes.
- `OTelBridge` optionally calls a caller-supplied exporter, records exported and failed counts and never raises from `export`.
- A resource mapping is copied onto each payload.

## Consequences and limits

- The SDK does not depend on the OpenTelemetry packages.
- The bridge emits plain mappings; callers adapt them to their exporter SDK.
- Resource attributes are caller-supplied; there is no automatic service detection.
- Failed exports are counted and dropped, not retried.

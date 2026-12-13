# ADR-0010 — Connection String and Key Safety

Status: accepted
Date: 2026-12-13

## Context

Workbook 4.1 and 4.2 require `STRELTON_DSN` parsing into key, ingest origin, project, environment and region. Unknown hosts are refused unless allowlisted. Keys are never printed or logged; the inspector shows only a prefix and a fingerprint.

## Decision

- `strelton.connection` exposes `Connection`, `KeyKind`, `parse_connection`, `from_environment`, `key_fingerprint` and typed errors.
- DSN schemes are `strelton`, `http` and `https`. The form is `scheme://key@host[:port]/project?environment=&region=&release=`.
- Key kinds are `bra_pub_`, `bra_live_`, `bra_test_`, `bra_pat_` and `bra_sa_`. Runtime accepts public, live and test keys. Public keys produce a development warning. Personal and service-account tokens are rejected as runtime ingest keys.
- The host allowlist defaults to `strelton.io`, `*.strelton.io`, `localhost`, `127.0.0.1` and `::1`. Explicit `allowed_hosts` replaces the default.
- `Connection` uses `__slots__`, a redacted `__repr__` and `redacted()` with the prefix and a SHA-256 fingerprint. There is no `__dict__`.
- `from_environment` applies `STRELTON_KEY`, `STRELTON_PROJECT`, `STRELTON_ENVIRONMENT`, `STRELTON_REGION`, `STRELTON_RELEASE` and `STRELTON_ENDPOINT` overrides.

## Consequences and limits

- The DSN format is the Python contract until the shared JavaScript contract is available. The envelope path is `/api/<project>/envelope` and `STRELTON_ENDPOINT` overrides it.
- The `key` property still returns the raw key for transport. Callers must not log it; `redacted()` is the safe view.
- Wildcard allowlist entries are suffix matches on a label boundary. A bare `*` is not special.

# ADR-0042 — User Impact and Tenant Hashing

Status: accepted
Date: 2026-12-13

## Context

Workbook P-067 and PCAP-E31/C13 require stable impact identifiers without storing raw user, tenant or session identifiers.

## Decision

- `ImpactHasher` uses HMAC-SHA256 with a caller-supplied salt of at least 16 bytes.
- The message is `namespace + NUL + value`, where the namespace is `user`, `tenant` or `session`. This prevents the same raw value producing the same hash in different roles.
- Text is encoded as UTF-8, bytes are hashed as-is and numbers are converted to decimal text.
- Hashes are truncated to 16 through 64 hex characters, defaulting to 32.
- `ImpactContext` stores only the hashes and hides them from `repr`, so accidental logging does not expose identifiers.
- Empty values, booleans, unsupported namespaces and short salts are rejected.

## Consequences and limits

- The salt is the only secret. Rotating it changes every hash, so rotation must be planned with the cloud side.
- The helper does not persist or distribute salts and does not provide key rotation.
- Truncation reduces collision resistance; 32 hex characters is the default.

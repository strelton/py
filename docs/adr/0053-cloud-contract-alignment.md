# 0051 — Cloud contract alignment with the JavaScript SDK

## Context

Workbook P-010 requires the cloud requests to be written down and the key model, connection string and hostnames to align with the JavaScript SDK's ADRs. The JavaScript repository is not available in this workspace, so the Python SDK records the shared contract locally and treats it as the review baseline.

## Decision

- Runtime ingest keys use the shared prefixes `bra_pub_`, `bra_live_` and `bra_test_`. `bra_pat_` and `bra_sa_` are management credentials and are rejected as runtime ingest keys.
- Connection strings use `strelton://<key>@<host>[:port]/<project>?environment=&region=&release=`. `http` and `https` are accepted for local and compatible endpoints.
- The envelope path is `/api/<project>/envelope`.
- The default allowlist is `strelton.io`, `*.strelton.io`, `localhost`, `127.0.0.1` and `::1`. Unknown hosts are refused before any key is sent.
- `docs/workbook/CLOUD-REQUESTS.md` contains the canonical table. Python constants and that table change together.

## Consequences

- The Python SDK invents no wire fields and no hostnames beyond the shared contract.
- The alignment is locally reviewable even when the JavaScript repository is unavailable.
- A JavaScript ADR change requires a matching Python constant and documentation change; the conformance gate does not compare the two repositories automatically.

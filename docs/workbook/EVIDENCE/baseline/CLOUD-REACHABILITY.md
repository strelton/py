# Baseline — Cloud Staging Reachability

Workbook item 1.1-4. Captured 2026-12-13.

## Environment variables

`env | grep -iE 'STRELTON|SENTRY_DSN|OTEL|INGEST'` returned only `OTEL_ATTRIBUTE_COUNT_LIMIT=10000`.

No `STRELTON_DSN`, `STRELTON_KEY`, `STRELTON_ENDPOINT`, `STRELTON_URL` or staging credentials are set.

## Endpoint

No staging ingest origin or contract artifact location is known to the sandbox.

## Network

General egress works: `https://api.github.com/` returned HTTP 200.

## Verdict

Cloud conformance is **UNVERIFIABLE** until the owner provides a staging endpoint and a server key. The fault ingest simulator is also absent (no JavaScript repository in the sandbox), so no local substitute exists yet. See `CLOUD-REQUESTS.md` CR-PY-12 and CR-PY-15.

Action: request the staging endpoint, server key and contract artifacts; build or obtain the fault ingest simulator (P-007) in parallel.

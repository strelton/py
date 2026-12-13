# Baseline — Fault Ingest Simulator

Built 2026-12-13 (P-007). The shared JavaScript fault ingest simulator is absent from the sandbox, so this is a local, contract-agnostic stand-in.

## Components

- `tools/ingest/simulator.py` — `ThreadingHTTPServer` bound to `127.0.0.1` on a random port.
- `tools/drillkit/ingest.py` — adapter (`send_event`).
- Drills: `ingest-roundtrip`, `ingest-fault-500`.

## Behaviour

- `POST` any path (drills use `/ingest`); body must be JSON; every request is recorded to a JSONL file with a monotonic sequence number and timestamp.
- `GET /__health` returns 200.
- `GET /__requests` returns the recorded count; requires header `X-Strelton-Token` with the server's random token.
- Fault modes: `ok` (202), `status500`, `status429` (with `Retry-After`), `slow`, `close`.

## Evidence

- Drill output: `docs/workbook/EVIDENCE/drills/ingest-*/`
- Recorded requests: `docs/workbook/EVIDENCE/ingest/*.jsonl`

## Limits

- Does NOT validate the cloud wire contract or envelope schema: the contract artifacts are unavailable (CR-PY-15, R-6). Contract conformance stays UNVERIFIABLE.
- Not the shared JavaScript simulator; cross-SDK sequence and contract parity is unproven.

## Drill results (2026-12-13, CPython 3.13.15)

| Drill | Result |
|---|---|
| `hello` | PASS (22.1 ms) |
| `ingest-roundtrip` | PASS (10.1 ms) |
| `ingest-fault-500` | PASS (1.4 ms) |

# ADR-0041 — Signed Remote Configuration and Dynamic Sampling

Status: accepted
Date: 2026-12-13

## Context

Workbook P-058, section 4.5 and PCAP-T04 require a signed remote configuration client with dynamic sampling, safe caching and rejection of forged, replayed or expired documents.

## Decision

- A remote document is an envelope with `payload`, `kid` and `signature`. The signature covers canonical JSON of the payload: sorted keys, compact separators, UTF-8.
- Verification uses the in-package `KeyBundle`. The key id must resolve to a usable key at the current time.
- Payload fields are limited to version, issue time, expiry, allowlisted settings and sampling. Unknown settings are rejected.
- Settings allow sample rates, environment, release, debug, maximum breadcrumbs and a sampling map for errors, traces and sessions. Rates are bounded to zero through one.
- The client rejects future issue times beyond 300 seconds, expired documents and a version lower than the last accepted version.
- Verified envelopes are cached in memory and optionally on disk. The cache file is written atomically and re-verified on load, so a tampered cache is ignored.
- `RemoteConfig.should_sample` uses the same 10,000-bucket decision as tracing: the first 16 hex characters of the identifier modulo 10,000, falling back to a SHA-256 bucket for non-hex identifiers.

## Consequences and limits

- The client is not yet wired into `strelton.init`, tracing configuration or the queue. Callers use it explicitly.
- There is no ETag or conditional request, background refresh or jitter.
- The disk cache is not encrypted. It contains signed configuration, not secrets.
- Clock skew tolerance is fixed at 300 seconds.

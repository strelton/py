# ADR-0017 — Consent Categories, Request Scopes and Withdrawal Purge

Status: accepted
Date: 2026-12-13

## Context

Workbook P-025 requires consent basics and a purge API for PCAP-Q03 and Q07. Consent is a privacy gate, not a transport option: an event in a category the caller has not consented to must not reach a handler or the network. Server applications also need request-scoped consent, while jobs and batch processes need a process-scoped policy. Withdrawal must purge queues and identifiers.

## Decision

- `strelton/consent.py` owns the category set, the process-wide `ConsentState`, the request-scoped context variable and the public consent operations.
- Categories are `ai`, `errors`, `jobs`, `logs`, `metrics`, `performance`, `profiling`, `replay`, `sessions` and `tracing`. `all` is an input alias for every category. Unknown categories raise `ValueError`.
- The default is all categories outside strict regions. Regions `ch`, `eea`, `eu`, `gb` and `uk` default to `errors` only. `STRELTON_CONSENT_DEFAULT` overrides the regional default. `init()` applies the configured default; an application can then call `set_consent()`.
- `set_consent(categories)` replaces the process policy. `get_consent()` returns a sorted tuple. `withdraw_consent(categories=None)` removes the named categories, or all categories when called with no argument.
- `consent_scope(categories)` installs a request-scoped overlay. The overlay wins over the process policy and is restored on exit. `strelton.consent_scope` is a lazy public attribute.
- Delivery maps `exception`, `message` and `asyncio` events to `errors`; `request` events to `sessions`; `span` to `tracing`; `log`, `metric`, `job`, `profile`, `performance` and `ai` to their own categories. Unknown event types map to `errors`.
- `_facade._deliver` enriches the event first, then checks consent, then redacts and delivers. A denied event keeps its generated event id but never reaches the handler or transport.
- `withdraw_consent` also purges the in-memory transport queue and at-exit buffer and clears known identifier keys from the global, isolation and current scopes. Identifier matching is case- and punctuation-insensitive for `user`, `user_id`, `distinct_id`, `session_id`, `request_id`, `email`, `ip`, `ip_address`, `device_id` and `anonymous_id`.
- `Transport.purge()` drains queued events and the at-exit buffer, records the purged count and marks the queue idle.
- `Config.consent_default` parses `STRELTON_CONSENT_DEFAULT` and appears in the redacted inspector.

## Consequences and limits

- Consent is in-memory and process-local. There is no remote consent policy, persisted consent record or signed configuration yet.
- Withdrawal cannot recall an HTTP request already in flight. It purges what is still queued in this process and clears known identifiers.
- A persistent or disk-backed queue needs its own purge path when P-060 lands. Crash files and source bundles are outside this purge.
- The identifier list is finite. Custom identity keys need explicit cleanup by the host until the manifest and inspector can describe them.
- The WSGI and ASGI wrappers do not automatically create a consent scope from request headers or cookies. A host can use `consent_scope` around a request; automatic request wiring belongs to the framework adapters.
- `init()` reapplies the configured default. Applications that set consent before `init()` must set it again after initialization.
- The regional mapping is a conservative engineering default, not legal advice. Owners can override it and should record their policy.

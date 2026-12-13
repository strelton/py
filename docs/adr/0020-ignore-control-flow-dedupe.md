# ADR-0020 — Ignore Lists, Control-Flow Policy and Deduplication

Status: accepted
Date: 2026-12-13

## Context

Workbook P-038 covers PCAP-E15 (deduplication and storm collapse with counted suppression), PCAP-E16 (ignore lists with a safe pattern engine), PCAP-E22 (control-flow exceptions) and PCAP-E23 (framework control-flow exceptions).

The SDK must drop noise before consent, redaction and transport. It must not evaluate arbitrary regular expressions supplied by configuration, and it must remain bounded under a storm.

## Decision

### Ignore entries

`STRELTON_IGNORE_ERRORS` accepts a comma-separated list. Each entry is one of:

- `type:ValueError` or a bare `ValueError` for an exception class;
- `module:app.db` or a bare dotted module path for a frame module;
- `message:*timeout*` for a message pattern.

Bare entries containing `*` or `?` are message patterns. Bare entries containing a dot are module paths. All other bare entries are exception types. A prefix with an empty value is rejected.

Exception types match either the qualified event type (for example `__main__.IgnoredError`) or its simple name. Module entries match exactly or as a parent package. A module entry may contain `*` or `?` and is matched with `fnmatch`.

Message patterns are case-insensitive shell-style globs evaluated with `fnmatch.fnmatchcase`. They are not regular expressions. This removes the risk of catastrophic backtracking from configuration-controlled patterns. Entries are capped at 128 and each entry at 256 characters.

### Control flow

The default `STRELTON_CONTROL_FLOW=drop` suppresses:

- `KeyboardInterrupt`, `SystemExit`, `GeneratorExit`, `CancelledError` and `Cancelled`;
- framework control flow: `HTTPException`, `Http404`, `NotFound`, `PermissionDenied`, `BadRequest`, `SuspiciousOperation`, `DisallowedHost`, `Redirect`, `RedirectException`, `ClientDisconnect` and `WebSocketDisconnect`.

`STRELTON_CONTROL_FLOW=capture` sends these events. Explicit ignore entries still apply. The policy is a single process-wide setting represented in `Config`.

### Deduplication

`strelton.dedupe.Deduplicator` is an in-memory, thread-safe, bounded map keyed by a fingerprint:

- the window is anchored at the first observation;
- duplicates inside the window are suppressed and counted;
- the next accepted event after the window carries a `dedupe` block with the fingerprint and the number of suppressed events;
- `STRELTON_DEDUPE_WINDOW` defaults to 60 seconds and is bounded to 0–3600; 0 disables suppression;
- `STRELTON_DEDUPE_MAX_ENTRIES` defaults to 1000 and is bounded to 1–100000; least-recently-used entries are evicted.

`event_fingerprint` uses an explicit `fingerprint` field when present. Otherwise it hashes the event type, normalised message and up to three in-app frames (module and function, no line numbers). This is a local fingerprint until the shared grouping vectors from P-011 arrive.

`get_dedupe_stats` returns per-fingerprint suppressed counts and ages. `clear_dedupe` resets the map. These are public facade functions.

### Ordering

`_deliver` applies, in order: enrichment, ignore/control-flow classification, recursive group-child pruning, exception deduplication, consent, redaction, handler, transport. Ignored and suppressed events are returned to the caller with an event id but are never handed to the handler or transport.

## Consequences and limits

- The `dedupe` block is a provisional local field. The cloud wire contract must confirm its name and shape; it is emitted only when a count is available.
- Deduplication is per process. Forked children start with an empty map and can each emit the same first event.
- The fingerprint is not the shared grouping vector. P-016 and P-011 must replace it with the contract fingerprint when the vector pack lands.
- Message globs are intentionally simple. Users needing complex matching should use an explicit `message:` glob or a `before_send` hook.
- Ignoring an event prevents collection entirely; it does not redact and then discard. No ignored event is handed to a hook.
- Control-flow capture is opt-in. Capturing `KeyboardInterrupt` or `SystemExit` can create noisy events if the application uses them for ordinary control flow.

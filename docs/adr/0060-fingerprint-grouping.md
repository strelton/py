# ADR 0060 — Fingerprint and grouping inputs

Status: accepted (2026-12-13)

## Context

PCAP-E13 requires grouping on exception type, normalised message template, top
in-app frames and mechanism, stable across versions and matching shared
vectors. The original fingerprint used only event type, raw message and frames.

## Decision

`strelton.dedupe.grouping_inputs` returns the grouping inputs explicitly:
event type, exception type, normalised message, mechanism and up to three
in-app frames. `event_fingerprint` hashes event type, normalised message,
mechanism and frame `module.function` entries. A caller-supplied `fingerprint`
still wins.

Messages pass through `strelton.stack.normalize_message`, which replaces UUIDs,
addresses and long hex strings and collapses whitespace. The existing shared
vector hash is preserved for an empty mechanism.

## Consequences

- Mechanism changes now split groups.
- Message normalisation changes no longer create separate groups.
- The vector pack covers normalised messages, mechanisms, in-app frames and
  sampling boundaries.

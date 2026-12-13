# ADR-0007 — Scope Stack

Status: accepted
Date: 2026-12-13

## Context

PCAP-C01 and C02 require a contextvars-based scope stack with global, isolation and current scopes, defined merge rules and propagation helpers.

## Decision

- `strelton.scopes` exposes `configure_global`, `clear_global`, `global_values`, `scope`, `isolation`, `merged`, `snapshot` and `run_in_context`.
- Global values live in a lock-protected dictionary rather than a `ContextVar`.
- Isolation and current frames are `ContextVar`s holding tuples of dictionaries. Nested frames stack.
- Merge order is global, then isolation frames in order, then current frames in order. Later frames override earlier ones.
- Setting a global key to `None` removes it.
- `snapshot` returns `contextvars.copy_context`; `run_in_context` executes a callable inside it.
- Asyncio tasks inherit the current context automatically. New threads start empty and need `run_in_context`.

## Consequences and limits

- Global is process-wide. Isolation and current are per-context.
- Frames hold shallow copies of the supplied dictionaries; values are not deep-copied.
- Scope values are not sanitised here. Capture paths pass through `safe_value`.

# ADR-0013 — Public Facade and Lazy Import Gate

Status: accepted
Date: 2026-12-13

## Context

Workbook 4.3 requires a stable public API facade, lazy loading and an import-time gate. Importing the SDK must stay cheap and must not install hooks or open sockets.

## Decision

- `strelton/__init__.py` exposes `init`, `capture_exception`, `capture_message`, `configure_scope`, `flush`, `close` and `is_initialized` as thin wrappers that import `strelton._facade` on first call.
- Classes and scope helpers (`Config`, `Connection`, `Transport`, `TransportConfig`, `scope`, `isolation`, `merged`) load through PEP 562 `__getattr__` on first access and are cached.
- `_facade` owns process-wide state: `Config`, `Transport` and installed `Hooks`. `init` builds `Config` from the environment plus overrides, creates the transport, installs hooks and swaps state under a lock.
- Every event is enriched with `event_id`, `timestamp`, SDK name and version, sanitised scope, environment, release and process identity.
- `capture_exception` and `capture_message` deliver through the same handler plus transport path as hook events.
- `close` uninstalls hooks and closes the transport. `flush` delegates to the transport.
- The drill asserts `strelton.transport`, `strelton.hooks`, `strelton.config` and `urllib.request` are absent after `import strelton`.

## Consequences and limits

- State is process-wide. Nested `init` replaces the previous state. Per-request isolation uses scopes, not separate facade state.
- Lazy attributes are cached in module globals after first access.
- `init` without a DSN, or with `STRELTON_ENABLED=false`, returns `False` and leaves state untouched.
- Sampling and before-send policies are not applied yet (P-016).

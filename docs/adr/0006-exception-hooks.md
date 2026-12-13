# ADR-0006 — Exception Hook Chaining

Status: accepted
Date: 2026-12-13

## Context

PCAP-E01 to E05 require unhandled exceptions, thread exceptions, unraisable exceptions, asyncio loop exceptions and manual messages to be captured. The SDK must preserve the host's original behaviour and must never raise from its own hooks.

## Decision

- The implementation lives in `strelton.hooks` and exposes `Hooks`, `install_hooks` and `capture_message`.
- `install_hooks` captures and replaces `sys.excepthook`, `threading.excepthook`, `sys.unraisablehook` and the exception handler of a supplied or currently running asyncio loop.
- Each wrapper emits a `capture_exception` snapshot tagged with `mechanism`, then calls the original hook. When no asyncio handler existed, `loop.default_exception_handler` is called.
- Handler failures are swallowed. Original hooks always run.
- `uninstall` restores a hook only if the current value is still this instance's wrapper.
- `capture_message` returns a manual message snapshot with normalised text and a severity.

## Consequences and limits

- These hooks are process-wide. Other SDKs and host frameworks may also chain; idempotent install and guarded uninstall reduce the risk but cannot remove it.
- The asyncio handler is per-loop. Loops created after installation are not covered until `install` is called with them.
- Snapshots are delivered to a sink only. Transport and queueing arrive in P-018.

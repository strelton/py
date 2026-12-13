# 0081 — Constrained runtimes and fetch delivery

## Context

PW9 covers Pyodide and Cloudflare Python Workers. These runtimes have no
threads, sockets, subprocesses or normal filesystem access. The standard
transport imports `threading`, `queue` and `urllib`, so it cannot be used there.
Delivery must go through the host runtime's `fetch`.

## Decision

`strelton.runtime.constrained` adds `ConstrainedRuntime`,
`detect_constrained_runtime`, `FetchTransport` and `runtime_event`.

Detection checks Cloudflare worker markers, then loaded `workers` modules, then
`sys.platform == "emscripten"` or a loaded `pyodide` module. The capability
record states that threads, sockets, subprocesses and filesystem access are
unavailable and that delivery is `fetch`.

`FetchTransport` accepts an injected `fetch` callable, serialises one event,
enforces a body cap and posts JSON with method, headers and body. It supports
optional immediate retries and records sent, failed and dropped counts. It does
not import `threading`, `socket`, `subprocess`, `urllib` or `queue`.

## Consequences

- Constrained runtimes have a transport with no thread or socket use.
- The fetch callable is injected, so the SDK does not depend on a specific
  Pyodide or Workers API version.
- Bodies are bounded before delivery.
- The `constrained-runtime` drill checks detection, request shape, failures,
  body caps and capability reporting.

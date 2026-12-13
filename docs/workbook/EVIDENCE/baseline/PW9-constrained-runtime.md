# PW9 constrained runtime evidence

Date: 2026-12-13

`runtime/constrained.py` adds `ConstrainedRuntime`,
`detect_constrained_runtime`, `FetchTransport` and `runtime_event`.

Detection checks Cloudflare worker markers, then loaded `workers` modules, then
`sys.platform == "emscripten"` or a loaded `pyodide` module. The capability
record states that threads, sockets, subprocesses and filesystem access are
unavailable and that delivery is `fetch`.

`FetchTransport` accepts an injected `fetch` callable, serialises one event,
enforces a body cap and posts JSON with method, headers and body. It supports
optional immediate retries and records sent, failed and dropped counts. It does
not import `threading`, `socket`, `subprocess`, `urllib` or `queue`.

The `constrained-runtime` drill checks Pyodide and Cloudflare detection, module
fallback, fetch request shape, successful and failed delivery, retries, body
caps and capability reporting.

Version: `strelton.__version__`, `packages/strelton/pyproject.toml`, `uv.lock`
and the hello drill report `0.5.4`.

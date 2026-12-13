# ADR 0064 — Profiler breadth and platform integrations

Status: accepted (2026-12-13)

## Context

PW5 and PW6 add async stack capture, allocation profiling, lock analysis,
continuous monitoring, profile links, MCP, Azure Functions, Scrapy, data apps
and event replay. These must remain optional and safe when their platforms are
absent.

## Decision

`strelton.profiling` exposes sampling, async-aware and allocation profilers, a
lock analyzer and a bounded monitoring profiler. All use bounded buffers and
explicit start/stop calls. Profile links attach trace and span ids without
changing sampling decisions.

`strelton.mcp` wraps client sessions and server tools/resources/prompts, records
method, target, direction, duration and status, and never records arguments.
`strelton.serverless` adds an Azure Functions wrapper with the same cold-start
and flush contract as Lambda. `strelton.scrapy_integration`,
`strelton.data_apps` and `strelton.replay` add callbacks, app spans and
deterministic replay without importing Scrapy, Streamlit or Gradio.

## Consequences

- Every integration is importable without its target framework.
- Buffers and argument capture are bounded or disabled by default.
- Azure cold-start events reuse the existing job envelope with a runtime field.
- Replay is read-only and cannot re-send to the transport.

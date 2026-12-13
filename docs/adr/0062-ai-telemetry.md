# ADR 0062 — AI telemetry, agent steps and content policy

Status: accepted (2026-12-13)

## Context

PCAP-A01 to PCAP-A05 require provider calls, token usage, cost, streaming and
agent/tool/retriever spans. Prompt and completion content is sensitive and must
not be collected by default.

## Decision

`strelton.ai` instruments callables and client methods without importing vendor
SDKs. It records provider, model, operation, token counts, finish reason,
latency, time to first token, retry count and a signed-table cost estimate using
OpenTelemetry GenAI-style keys. Streaming responses are wrapped lazily so the
first-token time and final usage are recorded. Content capture is opt-in per
call, redacted, size-capped and field-allowlisted.

`strelton.ai_agents` adds run, tool, retriever and chain spans. Agent steps
inherit the active run through a context variable. Tool arguments and results
are never collected.

## Consequences

- No vendor SDK is required; wrappers are applied explicitly.
- Content is absent unless the caller opts in, which keeps the default privacy
  posture aligned with PCAP-A04.
- Provider naming is generic, so OpenAI-compatible clients share the same path.
- Price tables are local and provisional until the signed price-table contract
  is agreed.

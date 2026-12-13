# PW5–PW6 evidence — observability breadth and safe optimisation

Date: 2026-12-13

## Gate

`bash tools/verify.sh`

```
conformance: 168 files, 0 problems
All checks passed!
Success: no issues found in 78 source files
```

## Drills

Run with:

```
PYTHONPATH=packages/strelton/src:tools python3 -m drillkit \
  tail-sampling graphql grpc ai ai-agents security-signals orchestration \
  db-advisor concurrency-advisor verification profiling mcp azure-functions \
  data-apps replay
```

All drills passed. Each drill prints a JSON object of named checks and exits
zero only when every check is true.

| Drill | Scope | Result |
|---|---|---|
| `tail-sampling` | Bounded error-priority buffer, deterministic release, eviction | pass |
| `graphql` | Operation type/name, resolver field tracking, variable exclusion | pass |
| `grpc` | Client/server interceptors, trace propagation, error status | pass |
| `ai` | Provider/model, tokens, latency, TTFT, streaming, cost, opt-in content | pass |
| `ai-agents` | Run, tool, retriever and chain spans; no tool arguments | pass |
| `security-signals` | Audit-hook counts, secret env names, `.env` modes, outbound counts, unsafe imports | pass |
| `orchestration` | Airflow, Dagster and Prefect task spans, failure and freshness | pass |
| `db-advisor` | N+1 proposal, read-only EXPLAIN guard, sanitised fingerprint | pass |
| `concurrency-advisor` | Pool, worker and queue proposals with evidence | pass |
| `verification` | Guard metrics, refusal, approval and undo | pass |
| `profiling` | Sampling, async stacks, allocations, locks, monitoring and links | pass |
| `mcp` | Client methods, server tools, direction, no arguments, errors | pass |
| `azure-functions` | Detection, sync/async wrapper, errors and flush | pass |
| `data-apps` | Scrapy callbacks/middleware, Streamlit and Gradio spans | pass |
| `replay` | Stable ordering, bounded input, isolation and timing | pass |

## Coverage notes

- PCAP-T05, T10, T11, A01–A05, A12, X05–X07 and X29 are exercised.
- PCAP-A01 covers generic provider and OpenAI-compatible wrappers; vendor SDK
  packages are not installed in this sandbox, so the drill uses local fakes.
- PCAP-A12 covers the official SDK session shape through duck typing. FastMCP
  and the official SDK are not installed, so their concrete classes are not
  exercised here.
- PCAP-X06 reads `.env` metadata from explicit paths. Automatic discovery
  through the host agent is not enabled by default.
- PCAP-A05 and PCAP-A12 never record arguments or results.

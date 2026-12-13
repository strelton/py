# 0067 — Domain packages with compatibility re-exports

## Context

The runtime package grew to eighty flat modules. Every new integration,
capture helper and operational signal landed beside core types, transport and
CLI code. The layout made ownership unclear and made import cycles easier to
create.

## Decision

Runtime code lives in six domain packages:

- `strelton.core`: configuration, connection, consent, redaction, safe values,
  scopes, stack capture, hooks, filters, breadcrumbs, environment, manifest and
  process-wide telemetry counters.
- `strelton.observability`: tracing, logs, metrics, transport, disk queue, relay,
  sessions, replay, tail sampling, streaming, attachments, print capture,
  accounting, health, alarms, SLO, worker health, disk usage, memory, profiling,
  loop watch, performance loop and N+1 detection.
- `strelton.runtime`: process identity, reloader, crash files, concurrency,
  pools, launchers, local agent and jobs.
- `strelton.integrations`: web, frameworks, databases, queues, schedulers,
  orchestration, GraphQL, gRPC, MCP, serverless, Scrapy, data apps, feature
  flags and the OpenTelemetry bridge.
- `strelton.ai`: provider instrumentation, agent frameworks and budgets.
- `strelton.ops`: doctor, inventory, explain, cold start, dependency audit,
  source context, remote configuration, impact hashing, advisors, verification
  and the wizard.

Internal imports are absolute and name the domain package, for example
`from strelton.observability.tracing import start_span`. Imports within one
domain stay relative.

The original top-level module names remain as compatibility shims in
`strelton._compat`. The package `__path__` includes that directory, so
`import strelton.tracing` resolves to `_compat/tracing.py` without a flat file
at the package root. Each shim contains only an explicit absolute import list
and `__all__`. It has no logic, no state and no docstring, so the conformance
gate stays green. New code belongs in a domain package; a shim is added only
when a public import path must not break.

## Consequences

- The package tree shows where a change belongs.
- The public `strelton.*` module paths keep working, including `strelton.tracing`,
  `strelton.metrics` and `strelton.ai`.
- Shims add files to the wheel. They are small and import only names that the
  implementation already exports.
- Removing a shim is a breaking change and needs the normal deprecation path.
- `mypy` checks both implementations and shims; a missing name fails the gate.

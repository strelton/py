# 0071 — Tuning playbooks with approvals and receipts

## Context

PW7 applies tuning proposals through host-agent playbooks. R3 requires
advise-only behavior to end only through a named approval, a bounded canary,
guard metrics and a rollback path. The SDK must never accept commands from the
host-agent link. It only sends proposal and receipt events.

## Decision

`strelton.ops.playbooks` adds a typed `TuningAction` allowlist: worker count,
pool size, max requests, batch size, cache TTL and timeout. Every action carries
minimum and maximum bounds. `CanaryPlan` limits the canary to fifty percent and
one hour and requires at least one guard metric.

`TuningPlaybook` creates proposals with before and after mappings. A proposal
is refused when the change exceeds measured headroom or the canary exceeds the
playbook ceiling. `apply` requires a named reviewer. Verification reuses the
existing guard-metric method; improved proposals become verified, regressed or
refused proposals are undone automatically, and inconclusive proposals remain
applied until an explicit undo.

Every step appends a `Receipt` with a stable id, kind, status, detail and time.
The receipt sequence is proposal, approval, apply, verification and undo.
Optional host-agent notifications carry only proposal names, action kinds,
phases, canary percent and receipt counts. Notification failures are ignored so
telemetry cannot break a tuning change.

## Consequences

- No tuning change applies without a named reviewer.
- Headroom and canary ceilings are enforced before apply.
- Receipts give an auditable chain without source or payload data.
- Regressed and refused changes restore the recorded baseline.
- The host-agent link remains send-only for playbook events.

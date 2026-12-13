# PW7 tuning playbook evidence

Date: 2026-12-13

`ops/playbooks.py` adds `TuningAction`, `CanaryPlan`, `Proposal`, `Receipt` and
`TuningPlaybook`. Actions are limited to worker count, pool size, max requests,
batch size, cache TTL and timeout, each with minimum and maximum bounds.
Canary plans are limited to fifty percent and one hour.

A proposal is refused when it exceeds measured headroom or the playbook canary
ceiling. `apply` requires a named reviewer. Verification reuses the existing
guard-metric method. Improved proposals become verified. Regressed and refused
proposals are undone automatically. Inconclusive proposals remain applied until
an explicit undo.

Receipts record proposal, approval, apply, verification and undo. Host-agent
notifications carry only proposal names, action kinds, phases, canary percent
and receipt counts. Notification failures do not fail the playbook.

The `playbooks` drill checks approval enforcement, headroom refusal, canary
ceilings, improved, regressed and inconclusive verdicts, receipt order, undo,
invalid actions and host-agent event counts. It passes.

Version: `strelton.__version__`, `packages/strelton/pyproject.toml`, `uv.lock`
and the hello drill report `0.4.5`.

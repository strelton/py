# ADR 0063 — Advisors, verification and approval boundaries

Status: accepted (2026-12-13)

## Context

D-LOOP-013 and D-LOOP-014 require proposals to be checked against guard
metrics, refused when beyond measured headroom, and reversible. Proposals must
never mutate production configuration without an explicit approval path.

## Decision

`strelton.db_advisor` and `strelton.concurrency_advisor` produce advisory
findings from observed evidence. They do not change statements or pool sizes.
`strelton.verification.Verification` compares baseline and canary metrics,
separates latency improvements from error-rate regressions and returns
`improved`, `regressed`, `refused` or `insufficient_data`.

Application is a separate step: a result can only be applied when approval is
present, and `undo` restores the captured previous configuration. Refusals cite
the guard that failed and the measured headroom.

## Consequences

- An improvement that raises the error rate is never reported as improved.
- Unsafe or unmeasured proposals are refused rather than guessed.
- Undo is available for every applied change.
- Advisors remain pure and testable with synthetic observations.

# 0091 — Owner-run release activities

Status: accepted
Date: 2026-12-14

## Context

Three release activities need a human owner or hardware this host does not
have: a seven-day soak, an independent review and a trusted signing identity.
The repository can still make each activity reproducible and auditable.

## Decision

- `tools/soak_week.py` runs the existing soak in resumable hourly chunks and
  checkpoints every chunk. A two-minute smoke run is committed as evidence;
  the seven-day run is an owner command in `docs/workbook/SOAK-RUNBOOK.md`.
- `docs/workbook/EXTERNAL-REVIEW.md` is the review packet. It names the scope,
  evidence, questions, commands and sign-off fields. An unsigned table is not
  a review.
- `tools/sign_release.py` builds a canonical artifact attestation and signs it with
  GPG. The development key signs the local release; `docs/workbook/SIGNING.md`
  records the fingerprint and the owner replacement step.

## Consequences

- The soak, review and signature can be reproduced from repository files.
- The release does not claim that the owner activities already happened.
- The development signing key is explicitly not an organisation identity.

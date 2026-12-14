# External review packet

Status: packet ready; independent sign-off is an owner-run release activity.

## Scope

Review the `v1.0.0` release of the Strelton Python SDK on branch
`pw7-endpoint-cost`:

- public API and facade behavior in `packages/strelton`;
- capture, transport, redaction and consent boundaries;
- release bundles and reproducible build inputs;
- conformance, ruff, mypy and the registered drill suite;
- the two remaining environment-limited edge cases.

## Evidence to inspect

| Area | Path |
|---|---|
| Plan and status | `docs/workbook/PROGRESS.md`, `docs/workbook/FINAL-REPORT.md` |
| Scorecard | `docs/workbook/SCORECARD.md` |
| Edge cases | `docs/workbook/EDGE-CASES.md` |
| Decisions | `docs/workbook/DECISIONS.md`, `docs/adr/` |
| Release provenance | `docs/release/provenance.json`, `docs/release/SBOM.json` |
| Drill evidence | `docs/workbook/EVIDENCE/drills/` |
| Soak smoke | `docs/workbook/EVIDENCE/soak/weekly-smoke.json` |
| Signed attestation | release asset `attestation.json`, `attestation.json.asc`, `strelton-release.asc` |

## Review questions

1. Does any path let an event, breadcrumb or log bypass redaction, consent or
   the queue bound?
2. Does `init` remain safe when called twice, after fork, or from a thread?
3. Are capture paths allocation-bounded on the error path?
4. Do the release bundles contain only the intended files and no secrets?
5. Are the two remaining partial edge cases correctly labelled rather than
   claimed as covered?
6. Is the release gate sufficient to block a broken tag?

## Verification commands

```
bash tools/verify.sh
PYTHONPATH=packages:tools python3 -m drillkit
python3 tools/edge_catalog.py --json
python3 tools/release_gate.py --version 1.0.0 --artifacts-dir dist
python3 tools/sign_release.py --verify
```

## Sign-off

| Field | Value |
|---|---|
| Reviewer | pending |
| Affiliation | pending |
| Date | pending |
| Commit reviewed | pending |
| Findings | pending |
| Recommendation | pending |

The owner records the completed table in the release ticket. A review without
a named reviewer and a reviewed commit is not an external review.

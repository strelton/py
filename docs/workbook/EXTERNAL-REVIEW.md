# External review packet

Status: packet ready; independent sign-off is an owner-run release activity.
The packet covers 53 covered edge cases and 1 simulated GPU case, with zero
partial cases.

## Scope

Review the `v1.0.0` release of the Strelton Python SDK on branch
`pw7-endpoint-cost`:

- public API and facade behavior in `packages/strelton`;
- capture, transport, redaction and consent boundaries;
- release bundles and reproducible build inputs;
- conformance, ruff, mypy and the registered drill suite;
- the simulated GPU case and the cross-OS spawn evidence.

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
| Cross-OS spawn | `docs/workbook/EVIDENCE/os-spawn/` |
| Signed attestation | release asset `attestation.json`, `attestation.json.asc`, `strelton-release.asc` |
| Keyless signature | release asset `SHA256SUMS.sigstore.json` |

## Review questions

1. Does any path let an event, breadcrumb or log bypass redaction, consent or
   the queue bound?
2. Does `init` remain safe when called twice, after fork, or from a thread?
3. Are capture paths allocation-bounded on the error path?
4. Do the release bundles contain only the intended files and no secrets?
5. Is the simulated GPU case labelled honestly rather than claimed as hardware
   coverage?
6. Is the release gate sufficient to block a broken tag?

## Verification commands

```
bash tools/verify.sh
PYTHONPATH=packages:tools python3 -m drillkit
python3 tools/edge_catalog.py --json
python3 tools/release_gate.py --version 1.0.0 --artifacts-dir dist
python3 tools/sign_release.py --verify
cosign verify-blob --bundle SHA256SUMS.sigstore.json \
  --certificate-identity "https://github.com/strelton/py/.github/workflows/sign-release.yml@refs/heads/pw7-endpoint-cost" \
  --certificate-oidc-issuer "https://token.actions.githubusercontent.com" \
  SHA256SUMS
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

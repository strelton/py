# Owner decisions

Status: answers recorded. `Q-P1` and `Q-P10` need an owner account or a cloud
launch decision; every other answer is implemented in this release.

| Question | Decision | Status | Evidence |
|---|---|---|---|
| Q-P1 Reserve PyPI names | Reserve `strelton`, companions and typo variants with 2FA and trusted publishing | owner action | `docs/release/TRUSTED-PUBLISHING.md` |
| Q-P2 Python floor | 3.9 for the first stable line, reviewed every six months | adopted | `docs/workbook/COMPAT.md`, ADR 0003 |
| Q-P3 SDK timing | Start in parallel; public release after the JavaScript stable candidate | adopted | release plan |
| Q-P4 Tuning scope | Detection, explanation and verification now; automatic proposals later | adopted | `docs/workbook/SCORECARD.md` |
| Q-P5 Windows and macOS | Linux first-class; macOS and Windows supported with nightly drills | adopted | `EVIDENCE/os-spawn/`, `.github/workflows/edge-os.yml` |
| Q-P6 Compiled accelerators | No native extension until measurements justify it | adopted | pure wheel, ADR 0002 |
| Q-P7 Docstring injection | Generate help text from the docs source only | adopted | ADR 0005 |
| Q-P8 Python 3.9 tooling | Tooling may require newer Python; runtime keeps 3.9 | adopted | ADR 0003 |
| Q-P9 Comparison publication | Internal only until legal and fairness review | adopted | `EVIDENCE/comparison/` |
| Q-P10 Cloud regions | Follow the cloud launch regions | owner action | release ticket |
| Q-P11 Hosted relay | Defer until after the first framework relays | adopted | relay ADRs |

## Owner actions

1. Reserve the PyPI names and enable trusted publishing.
2. Record the cloud launch regions used by the first Python customers.
3. Replace the development GPG key with the organisation release key and
   publish its fingerprint.

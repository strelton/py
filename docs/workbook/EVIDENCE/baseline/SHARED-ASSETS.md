# Baseline — Shared Assets from Sibling Agents

Workbook item 1.1-5: the JavaScript SDK's shared assets that Python must match.

## Result: NONE PRESENT

Searched `/workspace`, `/opt`, `$HOME` for `*STRELTON_JS*` and `*CLOUD_BACKEND*`. No matches.

Missing shared assets:

| Asset | Source | Impact |
|---|---|---|
| `STRELTON_JS_ULTIMATE_SDK_WORKBOOK.txt` | JS agent | Cannot read JS sections 4, 8, 11-13 for exact contract |
| `CLOUD_BACKEND_ULTIMATE_WORKBOOK.txt` / `..._COMPLETE_STATE.txt` | Cloud agent | Cannot bind to the published contract |
| Wire v1 artifacts + pinned hashes | Cloud (item N-30) | SDK cannot vendor/verify the schema |
| Conformance vector pack (redaction, sampling, fingerprint, grouping) | Cloud/JS | Cannot prove cross-SDK parity |
| Fault ingest simulator | JS repo | No local ingest for drills |
| Error taxonomy, key model, connection string, remote config format | Cloud/JS | Must not invent (R-6) |

## Verdict

Python-side work that does not depend on the wire contract can proceed (safe values, redaction design, process-model detection, transport skeleton). Anything that emits or verifies wire data is BLOCKED on these assets. Requests filed as CR-PY-12 and CR-PY-15.

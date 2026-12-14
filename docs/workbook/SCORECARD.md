# SCORECARD

Generated: 2026-12-14T04:43:30Z

## Catalog (from the workbook)

| Metric | Count |
|---|---|
| Capabilities (PCAP ids) | 204 |
| Drills (D-* ids) | 108 |
| Plan items (P-* ids) | 70 |

### Capabilities by category

| Category | Count |
|---|---|
| ai_ml_gpu | 17 |
| context | 14 |
| data_stores | 15 |
| errors | 34 |
| feature_flags | 4 |
| runtime_health | 15 |
| jobs | 12 |
| logs | 8 |
| metrics | 7 |
| transport_persistence | 10 |
| profiling | 10 |
| privacy | 8 |
| sessions | 5 |
| tracing | 24 |
| security_posture | 21 |

## Implemented

| Metric | Value |
|---|---|
| Public symbols in runtime package | 606 |
| Registered drills | 117 |
| Done plan items | 137 |

## Sentry baseline

Source: `docs/workbook/EVIDENCE/comparison/baseline/SENTRY.md`. Run 2026-12-13 on CPython 3.13.15. Commit `5f9ef55`. Wheel `sentry_sdk-3.1.0-py3-none-any.whl` (475 KiB).

| Metric | Sentry 3.1.0 | Strelton 0.0.1 | Strelton / Sentry | Better |
|---|---|---|---|---|
| Import | 165.0 ms | 3.0 ms | 0.018x | Strelton |
| RSS delta | 23,064.0 KiB | 768.0 KiB | 0.033x | Strelton |
| Init | 3.6 ms | 131.2 ms | 36.866x | Sentry |
| Capture 1000 | 283.1 ms | 0.8 ms | 0.003x | Strelton |

Single-run harness. Init and capture configurations differ; read those rows as directional only.

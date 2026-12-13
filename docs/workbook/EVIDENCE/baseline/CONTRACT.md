# Contract drill matrix baseline

Date: 2026-12-13T16:39:07Z
Item: P-043
Drill: `PYTHONPATH=packages/strelton/src:tools python3 -m drillkit contract`

## Result

```text
PASS contract
{"D-CTR-011": true, "D-CTR-012": true, "D-CTR-013": true, "D-CTR-014": true,
 "D-CTR-015": true, "D-CTR-016": true, "D-PRM-014": true, "D-PRM-015": true,
 "D-PRM-016": true, "D-PRM-017": true, "D-PRM-018": true, "D-PRM-019": true}
```

## Coverage

| Drill | Evidence |
|---|---|
| D-CTR-011 | First message reaches the local ingest plane in under 90 seconds with `event_type`, `event_id`, `timestamp`, SDK name and process pid. |
| D-CTR-012 | Active, retired and revoked key records behave correctly; overlapping validity windows select the expected keys. |
| D-CTR-013 | Signed remote configuration drill passes (fetch, cache, expiry, forged and replayed rejection). |
| D-CTR-014 | Transport starts at wire v1, upgrades to v2 when the server returns `X-Strelton-Wire: 2`, falls back to v1, and honors a pinned v1 configuration. |
| D-CTR-015 | Relay drill forwards from all six adapters and refuses bad origin, method, empty body, oversized body and rate-limit abuse. |
| D-CTR-016 | `get_telemetry()` matches the local ingest count, transport sent count and consent-drop counter. |
| D-PRM-014 | cgroup facts contain version, memory, CPU quota and period; exit 137 with OOM suspicion classifies as `oom_suspected`. |
| D-PRM-015 | AWS Lambda wrapper, cold-start fields, exception capture and flush drill passes. |
| D-PRM-016 | Unreachable ingest fails within 2 seconds and increments the failed counter. |
| D-PRM-017 | Hanging ingest with a 0.1 second timeout fails within 2 seconds and increments the failed counter. |
| D-PRM-018 | Disk queue ordering, acknowledgement, full queue, recovery, size limit and encryption drill passes. |
| D-PRM-019 | Exception hooks, original hook preservation, handler isolation and message normalisation drill passes. |

## Scope note

D-CTR-016 compares SDK counters with the local ingest simulator, not the cloud dashboard API, which is not present in this repository. The cloud-side comparison remains a deployment check.

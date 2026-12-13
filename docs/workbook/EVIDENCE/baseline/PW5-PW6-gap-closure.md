# PW5–PW6 gap closure evidence

Date: 2026-12-13

## Gate

`bash tools/verify.sh`

```
conformance: 184 files, 0 problems
All checks passed!
Success: no issues found in 86 source files
```

## Drills

Full suite:

```
PYTHONPATH=packages/strelton/src:tools python3 -m drillkit all
```

Result: `88 passed, 0 failed`, exit `0`.

New and extended drills:

| Drill | Scope | Result |
|---|---|---|
| `attachments` | Metadata-only default, opt-in content, type and size rejection, event cap | pass |
| `streaming` | Sync and async streams, first-chunk timing, errors, websocket counts | pass |
| `print-capture` | Opt-in tee, stdout/stderr lines, redaction, line cap, disabled path | pass |
| `slo` | Success ratio, latency threshold, error-budget burn, invalid definitions | pass |
| `worker-health` | Restart, timeout, kill and recycle counts plus status | pass |
| `disk-usage` | File/directory/byte counts, symlink handling, entry cap, missing path | pass |
| `health-alarms` | Above/below rules, cooldown, re-arm, missing metrics | pass |
| `ai-budgets` | Per-user and tenant budgets, alert once, exceed, stream abort, async | pass |
| `feature-flags` | Provider adapter, hashed context, flag change breadcrumb | pass |
| `orchestration` | Luigi, Kedro, Snakemake, dbt and dataset counts | pass |

## Coverage notes

- Attachments default to metadata. Content is included only with
  `include_content=True`, and only for allowlisted types under the size cap.
- Print capture is never installed by init. It is an explicit context manager,
  redacts by default, restores both streams and bounds lines and bytes.
- SLO and alarm results are local window estimates. The cloud remains the source
  of truth for release health.
- Worker health is caller-fed. Launcher-specific hooks are not installed here.
- Disk usage reads metadata only and does not follow symlinks by default.
- AI budget attribution uses caller-supplied hashes only; raw identifiers are
  never stored.

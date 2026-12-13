# Baseline — Pool Saturation (P-068)

Run 2026-12-13 on CPython 3.13.15.

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit pools
PASS pools (47.0 ms)
```

```
{"clear": true, "clear_all": true, "findings": true,
 "findings_filter": true, "invalid": true, "limit": true,
 "observe": true, "snapshot_from": true, "sqlalchemy": true,
 "summary": true}
```

Covers utilization and saturation, bounded samples, summaries, threshold findings, clearing, generic pool snapshots, SQLAlchemy checkout/checkin events and input validation. SQLAlchemy is optional; the drill skips the live engine check when it is absent.

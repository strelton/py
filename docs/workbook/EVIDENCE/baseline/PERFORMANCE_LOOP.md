# Baseline — Performance loop detection (P-070, D-LOOP-001..008)

Run 2026-12-13 on CPython 3.13.15.

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit performance-loop
PASS performance-loop (161.7 ms)
```

```
{"D-LOOP-001": true, "D-LOOP-002": true, "D-LOOP-003": true,
 "D-LOOP-004": true, "D-LOOP-005": true, "D-LOOP-006": true,
 "D-LOOP-007": true, "D-LOOP-008": true, "explain": true,
 "invalid": true, "none": true, "ranking": true, "shape": true}
```

## Covered

- Worker starvation, memory pressure, pool saturation, N+1, blocking async,
  missing cache, leaky worker and cold-start findings.
- No-finding thresholds and input validation.
- Ranking by impact times confidence.
- Explanation includes evidence and the proposal risk class.
- Finding payload shape for later delivery.

## Limits

- Proposals are advisory only. Verification, guard metrics, approval and undo
  are later D-LOOP items.

# Baseline — N+1 Detection (P-056)

Run 2026-12-13 on CPython 3.13.15.

## Drill

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit n-plus-one
PASS n-plus-one (708.8 ms)
```

Probe output:

```
{"detected": true, "detector": true, "detector_reset": true,
 "detector_snapshot": true, "init": true, "sanitised": true,
 "slow": true, "threshold": true}
```

Gate:

```
$ bash tools/verify.sh
conformance: 86 files, 0 problems
All checks passed!
Success: no issues found in 40 source files
```

## Covered

- Four repeated statements with different literals produce one finding with count four.
- The delivered span statements are sanitised; the literal does not appear.
- A higher threshold suppresses the finding.
- The detector returns a finding at the threshold, counts later observations, exposes a Django or SQLAlchemy suggestion, and resets.
- Slow span enrichment marks a 1.2 s span slow and a 0.1 s span not slow.

## Limits

- Detection is count-based and does not measure a fix.
- Automatic observation from every database client is not wired; callers or adapters feed the detector.

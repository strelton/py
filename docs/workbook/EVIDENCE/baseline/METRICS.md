# Baseline — Metrics and Histograms (P-045)

Run 2026-12-13 on CPython 3.13.15.

## Drill

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit metrics
PASS metrics (715.0 ms)
```

Probe output:

```
{"async_value": true, "cardinality": true, "counter": true,
 "decorated_value": true, "distribution": true, "gauge": true,
 "histogram": true, "histogram_event": true, "init": true,
 "set": true, "timer_async": true, "timer_block": true,
 "timer_decorator": true}
```

Gate:

```
$ bash tools/verify.sh
conformance: 69 files, 0 problems
All checks passed!
Success: no issues found in 31 source files
```

## Covered

- Counter, gauge and set events with units and tags.
- Distribution event with count, sum and trace-linked exemplars.
- Two exponential histograms merge without losing count, sum, min or max.
- A merged histogram emits a distribution event.
- The cardinality guard caps values and counts overflow occurrences.
- Timer context manager, sync decorator and async decorator record distributions.

## Limits

- Quantiles are bucket estimates.
- Cardinality state is local to the process.
- Metric event shape is provisional.

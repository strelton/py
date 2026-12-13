# Baseline — Request Accounting (P-061)

Run 2026-12-13 on CPython 3.13.15.

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit accounting
PASS accounting (52.3 ms)
```

```
{"allocation": true, "basic": true, "dict": true, "direct": true,
 "errors": true}
```

Covers CPU and wall accounting, opt-in allocation tracking, direct start and stop, result shape and invalid state transitions.

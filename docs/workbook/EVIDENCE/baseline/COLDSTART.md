# Baseline — Cold Start and Import Time (P-069, PARTIAL)

Run 2026-12-13 on CPython 3.13.15.

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit coldstart
PASS coldstart (62.3 ms)
```

```
{"bad_input": true, "budget": true, "cli": true, "errors": true,
 "import_report": true, "imports": true, "no_records": true,
 "phases": true}
```

Covers phase ordering and durations, invalid marks, summary bounds, importtime parsing, slowest self and cumulative entries, budget decisions and the CLI. The SDK does not launch `python -X importtime` itself.

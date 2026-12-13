# Baseline — Cold Start and Import Time (P-069)

Run 2026-12-13 on CPython 3.13.15.

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit coldstart
PASS coldstart (96.4 ms)
```

```
{"bad_input": true, "bad_module": true, "budget": true,
 "capture": true, "cli": true, "cli_capture": true, "errors": true,
 "import_report": true, "imports": true, "no_records": true,
 "phases": true}
```

Covers phase ordering and durations, invalid marks, summary bounds, importtime parsing, slowest self and cumulative entries, budget decisions, automatic capture with `python -X importtime`, module-name validation and the CLI.

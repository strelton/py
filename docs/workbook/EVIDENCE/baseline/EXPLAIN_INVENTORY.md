# Baseline — Explain and Import Inventory (P-057, PARTIAL)

Run 2026-12-13 on CPython 3.13.15.

## Drill

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit explain-inventory
PASS explain-inventory (79.8 ms)
```

Probe output:

```
{"cli_explain": true, "cli_inventory": true, "explain": true,
 "inventory": true, "snapshot": true, "text": true}
```

Gate:

```
$ bash tools/verify.sh
conformance: 124 files, 0 problems
All checks passed!
Success: no issues found in 58 source files
```

## Covered

- Explain reports event identity, scope keys, redaction field names and counts, sampling state and dedupe grouping.
- Redacted values are not printed.
- Human-readable text includes the event, redaction and fingerprint.
- The import timer records a real import and reports its duration.
- Dependency inventory reports loaded distributions, metadata availability and module count.
- Import snapshots report modules loaded after a baseline.
- `install_exit_hook` writes an import report at interpreter exit.
- The CLI explain and deps inventory commands return JSON.

## Not proven

- Explain does not fetch an event by identifier from the cloud; it explains a supplied payload.
- Import timing still requires an explicit `ImportTimer`; the exit hook snapshots modules rather than timing every import.
- Distribution inventory was not exercised in a frozen application without metadata.

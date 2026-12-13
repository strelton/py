# Baseline — Doctor and Data Manifest (P-054, PARTIAL)

Run 2026-12-13 on CPython 3.13.15.

## Drill

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit doctor-manifest
PASS doctor-manifest (88.7 ms)
```

Probe output:

```
{"cli_doctor": true, "cli_manifest": true, "config_manifest": true,
 "doctor": true, "doctor_facts": true, "duplicate": true,
 "fingerprint": true, "manifest": true, "outdated": true}
```

Gate:

```
$ bash tools/verify.sh
conformance: 84 files, 0 problems
All checks passed!
Success: no issues found in 39 source files
```

## Covered

- Doctor reports interpreter, free-threaded state, process model, frameworks, conflicts, duplicate copies and key fingerprint.
- Doctor keeps `import_gate`, `dsn_present` and `config` fields.
- The key never appears in doctor output.
- Outdated detection with a supplied latest version.
- Duplicate package detection through a synthetic `sys.path` entry.
- Manifest lists capabilities, enabled state, collection and non-collection statements, and privacy defaults.
- Tracing, profiling and performance enablement follows configuration.
- The CLI `manifest` and `doctor` commands return JSON without the key.
- Network reachability is measured against an unreachable port and a live local ingest server.
- Clock skew is measured from the ingest `Date` header and stays within 30 seconds.
- TLS inspection reports `not_applicable` for HTTP and `invalid` for a self-signed certificate.

## Not proven

- Real framework detection was only exercised with the modules loaded in the drill process.
- Outdated detection depends on an externally supplied latest version.
- Production TLS chain and expiry were not contacted; the invalid path is covered locally.

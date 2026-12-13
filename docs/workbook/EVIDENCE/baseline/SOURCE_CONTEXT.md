# Baseline — Locals and Source Context (P-053, PARTIAL)

Run 2026-12-13 on CPython 3.13.15.

## Drill

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit source-context
PASS source-context (81.8 ms)
```

Probe output:

```
{"bundle": true, "bundle_content": true, "cli": true, "combined": true,
 "locals": true, "off_by_default": true, "source": true,
 "upload_guard": true}
```

Gate:

```
$ bash tools/verify.sh
conformance: 81 files, 0 problems
All checks passed!
Success: no issues found in 37 source files
```

## Covered

- Locals and source context are empty by default.
- An allowlist captures only named variables; a missing name is absent.
- An unknown object is described without `repr` or an address.
- A non-allowlisted password variable is not captured.
- Source context is bounded and redacted; the password literal does not appear in the result.
- A combined policy returns both sections.
- Source bundles include only Python files, skip caches and virtual environments, and are mode `0600`.
- The CLI creates a bundle and reports the file count.
- Upload without a token fails with a CLI error.
- Upload against a local HTTP endpoint posts to `/source-bundles`, sends `Authorization: Bearer test-token`, uploads a valid ZIP and reports status 202.
- Runtime source context is exercised on a real frame from the drill module.

## Not proven

- Upload against the production tenant endpoint was not run. The local drill verifies authentication, path, body and response handling; tenant-secret storage remains a deployment check.

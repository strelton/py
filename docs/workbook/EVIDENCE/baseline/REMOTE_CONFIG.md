# Baseline — Signed Remote Configuration (P-058, PARTIAL)

Run 2026-12-13 on CPython 3.13.15.

## Drill

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit remote-config
PASS remote-config (149.1 ms)
```

Probe output:

```
{"bad_signature": true, "cache_file": true, "disk_cache": true,
 "downgrade": true, "expired": true, "fetch": true, "future": true,
 "memory_cache": true, "sample": true, "unknown_setting": true}
```

Gate:

```
$ bash tools/verify.sh
conformance: 99 files, 0 problems
All checks passed!
Success: no issues found in 47 source files
```

## Covered

- A real Ed25519 signature over canonical payload JSON verifies.
- Allowlisted settings and sampling are parsed.
- Dynamic sampling returns true and false at the expected buckets.
- Memory cache avoids a second fetch.
- Disk cache loads when the fetcher is offline.
- Expired, future-dated, bad-signature, unknown-setting and version-downgrade documents are rejected.
- The cache file is written.

## Not proven

- The client is not connected to `strelton.init` or tracing.
- No ETag, background refresh, jitter or encrypted cache.
- Real cloud endpoint behavior was not exercised.

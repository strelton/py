# Baseline — Connection and Key Safety (P-022)

Run 2026-12-13 on CPython 3.13.15.

## Drill

```
$ PYTHONPATH=tools python3 -m drillkit connection
PASS connection (42.6 ms)
```

Direct probe output:

```
{"env_allowlist": true, "env_dsn": true, "env_missing": true, "env_parts": true,
 "envelope": true, "environment": true, "fingerprint": true,
 "invalid_scheme": true, "kind": true, "missing_key": true,
 "missing_project": true, "no_dict": true, "no_key_in_repr": true,
 "origin": true, "pat": true, "project": true, "public_warning": true,
 "redacted": true, "region": true, "unknown_host": true}
```

## Covered

- `strelton://` and `https://` DSNs parse into origin, project, environment and region.
- Live keys are accepted; public keys warn; personal tokens are rejected.
- Unknown hosts are refused; an explicit allowlist admits a custom host.
- Missing key, missing project, invalid scheme and invalid port fail with typed errors.
- `repr` and `redacted()` expose the prefix and fingerprint, never the key.
- `Connection` has no `__dict__`.
- `STRELTON_DSN`, `STRELTON_KEY`/`STRELTON_ENDPOINT`/`STRELTON_PROJECT` and environment overrides work.

## Limits

- The DSN shape is our contract until the shared JavaScript contract arrives (ADR-0010).

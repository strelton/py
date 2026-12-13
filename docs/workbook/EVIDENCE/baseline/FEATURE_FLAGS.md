# Baseline — Feature Flags (P-066, DONE)

Run 2026-12-13 on CPython 3.13.15.

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit feature-flags
PASS feature-flags (51.0 ms)
```

```
{"context_dict": true, "deterministic": true, "disabled": true,
 "helpers": true, "invalid": true, "missing": true, "no_context": true,
 "openfeature": true, "remote": true, "remote_cache": true,
 "remote_invalid": true, "rollout_split": true, "rollout_zero": true,
 "targeted": true, "targeting_key": true}
```

Covers deterministic evaluation, rollout bucketing, disabled and missing flags, context requirements, helper methods and OpenFeature-style resolution. A remote provider fetches flag JSON with bearer auth, honours ETag and caches mode `0600`; malformed payloads are rejected.

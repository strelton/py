# Baseline — Impact Hashing (P-067)

Run 2026-12-13 on CPython 3.13.15.

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit impact
PASS impact (49.0 ms)
```

```
{"bytes": true, "context": true, "deterministic": true,
 "empty_context": true, "invalid": true, "length": true,
 "namespace": true, "number": true, "repr": true, "salt": true,
 "unicode": true}
```

Covers deterministic hashes, salt and namespace separation, UTF-8, bytes, numbers, context assembly, repr hiding and input rejection.

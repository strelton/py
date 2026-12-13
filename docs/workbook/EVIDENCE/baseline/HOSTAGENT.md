# Baseline — Host Agent Link (P-059, DONE)

Run 2026-12-13 on CPython 3.13.15.

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit hostagent
PASS hostagent (71.2 ms)
```

```
{"close": true, "correlation": true, "envelope": true, "failure": true,
 "flush": true, "full": true, "generated": true, "invalid": true,
 "no_sender": true, "retry": true, "socket_flush": true,
 "socket_payload": true, "socket_permissions": true, "socket_type": true}
```

Covers identity and deploy ids, correlation normalisation, envelopes, queue limits, flush, failure and retry, close, generated identity and input validation. The Unix socket sender writes newline-delimited JSON, refuses group or world access, rejects non-socket paths and enforces a 1 MiB envelope limit.

# Baseline — Host Agent Link (P-059, PARTIAL)

Run 2026-12-13 on CPython 3.13.15.

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit hostagent
PASS hostagent (71.2 ms)
```

```
{"close": true, "correlation": true, "envelope": true, "failure": true,
 "flush": true, "full": true, "generated": true, "invalid": true,
 "no_sender": true, "retry": true}
```

Covers identity and deploy ids, correlation normalisation, envelopes, queue limits, flush, failure and retry, close, generated identity and input validation. Transport is a sender callback, not a socket.

# Baseline — Local Server v0 (P-040)

Run 2026-12-13 on CPython 3.13.15.

## Drill

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit local-server
PASS local-server (618.5 ms)
```

Probe output:

```
{"clear": true, "detail": true, "explain": true, "fault": true,
 "fault_set": true, "finding_ingest": true, "findings": true,
 "forbidden": true, "health": true, "html": true,
 "html_forbidden": true, "ingest": true, "jobs": true, "list": true,
 "logs": true, "loopback": true, "metrics": true,
 "performance": true, "replay": true, "strict": true, "token": true,
 "traces": true, "validate": true}
```

Gate:

```
$ bash tools/verify.sh
conformance: 124 files, 0 problems
All checks passed!
Success: no issues found in 58 source files
```

## Covered

- Loopback-only binding is enforced.
- Random token and inspector URL with token.
- Health, authentication, event list, detail and explain endpoints.
- Strict payload validation and rejection of an unknown type.
- Fault injection returns 500 and can be reset.
- Replay accepts two captured events.
- Finding ingestion and the findings endpoint.
- Trace, log, metric, job and performance endpoints filter raw events by type.
- Inspector buttons switch between all events, traces, logs, metrics, jobs and performance.
- Clear and direct validation rules.
- Inspector HTML is served only with a token.

## Not proven

- No redaction diff or host-agent link.
- No redaction diff or host-agent link.
- No persistence across restarts.

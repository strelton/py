# Remote configuration wiring baseline

Date: 2026-12-13T17:05:00Z
Item: P-058
Drill: `PYTHONPATH=packages/strelton/src:tools python3 -m drillkit remote-config-wiring`

## Result

```text
PASS remote-config-wiring
{"ceiling": true, "drop": true, "init": true, "reinit": true, "resume": true}
```

## Coverage

- Local `sample_rate=0.25`, `traces_sample_rate=0.1` and `max_breadcrumbs=100` win over a remote document that asks for `1.0`, `1.0` and `1000`.
- Remote error rate `0.0` drops a message, increments `drops["sample"]`, and sends nothing to ingest.
- `apply_remote_config` raises the remote rate to `1.0`; the next message is delivered and the version becomes `5`.
- `get_remote_config()` reports `enabled`, `version`, `expires_at`, remote `sampling` and `effective` errors, traces and breadcrumbs.

## Scope note

The signed fetch, cache, expiry and forged-signature paths are covered by the existing `remote-config` drill. This drill starts from an already verified `RemoteConfig`.

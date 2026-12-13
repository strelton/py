# Baseline — Consent Categories and Withdrawal Purge (P-025)

Run 2026-12-13 on CPython 3.13.15.

## Drill

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit consent
PASS consent (712.3 ms)
```

Direct probe output:

```
{"allowed": true, "config": true, "facade_purge": true, "init": true,
 "invalid": true, "purge_event": true, "purge_identifiers": true,
 "region_default": true, "region_strict": true, "scope_denied": true,
 "scope_inside": true, "scope_outside": true, "span_denied": true,
 "transport_purge": true, "withdraw": true, "withdraw_all": true}
```

Gate:

```
$ bash tools/verify.sh
conformance: 44 files, 0 problems
All checks passed!
Success: no issues found in 16 source files
```

## Covered

- A strict region (`eu`) defaults to `errors`; a non-strict region defaults to every category.
- `STRELTON_CONSENT_DEFAULT` reaches typed config and its redacted inspector.
- An unknown category raises `ValueError`.
- `init()` installs the full default set and `get_consent()` reports it.
- A message under `errors` consent reaches the local ingest server exactly once.
- A span under `errors`-only consent is denied before the handler and the server.
- Withdrawing `errors` drops the next message before the handler and the server.
- `consent_scope({"logs"})` overrides the process policy inside the context and restores it outside.
- A denied request-scoped message never reaches the server.
- `withdraw_consent({"logs"})` purges identifiers while leaving `errors` consent. The next delivered event keeps `service` but has no `user` or `session_id`.
- `withdraw_consent()` clears all categories and drops the next message.
- `Transport.purge()` drains an at-exit buffer, reports a positive purged count and sends nothing.
- `withdraw_consent()` purges a queued facade event before `flush()` can deliver it.

## Limits

- Consent state is process-local and in memory; there is no remote policy or persisted consent record yet.
- An HTTP request already in flight cannot be recalled.
- Persistent queue segments, crash files and source bundles need separate purge paths in later waves.
- WSGI and ASGI wrappers do not yet create consent scopes automatically.
- The regional default is an engineering default, not a legal determination.

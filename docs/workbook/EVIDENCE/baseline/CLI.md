# Baseline — CLI Skeleton (P-028)

Run 2026-12-13 on CPython 3.13.15.

## Drill

```
$ PYTHONPATH=tools python3 -m drillkit cli
PASS cli (1073.9 ms)
```

Direct probe output:

```
{"bad_login": true, "config": true, "doctor": true, "init": true,
 "json": true, "login": true, "missing": true, "send": true,
 "whoami": true}
```

## Covered

- `login --token` stores a valid key in a 0600 credentials file and prints only kind, project and fingerprint.
- `whoami` reads the stored credential and prints no token.
- `init --dsn` validates the DSN, stores a 0600 config file and prints the redacted connection.
- `config show` prints the redacted config, including project, with no key.
- `doctor` reports the import gate, DSN presence and key kind and exits 0.
- `send-event` delivers one message to a local ingest server and reports `sent`.
- Invalid tokens exit 2 with `invalid token` and create no credentials.
- `whoami` without credentials exits 2 with `not logged in`.
- CLI stdout and stderr never contain the key.

## Limits

- Credentials and DSNs are 0600 files, not the OS keyring yet (ADR-0014).
- Device-code login and the full doctor arrive later.

# ADR-0014 — CLI Skeleton

Status: accepted
Date: 2026-12-13

## Context

Workbook 8.2 and P-028 require a CLI skeleton with login, whoami, init, doctor (basic), send-event and config show. Rules: `--json` everywhere, no prompts in CI, no secrets after creation, precise errors with a next step.

## Decision

- `strelton.cli` implements the six commands with `argparse`, plus `python -m strelton` and a `strelton` console script.
- `login` accepts `--token` or `STRELTON_API_TOKEN`, validates `bra_` key prefixes, and stores the token in a 0600 credentials file under `STRELTON_CONFIG_DIR`, `XDG_CONFIG_HOME` or `~/.config/strelton`. It prints only kind, project and fingerprint.
- `whoami` prints kind, project and fingerprint, never the token.
- `init` validates the DSN, stores it in a 0600 config file and prints the redacted connection.
- `config show` prints the redacted `Config`.
- `doctor` checks Python and SDK versions, the import gate, DSN presence, key kind and queue directory writability.
- `send-event` initialises the facade, captures one message, flushes and closes.
- Every command supports `--json`. Errors go to stderr with a next step and exit code 2.
- The CLI imports the core lazily. Importing `strelton.cli` does not import transport, hooks or config.

## Consequences and limits

- The CLI currently lives in the core wheel for the skeleton. It will move to `strelton-cli` in a later wave; the core runtime does not import it.
- Credentials and DSNs are stored in 0600 files, not the OS keyring yet. Keyring support arrives with the full CLI.
- `login` does not perform the device-code flow yet; it accepts a token directly.
- `doctor` is basic. Network, clock skew, TLS, proxy and duplicate-SDK checks arrive in P-053 and PW3.

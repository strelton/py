# ADR-0029 — faulthandler Crash Files

Status: accepted
Date: 2026-12-13

## Context

Workbook P-052 and PCAP-E18/E19 require faulthandler integration for fatal signal dumps written to crash files and delivered at next start; a watchdog dump for hung processes; and process exit classification.

## Decision

- `strelton.crashfiles.install_faulthandler` opens a dedicated crash file and enables `faulthandler` for all threads. The file stays open for the process lifetime. The file is mode 0600 and its directory is mode 0700.
- Crash directories default to `STRELTON_CRASH_DIR`, then `STRELTON_QUEUE_DIR/strelton-crashes`, then the system temporary directory. The SDK refuses a world-writable directory and a directory owned by another user.
- `read_crash_files` reads bounded text files. `parse_faulthandler` extracts the fatal reason, thread headers and frame file, line and function fields.
- `deliver_crash_files` emits one `crash` event per non-empty file, with severity `fatal`, source `faulthandler`, parsed threads and bounded raw text. A delivered file is removed; a file is kept when the SDK is not initialised.
- `init` attempts to deliver pending crash files after the event state is installed. Delivery failures never fail initialisation.
- `dump_watchdog` asks `faulthandler` to write a dump after a timeout, for hung-process diagnostics. `cancel_watchdog` cancels and closes the dump file.
- `classify_exit` reports normal, `sys_exit`, uncaught exception, signal and suspected OOM outcomes. The caller supplies the exit code, signal number, exception and OOM suspicion.
- `signal_name` maps a signal number to its name when available.

## Consequences and limits

- The crash file contains frames and paths, not local variables. Redaction still applies to the delivered event.
- Crash delivery is best-effort and runs during initialisation. A file that cannot be delivered remains for a later start.
- The SDK does not confirm OOM kills itself; `oom_suspected` is an input for the host agent or caller to confirm.
- Watchdog dumps are explicit calls. The SDK does not start a watchdog thread automatically.
- A crash directory that fails the ownership or permission check is not used. Initialisation suppresses the delivery error.

# ADR-0036 — Interactive Explain and Import-Time Inventory

Status: accepted
Date: 2026-12-13

## Context

Workbook P-057, PCAP-X30 and PCAP-H13 require an explain command that shows how an event was built, redacted, sampled and grouped, and an import-time inventory of the slowest startup imports with module names and durations.

## Decision

- `strelton.explain.explain_event` accepts an event mapping and returns the build facts, redaction summary, sampling state and grouping summary.
- Build facts contain the event identifier, type, SDK, environment, release, process, scope keys and breadcrumb count. Scope values are not printed.
- The redaction summary walks the event to a bounded depth and reports field names containing filter or truncation markers, plus counts. It never prints the redacted values.
- Sampling reports the configured sample rate when supplied and the recorded sampled state, or `not_recorded`.
- Grouping uses the event's dedupe fingerprint when present, otherwise computes the exception fingerprint. It reports suppression count.
- `explain_text` renders a human-readable version.
- `strelton explain --file path` or piped JSON prints the explanation. An event identifier argument only labels the explanation; no remote event store is queried.
- `ImportTimer` patches `builtins.__import__` for the duration of an explicit context, records module names and durations, and restores the original on exit. It records no paths or code.
- `import_inventory` returns the slowest recorded imports, loaded distributions with versions and top-level modules, metadata availability and the module count. Distribution lookup uses `importlib.metadata.packages_distributions` and degrades to an empty list if metadata is unavailable.
- `strelton deps inventory` prints the loaded dependency inventory.

## Consequences and limits

- Explain works on a supplied event payload. Retrieving an event by identifier from the cloud is not implemented in this local CLI.
- Import timing is opt-in and must wrap startup. There is no always-on import hook.
- Distribution inventory reports metadata names and versions only; it does not inspect code or file paths.
- Metadata can be absent in frozen applications; the inventory degrades gracefully.

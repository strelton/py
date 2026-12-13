# ADR-0034 — Full Doctor and Data Manifest

Status: accepted
Date: 2026-12-13

## Context

Workbook P-054, PCAP-X22/X23 require a full `strelton doctor` and a data manifest generated from the configured capabilities. The doctor must cover keys, network context, proxy, TLS inspection, clock skew, process model, threads, fork, frameworks, duplicate copies, outdated versions, conflicting libraries, locals/source settings and queue permissions.

## Decision

- `strelton.doctor.run_doctor` builds a report without initialising the transport. The report keeps the `import_gate`, `dsn_present` and `config` fields used by earlier drills.
- Checks include interpreter and SDK version, free-threaded state, active threads, fork support, loaded framework modules, conflicting observability libraries, duplicate `strelton` package copies on `sys.path`, outdated version when `STRELTON_LATEST_VERSION` is supplied, process model, proxy environment, queue directory mode and writability, key fingerprint, and locals/source opt-in state.
- Network reachability, TLS inspection and clock skew are reported as `not_measured`. The doctor does not make network requests by default.
- `issues` lists actionable failures and `ok` is true only when the list is empty.
- `strelton.manifest.data_manifest` returns the SDK name and version, generation time, environment, release, every capability with default/enabled state, what it collects and what it never collects, and a privacy summary.
- `tracing`, `profiling` and `performance` enabled state comes from `Config`. Other capabilities use their declared default.
- `strelton.manifest()` exposes the manifest and `strelton manifest` prints it from the CLI.

## Consequences and limits

- The manifest describes the SDK's declared data behaviour; it does not inspect application code.
- The doctor reports network, TLS and clock facts as unmeasured until an explicit network probe is added.
- Duplicate detection scans `sys.path`; it cannot see copies that are not importable.
- Outdated detection needs an external latest-version value.

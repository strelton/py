# ADR-0043 — Dependency Inventory and Configuration Audit

Status: accepted
Date: 2026-12-13

## Context

Workbook P-064 and PCAP-X01/X04 require a dependency inventory with end-of-life detection and a configuration audit.

## Decision

- `audit_python` compares the running interpreter with a built-in table of Python end-of-life dates.
- `audit_dependencies` accepts the loaded distributions from the inventory, or reads them itself, and compares versions with a caller-supplied end-of-life table.
- Lookup order is exact version, then major.minor, then major.
- Status is `eol`, `approaching` within 90 days, `supported` or `unknown`.
- `audit_config` reports debug in production, locals without an allowlist, source context in production, and invalid sample rates.
- `dependency_report` combines Python, packages and configuration findings and sets `ok` false for an EOL interpreter, an EOL package or an error finding.
- The CLI exposes `strelton deps audit`.

## Consequences and limits

- Package end-of-life dates are not bundled except for Python. Callers must supply a current table; absent data is reported as `unknown`, not `supported`.
- The audit is offline and does not query package indexes or the cloud.
- The configuration audit reads environment variables only and never reads secret values into the report.

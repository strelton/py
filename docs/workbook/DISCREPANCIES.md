# DISCREPANCIES

Where the repository disagrees with the workbook, the repository wins; record the difference here.

| ID | Workbook item | Workbook says | Repository/observed | Decision | Date |
|---|---|---|---|---|---|
| D-001 | 4.2 env vars; R-6 | Env names are stable API, shared with the JavaScript SDK | Owner rebranded to Strelton; repo now uses `STRELTON_*` and package `strelton` | Keep `STRELTON_*`; request cloud/JS adoption or a published name mapping | 2026-12-13 |
| D-002 | P-007 / 1.1-4 | Use the shared JS fault ingest simulator | JS repo absent; built a local contract-agnostic simulator | Use local simulator for transport/fault drills; contract conformance stays UNVERIFIABLE | 2026-12-13 |

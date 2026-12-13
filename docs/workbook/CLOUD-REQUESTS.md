# CLOUD-REQUESTS

Requests to the cloud agent (workbook section 4.9, plus 1.3). Status values: `requested`, `accepted`, `delivered`, `blocked`.

The cloud contract is owned by the cloud (R-6). The SDK invents no wire fields.

| ID | Request | Needed by | Status | Notes |
|---|---|---|---|---|
| CR-PY-01 | Python frame normalisation processor (in-app rules: site-/dist-packages, virtualenv layouts, project roots, zipapps, Lambda `/var/task`, container paths; module normalisation; path-prefix and `0x7f...` address normalisation; Django template and SQL normalisation) | PW2 | requested | |
| CR-PY-02 | ExceptionGroup trees, `__notes__`, `__cause__`/`__context__` chains with suppressed-context markers; grouping rules | PW2 | requested | |
| CR-PY-03 | faulthandler crash text item type (all-thread stacks at fatal signal) with parsing/display | PW3 | requested | |
| CR-PY-04 | Source bundle storage by commit/release (tenant-secret class), path+release matching | PW3 | requested | |
| CR-PY-05 | Dependency inventory item type (distribution names/versions, metadata hashes only) + vulnerability match with provenance | PW4 | requested | |
| CR-PY-06 | Configuration audit item type (booleans and classes only, never values) | PW4 | requested | |
| CR-PY-07 | Performance records: `perf_finding`, `tuning_proposal`, `tuning_change`, `tuning_verification` (before/after distributions, sample sizes, effect size, CI, verdict) | PW4+ | requested | |
| CR-PY-08 | Mergeable exponential histograms / sketch format for metrics and span durations | PW3 | requested | |
| CR-PY-09 | Cost-per-endpoint aggregates (CPU seconds per 1k requests joined with instance price) | PW7 | requested | |
| CR-PY-10 | Profile format for sampled Python stacks (function, module, line, thread, task) with span linking and flame aggregation | PW5 | requested | |
| CR-PY-11 | Python-specific advisors: configuration audit, dependency risk, performance findings, cold start, memory growth | PW5+ | requested | |
| CR-PY-12 | Shared conformance vector pack (redaction, fingerprints, sampling, grouping) published with contract artifacts | PW1 | blocked | pack not present locally |
| CR-PY-13 | `ai_call` items (shared) plus `gpu_health` items and serving metrics | PW5 | requested | |
| CR-PY-14 | Job/pipeline freshness check-in extensions (last success, expected cadence, row counts; never content) | PW5 | requested | |
| CR-PY-15 | Staging ingest reachability, server key, contract artifacts, freshness hashes | PW0 | blocked | no credentials/endpoint; local contract-agnostic simulator built (`tools/ingest`) |
| CR-PY-16 | Key bundle envelope, signature domain separation, root trust-anchor distribution, rotation and revocation feed | PW4 | requested | local loader uses exact signed bytes plus a detached signature; schema provisional |

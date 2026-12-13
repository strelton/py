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
| CR-PY-09 | Cost-per-endpoint aggregates (CPU seconds per 1k requests joined with instance price) | PW7 | requested | SDK-side arithmetic and assumptions implemented; cloud price join remains requested |
| CR-PY-10 | Profile format for sampled Python stacks (function, module, line, thread, task) with span linking and flame aggregation | PW5 | requested | |
| CR-PY-11 | Python-specific advisors: configuration audit, dependency risk, performance findings, cold start, memory growth | PW5+ | requested | |
| CR-PY-12 | Shared conformance vector pack (redaction, fingerprints, sampling, grouping) published with contract artifacts | PW1 | requested | local copy in `vectors/conformance.json`, wired into the `vectors` drill; upstream pack still requested |
| CR-PY-15 | Confirm wire v2 negotiation header and item schema | PW1 | requested | Python sends `X-Strelton-Wire: 1` and `X-Strelton-Wire-Supported: 1,2`, upgrades on `X-Strelton-Wire: 2`; header names are provisional (R107) |
| CR-PY-16 | Confirm browser relay header allowlist and origin policy | PW1 | requested | Python relay strips cookies and authorization, forwards content type, encoding and bounded user agent, and fails closed without an origin allowlist |
| CR-PY-13 | `ai_call` items (shared) plus `gpu_health` items and serving metrics | PW5 | requested | |
| CR-PY-14 | Job/pipeline freshness check-in extensions (last success, expected cadence, row counts; never content) | PW5 | requested | |
| CR-PY-15 | Staging ingest reachability, server key, contract artifacts, freshness hashes | PW0 | blocked | no credentials/endpoint; local contract-agnostic simulator built (`tools/ingest`) |
| CR-PY-16 | Key bundle envelope, signature domain separation, root trust-anchor distribution, rotation and revocation feed | PW4 | requested | local loader uses exact signed bytes plus a detached signature; schema provisional |

## Contract alignment (P-010)

The Python SDK mirrors the JavaScript SDK contract for runtime keys, connection strings and ingest hostnames. These are the values the Python implementation enforces and sends; no Python-only wire fields are added.

| Item | Canonical value | Enforcement |
|---|---|---|
| Public key | `bra_pub_<secret>` | accepted for runtime ingest |
| Live key | `bra_live_<secret>` | accepted for runtime ingest |
| Test key | `bra_test_<secret>` | accepted for runtime ingest |
| Personal token | `bra_pat_<secret>` | rejected as a runtime ingest key |
| Service account token | `bra_sa_<secret>` | rejected as a runtime ingest key |
| Connection string | `strelton://<key>@<host>[:port]/<project>?environment=&region=&release=` | `parse_connection` |
| HTTP connection string | `http[s]://<key>@<host>[:port]/<project>` | `parse_connection` |
| Envelope path | `/api/<project>/envelope` | `Connection.envelope_url` |
| Default hosts | `strelton.io`, `*.strelton.io`, `localhost`, `127.0.0.1`, `::1` | `DEFAULT_ALLOWED_HOSTS` |
| Unknown hosts | refused before a key is sent | `parse_connection` |

The key model, query parameters, envelope path and host allowlist are the same contract points the JavaScript SDK ADRs define. The JavaScript repository is not present in this workspace, so this table is the local canonical copy for review; any JavaScript ADR change must update this table and the Python constants together.

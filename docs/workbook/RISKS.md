# RISKS

Maintained from workbook section 11.11. Update likelihood/impact and mitigations as the build proceeds.

| ID | Risk | Likelihood | Impact | Mitigation | Status |
|---|---|---|---|---|---|
| R1 | Process-model bugs cause lost or duplicated events | med | high | Drills on every launcher, fork and signal behavior | open |
| R2 | Performance claims that are wrong | med | high | Statistical method, A/A drills, inconclusive verdicts, calibration | open |
| R3 | Tuning causes harm | low | high | Advise-only start, canary, approvals, guard metrics, rollback, host ceilings | open |
| R4 | Privacy regressions | med | high | Canary engine, safe value rules, manifest gate, inspector equals bytes | open |
| R5 | Overhead creep | med | med | Budgets as gates, nightly benchmark comparison | open |
| R6 | Library churn breaks integrations | high | med | Version ranges, nightly matrix, official extension points first | open |
| R7 | Free-threaded and subinterpreter instability | med | med | Dedicated drills, conservative claims | open |
| R8 | Supply chain attack on the package | low | high | No install-time code, zero deps, trusted publishing, attestations, reproducible builds, reserved names | open |
| R9 | Scope: too many integrations too early | high | med | Waves, drills-only counting | open |
| R10 | Dependence on cloud features not yet built | high | med | CLOUD-REQUESTS, capability negotiation, PARTIAL markers | open |
| R11 | Statistical misuse by users reading dashboards | med | med | Verdict wording, required sample sizes, no claims without records | open |
| R12 | Sandbox limits (no GPU, no real servers) | high | med | PARTIAL markers, never claim unproven results | open |
| R13 | Cross-SDK naming divergence after the Strelton rebrand | high | med | Agree `STRELTON_*` adoption or a mapping with cloud/JS; keep key kinds unchanged | open |
| R14 | Custom representers block or run long; the budget is measured after the call | med | med | Keep representers explicit; document the limit; add thread isolation if a real case appears | open |
| R15 | In-app classification mislabels vendored or editable-install code | med | med | Configurable roots, documentation, drills with explicit roots | open |
| R16 | Global hooks conflict with other SDKs or host frameworks | med | high | Chain originals, idempotent install, guarded uninstall, coexistence drills later | open |
| R17 | Bounded queue drops events under sustained backpressure | med | med | Count drops, surface stats, size guidance, disk queue later (P-060) | open |
| R18 | Fork from a multi-threaded host can corrupt host state | low | high | Reset our lock in `after_in_child`; document the limit; drill single-threaded fork | open |
| R19 | Scope merge order surprises users | med | low | Document global < isolation < current; drill merge and removal | open |
| R20 | DSN shape is local until the shared JavaScript contract arrives | med | med | Isolate the parser, document the form, adjust when the contract lands | open |
| R21 | Wildcard allowlist admits unintended subdomains | low | high | Suffix match on a label boundary; explicit lists; no bare `*` | open |
| R22 | The raw key remains reachable through `Connection.key` | med | med | Only transport consumes it; redacted repr and `redacted()`; safe-value denylist; review | open |
| R23 | Request paths may contain identifiers or secrets | med | med | Capture path only, never query, headers or body; redaction engine in P-014 | open |
| R24 | Middleware ordering with host frameworks changes behaviour | low | med | Framework-neutral wrapper, document placement, adapters in P-038 | open |
| R25 | Process-wide facade state means nested init replaces prior configuration | med | med | Locked swap, close previous state, document one init per process | open |
| R26 | Lazy attributes are cached and can hide later monkeypatching | low | low | Cache intentionally; drills run in fresh interpreters | open |
| R27 | CLI stores tokens and DSNs in 0600 files, not the OS keyring yet | med | high | Atomic 0600 writes, redacted output, keyring in the full CLI | open |
| R28 | CLI skeleton lives in the core wheel | low | med | Lazy imports, wheel and import gates, extract to strelton-cli later | open |
| R29 | Stacked HTTP clients produce duplicate nested spans; clients imported after init are missed | med | med | Instrument only already-imported libraries, document `instrument_http()` for later imports, collapse duplicates later | open |
| R30 | HTTP instrumentation could capture query strings, headers or bodies and leak secrets | low | high | Capture scheme, host, port and path only; drill asserts a query token never reaches span data; review new instrumentations | open |
| R31 | Process-wide HTTP monkeypatches cannot be removed cleanly | low | med | Patch once and idempotently, keep the patched surface small, add a reversible layer when a host needs it | open |
| R32 | Deterministic sampling can drop traces that contain errors | med | high | Inherit the upstream decision, document the limit, add error-biased sampling in P-017 | open |
| R33 | Redaction misses arbitrary low-entropy secrets outside a denied key or configured pattern | med | high | Denied-key rules, explicit `patterns_add`, entropy detection, canary drill, fail-closed delivery | open |
| R34 | Local redaction rules may diverge from the shared JavaScript vector pack | high | med | Local vector drill, versioned rule table, run the shared pack when P-011 unblocks | open |
| R35 | Custom redaction patterns can be expensive or bypass the safe matcher | med | med | Length cap, unsafe-pattern filter, 32 KB scan cap and 50 ms per-event deadline | open |
| R36 | Regional consent defaults may not match the owner's legal policy | med | high | Explicit `STRELTON_CONSENT_DEFAULT`, documented categories, owner sign-off | open |
| R37 | Withdrawal purges only in-memory queues and known identifiers; in-flight or persisted data is not recalled | med | high | Purge queue and at-exit buffer, clear known identifiers, add persistent purge when P-060 lands | open |
| R38 | Web wrappers do not create request consent scopes automatically | med | med | `consent_scope` is available; wire adapters in the framework wave | open |
| R39 | Pure-Python Ed25519 verification is slower than a native library and not constant time | low | med | ~3.79 ms per verification, used only for infrequent signed data; add an optional accelerator later | open |
| R40 | The local key bundle schema and caller-supplied root are provisional until the cloud contract lands | med | high | Strict local schema, exact-byte signature, caller-owned trust anchor, cloud request CR-PY-16 | open |
| R41 | No refresh or revocation feed exists yet; a revoked key can remain trusted in a stale bundle | med | high | Disk cache and validity windows exist; P-058 applies verified documents but a periodic refresh and revocation feed remain future work | open |
| R42 | Cofactorless verification does not reject small-order public keys separately | low | med | RFC equation is enforced; add strict small-order checks if the contract requires them | open |
| R43 | Breadcrumbs can capture application data if the redactor misses a secret shape | med | high | Bounded ring, always-on redaction, safe-value normalisation, no bodies; review patterns | open |
| R44 | A root logging handler can be noisy or duplicate application logging | low | med | Opt-out `breadcrumbs.logging`, SDK namespace skipped, recursion guard, handler never raises | open |
| R45 | Release and environment detection can mislabel a deployment | med | med | Explicit settings win, source recorded in `Config`, deterministic precedence documented | open |
| R46 | HTTP breadcrumbs are only recorded while tracing instrumentation is active | low | low | `record_http` available to integrations; future HTTP integration without tracing | open |
| R47 | An over-broad ignore entry can hide real errors | med | high | Explicit prefixes, bounded glob engine, inspector shows configuration, no regex | open |
| R48 | The local fingerprint can collapse distinct errors with the same type and message | med | med | Include in-app frames; replace with shared grouping vectors in P-016; expose counts | open |
| R49 | Capturing control-flow exceptions can create noisy or misleading events | low | med | Drop is the default; capture is opt-in and explicit | open |
| R50 | The provisional `dedupe` event block may not match the cloud wire schema | med | med | Emit only when counts exist; contract review and schema validation before release | open |
| R51 | The provisional `exceptions` and `notes` event keys may not match the cloud schema | med | med | Bounded local shape, contract request CR-PY-02, schema review before release | open |
| R52 | Group traversal truncates deep or wide trees | low | med | Explicit `exceptions_truncated` and `chain_truncated` flags; caps are configurable | open |
| R54 | Reloader detection is heuristic and can miss programmatic uvicorn reload | med | med | Environment and process facts, explicit reason in diagnostics, document the guard requirement | open |
| R55 | A duplicate init replaces state and may briefly run two transports | low | med | Warning and counter, previous state closed in the swap, one init per process recommended | open |
| R56 | Check-in event shape and `job` event type are provisional | med | low | Local-only until CR-PY-02; covered by the jobs drill | open |
| R57 | `strelton run` executes target code in the launcher process | low | med | Same process is intentional; document that it is not a sandbox, and exit after the target | open |
| R58 | Lambda `module_ms` starts at module import, not process start | low | low | Documented approximation; use a future runtime hook for exact phases | open |
| R59 | Lambda flush timeout may be too short for a slow endpoint | med | med | Configurable timeout; flush in `finally`; extension helper documented | open |
| R60 | Runtime health facts depend on Linux `/proc` and `/sys` | med | low | Unavailable fields return `None`; document platform scope | open |
| R61 | Health facts are not yet wired into the event pipeline | med | low | P-046 provides local facts; P-063 adds snapshots and prediction | open |
| R62 | Default log attribute allowlist can drop application fields | med | low | Explicit `LogPolicy` allowlist; documented in the ADR | open |
| R63 | Log sampling drop counts are local only | low | low | Self-telemetry integration remains later work | open |
| R64 | Histogram quantiles are bucket estimates | med | med | Shared scale and quantile semantics documented; cloud must match | open |
| R65 | Cardinality guard is process-local | med | low | Overflow bucket and counts are sent; no global registry | open |
| R66 | Process crash detection only occurs on the next start | med | low | Marker is documented; stale markers emit a crashed session | open |
| R67 | Concurrent process sessions with the same marker name overwrite state | med | low | Unique process names required; marker format includes pid | open |
| R68 | Crash directory may be world-writable or owned by another user | high | low | Directory permission and ownership checks; delivery is skipped on failure | open |
| R69 | Crash files contain local frame paths | med | low | Raw text is bounded and redacted in delivery; no locals are written | open |
| R70 | SQL sanitiser is heuristic and can miss unusual dialect literals | high | med | Parameters are never captured; bounded output; dedicated sanitisation drill | open |
| R71 | SQLAlchemy and Django integrations are opt-in and need framework hooks | med | low | Explicit adapters and documented installation; sqlite and generic DB-API paths drilled | open |
| R72 | Free-threaded build is unavailable in the sandbox | high | high | Detection and explicit locks implemented; concurrency drill passes on GIL build; owner must run on a free-threaded build | open |
| R73 | Bounded thread stress cannot prove absence of every race | med | med | Exact-count and timeout checks; long soak and race detector still required | open |
| R74 | Huey and ARQ APIs have no standard header carrier | med | med | Publish spans always emitted; consumer continuation requires an application carrier | open |
| R75 | Queue adapters are proxies and can be bypassed by original client references | med | low | Documented; spans only cover calls through the proxy | open |
| R76 | Opt-in locals and source context increase privacy exposure | high | med | Off by default; allowlist, safe values, redaction and caps; documented | open |
| R77 | Source bundle upload endpoint is unproven | med | med | Upload implemented with token guard; owner must verify against staging | open |
| R78 | Doctor network, TLS and clock probes are not measured | med | med | Reported as `not_measured`; no false green claim | open |
| R79 | Data manifest is static and may drift from runtime behaviour | med | low | Capability list reviewed with drills; regenerate on changes | open |
| R80 | N+1 detection is count-based and not causal | med | low | Counts, durations and suggestions only; no improvement claim | open |
| R81 | N+1 observation is not automatic for every database client | med | med | Adapters and callers feed the detector; later integration | open |
| R82 | Explain cannot retrieve remote events by identifier | med | low | Operates on supplied payload; documented | open |
| R83 | Import timing is opt-in and not an always-on startup hook | med | low | Explicit `ImportTimer`; no background overhead | open |
| R84 | Scheduler adapters drilled against fakes, not real libraries | med | med | Fake scheduler and wrapped callables; staging run required | open |
| R85 | Scheduler timeout cannot interrupt a blocking callable | med | med | Detected after return; documented, not a kill switch | open |
| R86 | Additional framework adapters drilled against fakes | med | low | All eight adapters now exercised with real packages | closed |
| R87 | Falcon ASGI and full Tornado lifecycle are not covered | med | low | Real Tornado application lifecycle covered; Falcon ASGI still out of scope | open |
| R88 | Local inspector lacks trace, log, metric and job views | med | low | Raw payload and explain endpoint only; v0 | open |
| R89 | Local server store is in memory and lost on stop | low | low | Development tool; documented | open |
| R90 | Wizard recipes only append an init block | med | low | Framework-specific wrappers and signal recipes implemented | closed |
| R91 | Wizard verification does not run the app or confirm an event | med | low | `wizard-real` starts all five scaffolds and confirms a delivered event | closed |
| R92 | Remote config client is not wired into init or tracing | med | med | Standalone client; integration pending | open |
| R93 | Remote config cache is not encrypted | low | low | Signed public configuration; no secrets | open |
| R94 | Impact hash salt rotation changes every identifier | med | med | Rotation must be coordinated with the cloud side | open |
| R95 | Package EOL data is not bundled | med | low | A Django LTS table and Python dates ship with the SDK; callers can override and missing data is unknown | closed |
| R96 | Cold-start analysis does not capture importtime automatically | low | low | `capture_importtime` runs `python -X importtime` with a validated module name | closed |
| R97 | Disk queue uses one file per event | low | low | Bounded by count and bytes; monitor inode use | open |
| R98 | Feature flags have no remote provider or exposure events | med | low | Definitions are local; add a provider later | open |
| R99 | Pool sampling is caller-driven | med | low | Integrate with pool events before relying on it | open |
| R100 | Thread loop sampler measures its own heartbeat | med | low | Call beat from the real loop for accurate data | open |
| R101 | Request CPU is process-wide | med | low | Do not attribute CPU to one request under concurrency | open |
| R102 | Memory OOM prediction ignores cgroup limits | med | low | cgroup v1/v2 limit detection implemented; explicit limit still wins | closed |
| R103 | OTel bridge has no exporter SDK or retries | low | low | Callers adapt mappings and retry failures | open |
| R104 | Host agent transport has no socket, auth or acknowledgement | med | med | Supply a sender that handles transport security and retries | open |
| R105 | P-043 wire v2, relay and cloud dashboard drills are not implemented | med | med | D-CTR-014/015/016 pass against the local ingest simulator; cloud dashboard comparison remains a deployment check | closed |
| R107 | Wire v2 header names and relay header allowlist are inferred | med | low | The JavaScript workbook is absent; ADR 0054 records `X-Strelton-Wire` and the conservative relay header set, confirm before production | open |
| R106 | Sentry baseline compares non-equivalent init and capture configurations | low | low | Import and memory are comparable; init/capture numbers are lower bounds, documented | open |
| R108 | Tail buffer evicts oldest events under sustained load | med | med | Bounded deque, eviction counter and error bypass; size guidance in ADR 0061 | open |
| R109 | AI provider wrappers rely on duck typing, not vendor SDK contracts | high | med | Generic provider/model keys, local fakes in drills, staging run with real SDKs required | open |
| R110 | MCP and FastMCP concrete APIs may differ from the drilled session shape | med | med | Duck-typed client and server wrappers; official SDK integration test remains | open |
| R111 | Azure cold-start timing starts at module import, not process start | low | low | Same approximation as Lambda, documented in ADR 0064 | open |
| R112 | Scrapy middleware counts only output items, not every pipeline stage | low | low | Callback and output spans are explicit; no claim of full pipeline coverage | open |
| R113 | Attachment content can carry sensitive application data | med | high | Metadata by default, explicit `include_content`, type allowlist, 1 MiB and count caps, no path names | open |
| R114 | Print capture can copy secrets from stdout or stderr | med | high | Explicit context manager, always-on redaction, line and byte caps, streams restored | open |
| R115 | Disk walks can be slow or cross mount boundaries | med | low | Entry cap, no symlink following by default, errors counted, `truncated` flag | open |
| R116 | SLO and alarm thresholds can be misread as cloud truth | med | med | Local window and counts, documented as estimates, cloud remains authoritative | open |
| R117 | AI budget keys depend on caller-supplied hashes | med | med | Only hashed keys accepted, no raw ids stored, attribution namespace in key | open |
| R118 | Compatibility shims drift from implementation exports | low | med | Shims are generated from each module's `__all__`; mypy checks every import; conformance rejects shim logic | open |
| R119 | Cron parser accepts a schedule that the host agent cannot run | low | med | Parser validates ranges and steps; host agent remains the source of truth for next runs | open |
| R120 | GPU health reads are unavailable, partial or permission denied | high | low | Optional provider, empty or partial result, no exception to the application, provider injection drill | open |
| R121 | Notebook or batch metadata carries source, outputs or data samples | high | low | Forbidden metadata keys, strict notebook privacy defaults, count-only batch metrics, drills | open |
| R122 | Continuous profile windows grow without bound or expose source | med | low | Window ring, unique-stack cap, top-N cap, count-only summaries, deterministic drill | open |
| R123 | Tuning playbook applies a harmful change without approval or rollback | high | low | Typed action allowlist, headroom and canary ceilings, named reviewer, automatic undo on regression, receipts | open |
| R124 | Endpoint cost aggregation leaks identifiers or overstates money | med | low | Query and fragment stripping, identifier placeholders, cardinality bound, explicit price and assumptions, known-input drill | open |
| R125 | Prompt signal counting retains prompt text or evaluation data grows unbounded | high | low | Local phrase matching only, count-only events, bounded evaluation deque and resilience attempts, leak check in drill | open |
| R126 | Vector payloads or ML tensors leak through telemetry | high | low | Count-only vector spans, content-free events, import-free runtime detection, byte summaries for OOM, leak checks in drills | open |
| R127 | Supply-chain checks read package files or trust unsigned names | med | low | Metadata-only scan, injected trusted list, no file contents, bounded findings, heuristic warnings | open |
| R128 | Data operation or job telemetry retains rows, schemas or payloads | high | low | Count-only events, opt-in sampling, row counts from result size, bounded retention, privacy checks in drill | open |
| R129 | Training, loading or threat telemetry retains data, weights, URLs or statements | high | low | Numeric and category-only events, allowlisted failure causes, opt-in pattern counters, no payload storage, bounded routes, privacy checks in drills | open |
| R130 | Flat package layout breaks imports, wheel contents or drill paths | med | low | Wheel build inspection, conformance, mypy, full drill suite, explicit force-include entries | open |
| R131 | GUI or remote profiling events retain widget text, document contents, locals or exception messages | high | low | Metadata-only GUI default, no GUI imports, stack-only remote results, injected sender, approval id, bounded samples, privacy checks in drills | open |
| R132 | Cloud ML job events retain environment values, hyperparameters or data | high | low | Fixed marker detection, bounded job ids, counts and durations only, no environment copying, privacy checks in the `ml-jobs` drill | open |
| R133 | Constrained runtimes import thread, socket or urllib code or exceed fetch body limits | high | low | `FetchTransport` uses only json and typing, injected fetch, body cap, no thread/socket imports, drill checks | open |
| R134 | A release ships with mismatched versions or package-root metadata | high | low | `release_gate.py` checks five version sources, clean tree, tag commit, wheel and sdist contents, metadata and provenance | open |
| R135 | Runtime modules fail to import on the declared Python 3.9 floor | high | low | Postponed annotations in failing modules, `compat_matrix.py` probe on 3.9–3.13 and free-threaded 3.13, `py39-compat` drill | open |
| R136 | Release bundle omits documentation, launcher metadata or artifact hashes | med | low | `pack_release.py` writes `RELEASE.json` and `SHA256SUMS`, includes README, changelog, licence, ADRs and release evidence, and is checked by the release drill | open |

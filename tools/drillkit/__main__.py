import argparse
import sys
from pathlib import Path

from .drills import (
    accounting,
    ai,
    ai_agents,
    ai_budgets,
    ai_signals,
    attachments,
    azure_functions,
    batch,
    breadcrumbs,
    celery,
    cli,
    coldstart,
    concurrency,
    concurrency_advisor,
    concurrency_free_threaded,
    config,
    connection,
    consent,
    constrained_runtime,
    continuous_profile,
    contract,
    crashfiles,
    data_apps,
    data_jobs,
    data_loading,
    db,
    db_advisor,
    dependency_audit,
    deployment,
    disk_usage,
    diskqueue,
    doctor_manifest,
    ed25519,
    edge_catalog,
    edge_runtime,
    endpoint_cost,
    exception_groups,
    exception_hooks,
    explain_inventory,
    facade,
    feature_flags,
    filters,
    framework_integrations,
    frameworks,
    gpu_health,
    gpu_soft,
    graphql,
    grpc,
    gui_frameworks,
    health,
    health_alarms,
    hello,
    hostagent,
    impact,
    ingest_fault_500,
    ingest_roundtrip,
    jobs,
    launchers,
    local_server,
    logs,
    loopwatch,
    mcp,
    memory,
    metrics,
    ml_jobs,
    ml_runtime,
    model_serving,
    n_plus_one,
    notebooks,
    orchestration,
    os_spawn,
    otel_bridge,
    perf,
    performance_loop,
    playbooks,
    pools,
    print_capture,
    privacy_process,
    process_model,
    profiling,
    py39_compat,
    queues,
    redaction,
    reference,
    relay,
    release_gate,
    release_pack,
    reloader,
    remote_config,
    remote_config_wiring,
    remote_profile,
    replay,
    safe_values,
    schedulers,
    scopes,
    scorecard,
    sdk_parity,
    sdk_soak,
    security_signals,
    serverless,
    sessions,
    slo,
    soak,
    source_context,
    stack_capture,
    streaming,
    supply_chain,
    tail_sampling,
    threat_signals,
    timers,
    tracing,
    training_runs,
    transport,
    vector_stores,
    vectors,
    verification,
    web,
    wizard,
    wizard_real,
    worker_health,
)
from .evidence import EvidenceStore
from .runner import Drill, run_drill

REGISTRY = {
    "accounting": Drill(
        "accounting",
        "Per-request CPU, wall time and allocation accounting",
        accounting,
    ),
    "hello": Drill("hello", "Import the core package and print its version", hello),
    "hostagent": Drill(
        "hostagent",
        "Host identity, correlation blocks, deploy ids and local transport",
        hostagent,
    ),
    "ingest-roundtrip": Drill(
        "ingest-roundtrip",
        "Send one JSON event to the local ingest simulator and verify it is recorded",
        ingest_roundtrip,
    ),
    "ingest-fault-500": Drill(
        "ingest-fault-500",
        "Send one event to a simulator injecting HTTP 500 and verify the fault",
        ingest_fault_500,
    ),
    "safe-values": Drill(
        "safe-values",
        "Sanitize hostile objects without calling repr, str, format, iter or len",
        safe_values,
    ),
    "stack-capture": Drill(
        "stack-capture",
        "Capture frames, in-app flags, normalised messages and exception chains",
        stack_capture,
    ),
    "exception-hooks": Drill(
        "exception-hooks",
        "Chain excepthook, threading, unraisable and asyncio handlers without raising",
        exception_hooks,
    ),
    "exception-groups": Drill(
        "exception-groups",
        "ExceptionGroup trees, notes, except* and bounded traversal",
        exception_groups,
    ),
    "scopes": Drill(
        "scopes",
        "Merge global, isolation and current scopes; propagate to tasks and threads",
        scopes,
    ),
    "process-model": Drill(
        "process-model",
        "Detect the process model and reset identity and sequence after fork",
        process_model,
    ),
    "privacy-process": Drill(
        "privacy-process",
        "Privacy redaction, consent and process identity suite",
        privacy_process,
    ),
    "jobs": Drill(
        "jobs",
        "Check-ins, strelton.monitor and strelton run with crash capture",
        jobs,
    ),
    "local-server": Drill(
        "local-server",
        "Loopback local ingest, token auth, inspector and replay",
        local_server,
    ),
    "serverless": Drill(
        "serverless",
        "AWS Lambda wrapper, cold-start basics and per-invocation flush",
        serverless,
    ),
    "health": Drill(
        "health",
        "Runtime facts, cgroups, GC callbacks and event-loop lag",
        health,
    ),
    "impact": Drill(
        "impact",
        "Salted user, tenant and session hashes for impact analysis",
        impact,
    ),
    "logs": Drill(
        "logs",
        "Structured logs, templates, sampling and logger adapters",
        logs,
    ),
    "loopwatch": Drill(
        "loopwatch",
        "Event-loop stall sampling and summaries",
        loopwatch,
    ),
    "metrics": Drill(
        "metrics",
        "Counters, gauges, sets, mergeable histograms and timers",
        metrics,
    ),
    "memory": Drill(
        "memory",
        "RSS growth, OOM prediction and health snapshots",
        memory,
    ),
    "sessions": Drill(
        "sessions",
        "Request and process sessions, crash markers, sampling and consent",
        sessions,
    ),
    "sdk-parity": Drill(
        "sdk-parity",
        "Reference SDK surface: scopes, hooks, attachments, metrics, logs, profiling and sessions",
        sdk_parity,
    ),
    "soak": Drill(
        "soak",
        "Bounded randomized soak of the durable queue with fault recovery",
        soak,
    ),
    "scorecard": Drill(
        "scorecard",
        "Sentry baseline columns and execution counts are populated",
        scorecard,
    ),
    "sdk-soak": Drill(
        "sdk-soak",
        "Short SDK event-pipeline soak with memory and thread bounds",
        sdk_soak,
    ),
    "contract": Drill(
        "contract",
        "D-CTR-011 to D-CTR-016 and D-PRM-014 to D-PRM-019",
        contract,
    ),
    "crashfiles": Drill(
        "crashfiles",
        "faulthandler crash files, watchdog dumps and exit classification",
        crashfiles,
    ),
    "db": Drill(
        "db",
        "Database spans, sanitised statements and client adapters",
        db,
    ),
    "dependency-audit": Drill(
        "dependency-audit",
        "Dependency EOL checks and configuration audit",
        dependency_audit,
    ),
    "diskqueue": Drill(
        "diskqueue",
        "Crash-safe on-disk queue with recovery and optional encryption",
        diskqueue,
    ),
    "doctor-manifest": Drill(
        "doctor-manifest",
        "Full doctor checks and generated data manifest",
        doctor_manifest,
    ),
    "n-plus-one": Drill(
        "n-plus-one",
        "Repeated database statement detection and slow span enrichment",
        n_plus_one,
    ),
    "otel-bridge": Drill(
        "otel-bridge",
        "Convert Strelton spans into OpenTelemetry-shaped payloads",
        otel_bridge,
    ),
    "pools": Drill(
        "pools",
        "Database and worker pool saturation observations",
        pools,
    ),
    "perf": Drill(
        "perf",
        "Loop stall detection, cold-start phases and queue throughput bounds",
        perf,
    ),
    "explain-inventory": Drill(
        "explain-inventory",
        "Interactive event explanation and import-time inventory",
        explain_inventory,
    ),
    "concurrency-free-threaded": Drill(
        "concurrency-free-threaded",
        "Free-threaded interpreter detection and concurrency stress",
        concurrency_free_threaded,
    ),
    "concurrency": Drill(
        "concurrency",
        "Free-threaded facts and concurrent event, metric and log stress",
        concurrency,
    ),
    "vectors": Drill(
        "vectors",
        "Shared conformance vectors for redaction, fingerprints, grouping and sampling",
        vectors,
    ),
    "queues": Drill(
        "queues",
        "Queue publish/consume spans, trace continuation and client adapters",
        queues,
    ),
    "schedulers": Drill(
        "schedulers",
        "Scheduler adapters with catch-up, misfire and timeout policies",
        schedulers,
    ),
    "source-context": Drill(
        "source-context",
        "Opt-in locals and source context with source bundles",
        source_context,
    ),
    "reloader": Drill(
        "reloader",
        "Detect Django, Flask and uvicorn reloaders; skip parents and count duplicate init",
        reloader,
    ),
    "remote-config-wiring": Drill(
        "remote-config-wiring",
        "Signed config applied to init, error sampling and tracing",
        remote_config_wiring,
    ),
    "remote-config": Drill(
        "remote-config",
        "Signed remote configuration, cache, expiry and dynamic sampling",
        remote_config,
    ),
    "transport": Drill(
        "transport",
        "Inline, thread and at-exit delivery with retry and a circuit breaker",
        transport,
    ),
    "connection": Drill(
        "connection",
        "Parse the DSN, enforce key kinds and allowlisted hosts, redact the key",
        connection,
    ),
    "config": Drill(
        "config",
        "Build typed config from the environment with a debug logger and redacted inspector",
        config,
    ),
    "web": Drill(
        "web",
        "WSGI and ASGI request isolation, status capture and untouched bodies",
        web,
    ),
    "facade": Drill(
        "facade",
        "Lazy public API, init, capture, scope, flush, close and the import gate",
        facade,
    ),
    "feature-flags": Drill(
        "feature-flags",
        "Deterministic feature flags and OpenFeature-style resolution",
        feature_flags,
    ),
    "cli": Drill(
        "cli",
        "CLI skeleton: login, whoami, init, doctor, send-event and config show",
        cli,
    ),
    "coldstart": Drill(
        "coldstart",
        "Cold-start phases and python -X importtime analysis",
        coldstart,
    ),
    "tracing": Drill(
        "tracing",
        "Spans, W3C/B3 propagation, web spans and outgoing HTTP instrumentation",
        tracing,
    ),
    "redaction": Drill(
        "redaction",
        "Always-on key, pattern, regional and entropy redaction before delivery",
        redaction,
    ),
    "consent": Drill(
        "consent",
        "Category consent, request scopes, withdrawal, queue purge and identifier purge",
        consent,
    ),
    "edge-catalog": Drill(
        "edge-catalog",
        "Workbook edge-case catalog mapped to registered drills",
        edge_catalog,
    ),
    "edge-runtime": Drill(
        "edge-runtime",
        "Feasible edge cases: symlinks, warning errors, MemoryError and spawn",
        edge_runtime,
    ),
    "ed25519": Drill(
        "ed25519",
        "RFC 8032 vectors, malformed signatures and signed key bundle loading",
        ed25519,
    ),
    "breadcrumbs": Drill(
        "breadcrumbs",
        "Bounded redacted breadcrumbs, logging bridge and release/environment detection",
        breadcrumbs,
    ),
    "filters": Drill(
        "filters",
        "Ignore lists, control-flow policy, bounded dedupe and counted suppression",
        filters,
    ),
    "frameworks": Drill(
        "frameworks",
        "Litestar, Quart, Sanic, Falcon, Bottle, Pyramid, Tornado and aiohttp adapters",
        frameworks,
    ),
    "framework-integrations": Drill(
        "framework-integrations",
        "Django, Flask, FastAPI and Starlette integrations",
        framework_integrations,
    ),
    "celery": Drill("celery", "Celery task instrumentation", celery),
    "launchers": Drill(
        "launchers",
        "gunicorn, uvicorn, uWSGI, hypercorn and daphne launchers",
        launchers,
    ),
    "performance-loop": Drill(
        "performance-loop",
        "D-LOOP detection, explanation and profiling overhead",
        performance_loop,
    ),
    "relay": Drill(
        "relay",
        "Browser relay apps for ASGI, WSGI, Django, Flask, FastAPI and Starlette",
        relay,
    ),
    "wizard-real": Drill(
        "wizard-real",
        "Real Django, Flask, FastAPI, Celery and Lambda scaffolds through the wizard",
        wizard_real,
    ),
    "wizard": Drill(
        "wizard",
        "Framework detection, preview, apply, verify and undo",
        wizard,
    ),
    "tail-sampling": Drill(
        "tail-sampling",
        "Bounded error-priority buffering and deterministic release",
        tail_sampling,
    ),
    "graphql": Drill(
        "graphql",
        "Operation names, resolver timing and variable exclusion",
        graphql,
    ),
    "grpc": Drill(
        "grpc",
        "Client and server interceptors with trace propagation",
        grpc,
    ),
    "ai": Drill(
        "ai",
        "Provider token, latency, streaming and cost metadata",
        ai,
    ),
    "ai-agents": Drill(
        "ai-agents",
        "Agent runs, tools, retrievers and chains",
        ai_agents,
    ),
    "supply-chain": Drill(
        "supply-chain",
        "Duplicate distributions, typosquat candidates and unowned site entries",
        supply_chain,
    ),
    "security-signals": Drill(
        "security-signals",
        "Audit hooks, secret names and outbound destination summaries",
        security_signals,
    ),
    "orchestration": Drill(
        "orchestration",
        "Airflow, Dagster and Prefect task spans with freshness",
        orchestration,
    ),
    "db-advisor": Drill(
        "db-advisor",
        "N+1 proposals and read-only EXPLAIN guards",
        db_advisor,
    ),
    "concurrency-advisor": Drill(
        "concurrency-advisor",
        "Pool, worker and queue proposals with evidence",
        concurrency_advisor,
    ),
    "verification": Drill(
        "verification",
        "Canary comparison, guard metrics, approval and undo",
        verification,
    ),
    "profiling": Drill(
        "profiling",
        "Sampling links, async stacks, allocations and lock states",
        profiling,
    ),
    "mcp": Drill(
        "mcp",
        "MCP client and server spans without arguments",
        mcp,
    ),
    "azure-functions": Drill(
        "azure-functions",
        "Azure Functions wrapper, detection and flush",
        azure_functions,
    ),
    "data-apps": Drill(
        "data-apps",
        "Scrapy callbacks plus Streamlit and Gradio app spans",
        data_apps,
    ),
    "replay": Drill(
        "replay",
        "Deterministic ordered event replay with timing",
        replay,
    ),
    "attachments": Drill(
        "attachments",
        "Opt-in typed attachments with size and count caps",
        attachments,
    ),
    "streaming": Drill(
        "streaming",
        "Streaming and websocket spans with timing and counts",
        streaming,
    ),
    "print-capture": Drill(
        "print-capture",
        "Opt-in bounded stdout and stderr capture with redaction",
        print_capture,
    ),
    "slo": Drill(
        "slo",
        "Success ratio, latency SLO and error-budget burn",
        slo,
    ),
    "worker-health": Drill(
        "worker-health",
        "Restart, timeout, kill and recycle counts",
        worker_health,
    ),
    "disk-usage": Drill(
        "disk-usage",
        "Bounded working-directory usage without file content",
        disk_usage,
    ),
    "health-alarms": Drill(
        "health-alarms",
        "Rate-limited threshold alarms as events",
        health_alarms,
    ),
    "ai-budgets": Drill(
        "ai-budgets",
        "Token and cost budgets with stream abort tracking",
        ai_budgets,
    ),
    "ai-signals": Drill(
        "ai-signals",
        "Prompt-injection counts, evaluation links and model resilience",
        ai_signals,
    ),
    "deployment": Drill(
        "deployment",
        "Serverless platform and frozen application detection",
        deployment,
    ),
    "endpoint-cost": Drill(
        "endpoint-cost",
        "CPU-seconds and money per endpoint with stated assumptions",
        endpoint_cost,
    ),
    "timers": Drill(
        "timers",
        "Cron schedule parsing for uninstrumented job timers",
        timers,
    ),
    "gpu-health": Drill(
        "gpu-health",
        "NVML-style GPU health counters without tensor data",
        gpu_health,
    ),
    "model-serving": Drill(
        "model-serving",
        "vLLM, Triton, TorchServe, BentoML, Ray Serve and TGI health",
        model_serving,
    ),
    "vector-stores": Drill(
        "vector-stores",
        "Vector store call counts and latencies without vectors or ids",
        vector_stores,
    ),
    "ml-runtime": Drill(
        "ml-runtime",
        "PyTorch, TensorFlow and JAX runtime facts without importing them",
        ml_runtime,
    ),
    "data-jobs": Drill(
        "data-jobs",
        "pandas, polars, Dask, Ray and Spark counts without data contents",
        data_jobs,
    ),
    "training-runs": Drill(
        "training-runs",
        "Step, throughput, checkpoint, failure and restart summaries without data",
        training_runs,
    ),
    "data-loading": Drill(
        "data-loading",
        "GPU idle time and worker starvation hints without input contents",
        data_loading,
    ),
    "threat-signals": Drill(
        "threat-signals",
        "SQL injection and SSRF pattern counts without payloads",
        threat_signals,
    ),
    "gui-frameworks": Drill(
        "gui-frameworks",
        "Qt, Tkinter, Kivy and wx exception hooks with metadata-only privacy",
        gui_frameworks,
    ),
    "remote-profile": Drill(
        "remote-profile",
        "Host-agent out-of-process sampling with approval and stack-only results",
        remote_profile,
    ),
    "ml-jobs": Drill(
        "ml-jobs",
        "Databricks, SageMaker, Vertex and Azure ML job counts and durations",
        ml_jobs,
    ),
    "constrained-runtime": Drill(
        "constrained-runtime",
        "Pyodide and Cloudflare Workers detection with fetch delivery",
        constrained_runtime,
    ),
    "release-gate": Drill(
        "release-gate",
        "Version alignment, artifact audit, provenance, SBOM and size table",
        release_gate,
    ),
    "release-pack": Drill(
        "release-pack",
        "Release bundle with docs, artifacts, RELEASE.json and SHA256SUMS",
        release_pack,
    ),
    "py39-compat": Drill(
        "py39-compat",
        "Import every runtime module on the Python 3.9 floor",
        py39_compat,
    ),
    "reference": Drill(
        "reference",
        "Generated configuration, API and integration reference is current",
        reference,
    ),
    "batch": Drill(
        "batch",
        "Spark, Ray, Dask, Flink and Beam batch job summaries",
        batch,
    ),
    "continuous-profile": Drill(
        "continuous-profile",
        "Bounded continuous sampling windows with retained summaries",
        continuous_profile,
    ),
    "notebooks": Drill(
        "notebooks",
        "Jupyter, Papermill and cloud notebook job detection",
        notebooks,
    ),
    "gpu-soft": Drill(
        "gpu-soft",
        "PyTorch OOM and NCCL-shaped errors in main and spawned worker",
        gpu_soft,
    ),
    "os-spawn": Drill(
        "os-spawn",
        "Spawn and forkserver children across Linux, macOS and Windows",
        os_spawn,
    ),
    "playbooks": Drill(
        "playbooks",
        "Tuning proposals with canary, approval, receipts and undo",
        playbooks,
    ),
}


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="drillkit")
    parser.add_argument("drills", nargs="*", default=["all"])
    parser.add_argument("--evidence-root", default=None)
    args = parser.parse_args(argv)
    names = list(REGISTRY) if "all" in args.drills else args.drills
    unknown = [name for name in names if name not in REGISTRY]
    if unknown:
        print(f"unknown drills: {', '.join(unknown)}", file=sys.stderr)
        return 2
    if args.evidence_root is None:
        store = EvidenceStore()
    else:
        store = EvidenceStore(Path(args.evidence_root))
    failures = 0
    for name in names:
        result = run_drill(REGISTRY[name], store)
        status = "PASS" if result.passed else "FAIL"
        print(f"{status} {result.drill_id} ({result.duration_ms:.1f} ms)")
        if not result.passed:
            failures += 1
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

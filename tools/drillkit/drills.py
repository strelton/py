import json
import sys
import time

from .evidence import DrillResult
from .ingest import send_event
from .sandbox import ROOT, base_env, interpreter_argv, run_command

CORE_VERSION = "1.6.7"


def _json_drill(
    name: str,
    script_name: str,
    python: str = "3.13",
    system: bool = False,
    deps: tuple[str, ...] = (),
) -> DrillResult:
    script = ROOT / "tools" / "drills" / script_name
    if system:
        argv = [sys.executable, str(script)]
    else:
        argv = [
            "uv",
            "run",
            "--no-project",
            "--python",
            python,
            *(f"--with={dependency}" for dependency in deps),
            "python",
            str(script),
        ]
    result = run_command(argv, env=base_env())
    checks: dict[str, object] = {"json_parse": False}
    for line in reversed(result.stdout.strip().splitlines()):
        try:
            candidate = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(candidate, dict):
            checks = candidate
            break
    invariants = {
        key: bool(value) for key, value in checks.items() if value is not None
    }
    passed = result.returncode == 0 and bool(invariants) and all(invariants.values())
    return DrillResult(
        name,
        passed,
        result.duration_ms,
        invariants,
        result.stderr.strip(),
        {"argv": " ".join(result.argv)},
    )


def hello() -> DrillResult:
    code = "import strelton; print(strelton.__version__)"
    result = run_command(interpreter_argv("3.13", code), env=base_env())
    exit_ok = result.returncode == 0
    version_ok = result.stdout.strip() == CORE_VERSION
    return DrillResult(
        "hello",
        exit_ok and version_ok,
        result.duration_ms,
        {"exit_zero": exit_ok, "version_ok": version_ok},
        result.stderr.strip(),
        {"argv": " ".join(result.argv)},
    )


def ingest_roundtrip() -> DrillResult:
    from ingest.simulator import IngestServer

    start = time.perf_counter()
    server = IngestServer().start()
    try:
        status, body = send_event(server.base_url, {"message": "hello", "value": 42})
        received = server.requests()
        accepted = status == 202
        recorded = len(received) == 1 and received[0]["payload"].get("message") == "hello"
        sequenced = bool(received) and received[0]["sequence"] == 1
        return DrillResult(
            "ingest-roundtrip",
            accepted and recorded and sequenced,
            (time.perf_counter() - start) * 1000.0,
            {"accepted": accepted, "recorded": recorded, "sequenced": sequenced},
            body,
            {"base_url": server.base_url},
        )
    finally:
        server.stop()


def ingest_fault_500() -> DrillResult:
    from ingest.simulator import IngestServer

    start = time.perf_counter()
    server = IngestServer(fault="status500").start()
    try:
        status, body = send_event(server.base_url, {"message": "fault"})
        received = server.requests()
        returned_500 = status == 500
        recorded = len(received) == 1
        return DrillResult(
            "ingest-fault-500",
            returned_500 and recorded,
            (time.perf_counter() - start) * 1000.0,
            {"returned_500": returned_500, "recorded": recorded},
            body,
            {"base_url": server.base_url},
        )
    finally:
        server.stop()


def safe_values() -> DrillResult:
    return _json_drill("safe-values", "safe_values_drill.py")


def stack_capture() -> DrillResult:
    return _json_drill("stack-capture", "stack_drill.py")


def exception_hooks() -> DrillResult:
    return _json_drill("exception-hooks", "hooks_drill.py")


def exception_groups() -> DrillResult:
    return _json_drill("exception-groups", "exception_groups_drill.py")


def scopes() -> DrillResult:
    return _json_drill("scopes", "scopes_drill.py")


def serverless() -> DrillResult:
    return _json_drill("serverless", "serverless_drill.py")


def jobs() -> DrillResult:
    return _json_drill("jobs", "jobs_drill.py")
def local_server() -> DrillResult:
    return _json_drill("local-server", "local_server_drill.py")


def process_model() -> DrillResult:
    return _json_drill("process-model", "process_drill.py")
def privacy_process() -> DrillResult:
    return _json_drill("privacy-process", "privacy_process_drill.py")


def reloader() -> DrillResult:
    return _json_drill("reloader", "reloader_drill.py")
def remote_config_wiring() -> DrillResult:
    return _json_drill("remote-config-wiring", "remote_config_wiring_drill.py", system=True)


def remote_config() -> DrillResult:
    return _json_drill("remote-config", "remote_config_drill.py")


def transport() -> DrillResult:
    return _json_drill("transport", "transport_drill.py")


def network_reliability() -> DrillResult:
    return _json_drill(
        "network-reliability", "network_reliability_drill.py"
    )


def connection() -> DrillResult:
    return _json_drill("connection", "connection_drill.py")


def config() -> DrillResult:
    return _json_drill("config", "config_drill.py")


def web() -> DrillResult:
    return _json_drill("web", "web_drill.py")


def facade() -> DrillResult:
    return _json_drill("facade", "facade_drill.py")
def feature_flags() -> DrillResult:
    return _json_drill("feature-flags", "feature_flags_drill.py")


def cli() -> DrillResult:
    return _json_drill("cli", "cli_drill.py")
def coldstart() -> DrillResult:
    return _json_drill("coldstart", "coldstart_drill.py")


def tracing() -> DrillResult:
    return _json_drill("tracing", "tracing_drill.py")


def redaction() -> DrillResult:
    return _json_drill("redaction", "redaction_drill.py")


def consent() -> DrillResult:
    return _json_drill("consent", "consent_drill.py")


def ed25519() -> DrillResult:
    return _json_drill("ed25519", "ed25519_drill.py")


def accounting() -> DrillResult:
    return _json_drill("accounting", "accounting_drill.py")


def hostagent() -> DrillResult:
    return _json_drill("hostagent", "hostagent_drill.py")


def breadcrumbs() -> DrillResult:
    return _json_drill("breadcrumbs", "breadcrumbs_drill.py")


def filters() -> DrillResult:
    return _json_drill("filters", "filters_drill.py")
def frameworks() -> DrillResult:
    return _json_drill("frameworks", "frameworks_drill.py", system=True)
def relay() -> DrillResult:
    return _json_drill("relay", "relay_drill.py", system=True)


def wizard_real() -> DrillResult:
    return _json_drill("wizard-real", "wizard_real_drill.py", system=True)


def wizard() -> DrillResult:
    return _json_drill("wizard", "wizard_drill.py")
def health() -> DrillResult:
    return _json_drill("health", "health_drill.py")
def impact() -> DrillResult:
    return _json_drill("impact", "impact_drill.py")
def logs() -> DrillResult:
    return _json_drill("logs", "logs_drill.py")
def loopwatch() -> DrillResult:
    return _json_drill("loopwatch", "loopwatch_drill.py")
def metrics() -> DrillResult:
    return _json_drill("metrics", "metrics_drill.py")
def memory() -> DrillResult:
    return _json_drill("memory", "memory_drill.py")
def sdk_parity() -> DrillResult:
    return _json_drill("sdk-parity", "sdk_parity_drill.py", system=True)


def sessions() -> DrillResult:
    return _json_drill("sessions", "sessions_drill.py")
def soak() -> DrillResult:
    return _json_drill("soak", "soak_drill.py")


def sdk_soak() -> DrillResult:
    return _json_drill("sdk-soak", "sdk_soak_drill.py")
def contract() -> DrillResult:
    return _json_drill("contract", "contract_drill.py", system=True)


def crashfiles() -> DrillResult:
    return _json_drill("crashfiles", "crashfiles_drill.py")
def db() -> DrillResult:
    return _json_drill("db", "db_drill.py")
def dependency_audit() -> DrillResult:
    return _json_drill("dependency-audit", "dependency_audit_drill.py")
def diskqueue() -> DrillResult:
    return _json_drill("diskqueue", "diskqueue_drill.py")
def doctor_manifest() -> DrillResult:
    return _json_drill("doctor-manifest", "doctor_manifest_drill.py")
def n_plus_one() -> DrillResult:
    return _json_drill("n-plus-one", "n_plus_one_drill.py")
def otel_bridge() -> DrillResult:
    return _json_drill(
        "otel-bridge",
        "otel_bridge_drill.py",
        deps=("opentelemetry-sdk",),
    )
def pools() -> DrillResult:
    return _json_drill("pools", "pools_drill.py")
def perf() -> DrillResult:
    return _json_drill("perf", "perf_drill.py")
def explain_inventory() -> DrillResult:
    return _json_drill("explain-inventory", "explain_inventory_drill.py")
def concurrency() -> DrillResult:
    return _json_drill("concurrency", "concurrency_drill.py")


def concurrency_free_threaded() -> DrillResult:
    return _json_drill(
        "concurrency-free-threaded",
        "concurrency_drill.py",
        python="3.13t",
    )
def vectors() -> DrillResult:
    return _json_drill("vectors", "vectors_drill.py")


def queues() -> DrillResult:
    return _json_drill("queues", "queues_drill.py")
def schedulers() -> DrillResult:
    return _json_drill(
        "schedulers",
        "schedulers_drill.py",
        deps=("apscheduler", "schedule", "celery", "django"),
    )
def source_context() -> DrillResult:
    return _json_drill("source-context", "source_context_drill.py")


def framework_integrations() -> DrillResult:
    return _json_drill(
        "framework-integrations",
        "framework_integrations_drill.py",
        deps=("django", "flask", "fastapi", "starlette", "httpx"),
    )


def celery() -> DrillResult:
    return _json_drill("celery", "celery_drill.py", deps=("celery",))


def launchers() -> DrillResult:
    return _json_drill(
        "launchers",
        "launchers_drill.py",
        python="3.12",
        deps=("gunicorn", "uvicorn", "hypercorn", "daphne", "uwsgi"),
    )


def performance_loop() -> DrillResult:
    return _json_drill("performance-loop", "performance_loop_drill.py")


def tail_sampling() -> DrillResult:
    return _json_drill("tail-sampling", "tail_sampling_drill.py")


def graphql() -> DrillResult:
    return _json_drill("graphql", "graphql_drill.py")


def grpc() -> DrillResult:
    return _json_drill("grpc", "grpc_drill.py")


def ai() -> DrillResult:
    return _json_drill("ai", "ai_drill.py")


def security_signals() -> DrillResult:
    return _json_drill("security-signals", "security_signals_drill.py")


def orchestration() -> DrillResult:
    return _json_drill("orchestration", "orchestration_drill.py")


def db_advisor() -> DrillResult:
    return _json_drill("db-advisor", "db_advisor_drill.py")


def concurrency_advisor() -> DrillResult:
    return _json_drill("concurrency-advisor", "concurrency_advisor_drill.py")


def verification() -> DrillResult:
    return _json_drill("verification", "verification_drill.py")


def profiling() -> DrillResult:
    return _json_drill("profiling", "profiling_drill.py")


def mcp() -> DrillResult:
    return _json_drill("mcp", "mcp_drill.py")


def azure_functions() -> DrillResult:
    return _json_drill("azure-functions", "azure_functions_drill.py")


def data_apps() -> DrillResult:
    return _json_drill("data-apps", "data_apps_drill.py")


def replay() -> DrillResult:
    return _json_drill("replay", "replay_drill.py")


def ai_agents() -> DrillResult:
    return _json_drill("ai-agents", "ai_agents_drill.py")

def attachments() -> DrillResult:
    return _json_drill("attachments", "attachments_drill.py")


def streaming() -> DrillResult:
    return _json_drill("streaming", "streaming_drill.py")


def print_capture() -> DrillResult:
    return _json_drill("print-capture", "print_capture_drill.py")


def slo() -> DrillResult:
    return _json_drill("slo", "slo_drill.py")


def worker_health() -> DrillResult:
    return _json_drill("worker-health", "worker_health_drill.py")


def disk_usage() -> DrillResult:
    return _json_drill("disk-usage", "disk_usage_drill.py")


def health_alarms() -> DrillResult:
    return _json_drill("health-alarms", "health_alarms_drill.py")


def ai_budgets() -> DrillResult:
    return _json_drill("ai-budgets", "ai_budgets_drill.py")


def deployment() -> DrillResult:
    return _json_drill("deployment", "deployment_drill.py")


def timers() -> DrillResult:
    return _json_drill("timers", "timers_drill.py")


def gpu_health() -> DrillResult:
    return _json_drill("gpu-health", "gpu_health_drill.py")


def model_serving() -> DrillResult:
    return _json_drill("model-serving", "model_serving_drill.py")


def kube_health() -> DrillResult:
    return _json_drill("kube-health", "kube_health_drill.py")


def notifications() -> DrillResult:
    return _json_drill("notifications", "notifications_drill.py")


def batch() -> DrillResult:
    return _json_drill("batch", "batch_drill.py")


def notebooks() -> DrillResult:
    return _json_drill("notebooks", "notebooks_drill.py")


def gpu_soft() -> DrillResult:
    return _json_drill("gpu-soft", "gpu_soft_drill.py", system=True)


def os_spawn() -> DrillResult:
    return _json_drill("os-spawn", "os_spawn_drill.py")


def continuous_profile() -> DrillResult:
    return _json_drill("continuous-profile", "continuous_profile_drill.py")


def playbooks() -> DrillResult:
    return _json_drill("playbooks", "playbooks_drill.py")


def endpoint_cost() -> DrillResult:
    return _json_drill("endpoint-cost", "endpoint_cost_drill.py")


def ai_signals() -> DrillResult:
    return _json_drill("ai-signals", "ai_signals_drill.py")


def vector_stores() -> DrillResult:
    return _json_drill("vector-stores", "vector_stores_drill.py")


def ml_runtime() -> DrillResult:
    return _json_drill("ml-runtime", "ml_runtime_drill.py")


def supply_chain() -> DrillResult:
    return _json_drill("supply-chain", "supply_chain_drill.py")


def data_jobs() -> DrillResult:
    return _json_drill("data-jobs", "data_jobs_drill.py")


def training_runs() -> DrillResult:
    return _json_drill("training-runs", "training_runs_drill.py")


def data_loading() -> DrillResult:
    return _json_drill("data-loading", "data_loading_drill.py")


def threat_signals() -> DrillResult:
    return _json_drill("threat-signals", "threat_signals_drill.py")


def gui_frameworks() -> DrillResult:
    return _json_drill("gui-frameworks", "gui_frameworks_drill.py")


def remote_profile() -> DrillResult:
    return _json_drill("remote-profile", "remote_profile_drill.py")


def ml_jobs() -> DrillResult:
    return _json_drill("ml-jobs", "ml_jobs_drill.py")


def constrained_runtime() -> DrillResult:
    return _json_drill("constrained-runtime", "constrained_runtime_drill.py")


def release_gate() -> DrillResult:
    return _json_drill("release-gate", "release_gate_drill.py")


def release_pack() -> DrillResult:
    return _json_drill("release-pack", "release_pack_drill.py")


def py39_compat() -> DrillResult:
    return _json_drill("py39-compat", "py39_compat_drill.py")


def reference() -> DrillResult:
    return _json_drill("reference", "reference_drill.py")


def edge_catalog() -> DrillResult:
    return _json_drill("edge-catalog", "edge_catalog_drill.py")


def edge_runtime() -> DrillResult:
    return _json_drill("edge-runtime", "edge_runtime_drill.py")


def scorecard() -> DrillResult:
    return _json_drill("scorecard", "scorecard_drill.py")

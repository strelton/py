from __future__ import annotations

import importlib.util
import sys
import threading
from dataclasses import dataclass
from typing import Any

_STATES = frozenset({"DETECTED", "INSTRUMENTED", "VERIFIED", "FAILED"})
_STATE_LOCK = threading.Lock()
_STATE: dict[str, str] = {}
_REASON: dict[str, str] = {}


def mark_integration(name: str, state: str, reason: str = "") -> None:
    """Record what actually happened to an integration.

    Importing a library only means DETECTED. A state of INSTRUMENTED means the
    SDK attached hooks; VERIFIED means a real event passed through them.
    """
    normalized = str(state).upper()
    if normalized not in _STATES:
        raise ValueError(f"unknown integration state: {state}")
    with _STATE_LOCK:
        current = _STATE.get(name)
        if current == "VERIFIED" and normalized != "FAILED":
            return
        _STATE[name] = normalized
        if reason:
            _REASON[name] = reason
        else:
            _REASON.pop(name, None)


@dataclass(frozen=True)
class Integration:
    name: str
    category: str
    module: str
    extra: str = ""
    auto: bool = False


INTEGRATIONS = (
    Integration("django", "web", "django", "django", True),
    Integration("flask", "web", "flask", "flask", True),
    Integration("fastapi", "web", "fastapi", "fastapi", True),
    Integration("starlette", "web", "starlette", "starlette", True),
    Integration("litestar", "web", "litestar", "litestar", True),
    Integration("falcon", "web", "falcon", "falcon", True),
    Integration("pyramid", "web", "pyramid", "pyramid", True),
    Integration("quart", "web", "quart", "quart", True),
    Integration("bottle", "web", "bottle", "bottle", True),
    Integration("cherrypy", "web", "cherrypy", "cherrypy", True),
    Integration("hug", "web", "hug", "", True),
    Integration("blacksheep", "web", "blacksheep", "blacksheep", True),
    Integration("robyn", "web", "robyn", "robyn", True),
    Integration("reflex", "web", "reflex", "reflex", True),
    Integration("aiohttp", "web", "aiohttp", "aiohttp", True),
    Integration("sanic", "web", "sanic", "sanic", True),
    Integration("tornado", "web", "tornado", "tornado", True),
    Integration("requests", "http", "requests", "requests", True),
    Integration("httpx", "http", "httpx", "httpx", True),
    Integration("urllib3", "http", "urllib3", "urllib3", True),
    Integration("httpcore", "http", "httpcore", "httpcore", False),
    Integration("curl_cffi", "http", "curl_cffi", "curl-cffi", False),
    Integration("niquests", "http", "niquests", "niquests", False),
    Integration("sqlalchemy", "database", "sqlalchemy", "sqlalchemy", False),
    Integration("redis", "database", "redis", "redis", False),
    Integration("pymongo", "database", "pymongo", "pymongo", False),
    Integration("asyncpg", "database", "asyncpg", "asyncpg", False),
    Integration("psycopg", "database", "psycopg", "psycopg", False),
    Integration("pymysql", "database", "pymysql", "pymysql", False),
    Integration("duckdb", "database", "duckdb", "duckdb", False),
    Integration("elasticsearch", "database", "elasticsearch", "elasticsearch", False),
    Integration("opensearch", "database", "opensearchpy", "opensearch", False),
    Integration("cassandra", "database", "cassandra", "cassandra", False),
    Integration("neo4j", "database", "neo4j", "neo4j", False),
    Integration("couchbase", "database", "couchbase", "couchbase", False),
    Integration("clickhouse", "database", "clickhouse_connect", "clickhouse", False),
    Integration("snowflake", "database", "snowflake.connector", "snowflake", False),
    Integration("oracle", "database", "oracledb", "oracle", False),
    Integration("mysql", "database", "mysql.connector", "mysql", False),
    Integration("mariadb", "database", "mariadb", "mariadb", False),
    Integration("celery", "queue", "celery", "celery", False),
    Integration("rq", "queue", "rq", "rq", False),
    Integration("dramatiq", "queue", "dramatiq", "dramatiq", False),
    Integration("huey", "queue", "huey", "huey", False),
    Integration("arq", "queue", "arq", "arq", False),
    Integration("apscheduler", "queue", "apscheduler", "apscheduler", False),
    Integration("kafka", "queue", "kafka", "kafka", False),
    Integration("pika", "queue", "pika", "pika", False),
    Integration("aio_pika", "queue", "aio_pika", "aio-pika", False),
    Integration("nats", "queue", "nats", "nats", True),
    Integration("prefect", "queue", "prefect", "prefect", True),
    Integration("dagster", "queue", "dagster", "dagster", True),
    Integration("airflow", "queue", "airflow", "airflow", True),
    Integration("luigi", "queue", "luigi", "luigi", False),
    Integration("temporalio", "queue", "temporalio", "temporal", True),
    Integration("dask", "queue", "dask", "dask", False),
    Integration("ray", "queue", "ray", "ray", False),
    Integration("beam", "queue", "apache_beam", "beam", False),
    Integration("taskiq", "queue", "taskiq", "taskiq", False),
    Integration("procrastinate", "queue", "procrastinate", "procrastinate", False),
    Integration("pulsar", "queue", "pulsar", "pulsar", False),
    Integration("boto3", "cloud", "boto3", "cloud", True),
    Integration("google_pubsub", "cloud", "google.cloud.pubsub_v1", "pubsub", True),
    Integration("azure_servicebus", "cloud", "azure.servicebus", "servicebus", True),
    Integration("azure_cosmos", "cloud", "azure.cosmos", "cloud", False),
    Integration("modal", "cloud", "modal", "cloud", False),
    Integration("huggingface_hub", "cloud", "huggingface_hub", "cloud", False),
    Integration("replicate", "cloud", "replicate", "cloud", False),
    Integration("openai", "ai", "openai", "openai", False),
    Integration("anthropic", "ai", "anthropic", "anthropic", False),
    Integration("google_generativeai", "ai", "google.generativeai", "gemini", False),
    Integration("mistralai", "ai", "mistralai", "mistral", False),
    Integration("cohere", "ai", "cohere", "cohere", False),
    Integration("groq", "ai", "groq", "groq", False),
    Integration("together", "ai", "together", "together", False),
    Integration("fireworks", "ai", "fireworks", "fireworks", False),
    Integration("ollama", "ai", "ollama", "ollama", False),
    Integration("vllm", "ai", "vllm", "vllm", False),
    Integration("litellm", "ai", "litellm", "litellm", False),
    Integration("langchain", "ai", "langchain", "langchain", True),
    Integration("langgraph", "ai", "langgraph", "langgraph", True),
    Integration("llama_index", "ai", "llama_index", "llamaindex", True),
    Integration("haystack", "ai", "haystack", "haystack", False),
    Integration("dspy", "ai", "dspy", "dspy", False),
    Integration("crewai", "ai", "crewai", "crewai", True),
    Integration("autogen", "ai", "autogen_agentchat", "autogen", True),
    Integration("pydantic_ai", "ai", "pydantic_ai", "pydantic-ai", True),
    Integration("semantic_kernel", "ai", "semantic_kernel", "semantic-kernel", True),
    Integration("agno", "ai", "agno", "agno", True),
    Integration("openai_agents", "ai", "agents", "openai-agents", True),
    Integration("qdrant", "vector", "qdrant_client", "vector", True),
    Integration("weaviate", "vector", "weaviate", "vector", True),
    Integration("chromadb", "vector", "chromadb", "vector", True),
    Integration("pymilvus", "vector", "pymilvus", "vector", True),
    Integration("pinecone", "vector", "pinecone", "vector", True),
    Integration("faiss", "vector", "faiss", "vector", False),
    Integration("opentelemetry", "infra", "opentelemetry", "opentelemetry", False),
    Integration("prometheus_client", "infra", "prometheus_client", "infra", False),
    Integration("datadog", "infra", "datadog", "infra", False),
    Integration("newrelic", "infra", "newrelic", "infra", False),
    Integration("statsd", "infra", "statsd", "infra", False),
    Integration("influxdb_client", "infra", "influxdb_client", "infra", False),
    Integration("kubernetes", "infra", "kubernetes", "infra", True),
    Integration("docker", "infra", "docker", "infra", False),
    Integration("psutil", "infra", "psutil", "infra", False),
    Integration("slack_sdk", "notifications", "slack_sdk", "notifications", False),
    Integration("discord_webhook", "notifications", "discord_webhook", "notifications", False),
    Integration("pagerduty", "notifications", "pagerduty", "notifications", False),
    Integration("jira", "notifications", "jira", "notifications", False),
    Integration("github", "notifications", "github", "notifications", False),
    Integration("gitlab", "notifications", "gitlab", "notifications", False),
    Integration("pyinstrument", "profiling", "pyinstrument", "profiling", False),
    Integration("memory_profiler", "profiling", "memory_profiler", "profiling", False),
    Integration("yappi", "profiling", "yappi", "profiling", False),
)


def _available(module: str) -> bool:
    try:
        return importlib.util.find_spec(module) is not None
    except (ImportError, AttributeError, ValueError):
        return False


def integration_status(name: str) -> dict[str, Any]:
    for integration in INTEGRATIONS:
        if integration.name == name:
            return _status(integration)
    return {"name": name, "known": False, "installed": False, "loaded": False}


def integration_health() -> dict[str, Any]:
    rows = [_status(integration) for integration in INTEGRATIONS]
    installed = [row["name"] for row in rows if row["installed"]]
    loaded = [row["name"] for row in rows if row["loaded"]]
    missing = [row["name"] for row in rows if not row["installed"]]
    return {
        "total": len(rows),
        "installed": installed,
        "loaded": loaded,
        "missing": missing,
        "auto": [row["name"] for row in rows if row["auto"]],
        "instrumented": [
            row["name"] for row in rows if row["state"] == "INSTRUMENTED"
        ],
        "verified": [row["name"] for row in rows if row["state"] == "VERIFIED"],
        "failed": [
            row["name"] for row in rows if row["state"] == "FAILED"
        ],
        "rows": rows,
    }


def detect_active_integrations() -> list[str]:
    """Return integrations with attached hooks, never merely imported modules."""
    return [
        integration.name
        for integration in INTEGRATIONS
        if _state(integration) in {"INSTRUMENTED", "VERIFIED"}
    ]


def missing_extras() -> list[str]:
    extras = []
    for integration in INTEGRATIONS:
        if integration.extra and not _available(integration.module):
            extras.append(integration.extra)
    return sorted(set(extras))


def _status(integration: Integration) -> dict[str, Any]:
    installed = _available(integration.module)
    state = _state(integration)
    return {
        "name": integration.name,
        "category": integration.category,
        "module": integration.module,
        "extra": integration.extra,
        "auto": integration.auto,
        "known": True,
        "installed": installed,
        "loaded": _loaded(integration),
        "state": state,
        "instrumented": state in {"INSTRUMENTED", "VERIFIED"},
        "verified": state == "VERIFIED",
        "reason": _reason(integration.name),
    }


def _state(integration: Integration) -> str:
    with _STATE_LOCK:
        recorded = _STATE.get(integration.name)
    if recorded is not None:
        return recorded
    return "DETECTED" if _available(integration.module) else "NOT_DETECTED"


def _reason(name: str) -> str:
    with _STATE_LOCK:
        return _REASON.get(name, "")


def _loaded(integration: Integration) -> bool:
    module = integration.module
    return any(
        name == module or name.startswith(f"{module}.")
        for name in sys.modules
    )


__all__ = [
    "INTEGRATIONS",
    "Integration",
    "detect_active_integrations",
    "integration_health",
    "integration_status",
    "mark_integration",
    "missing_extras",
]

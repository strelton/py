import datetime
import os
from collections.abc import Mapping
from typing import Any, Optional

from strelton import __version__

from .config import Config

_CAPABILITIES: tuple[dict[str, Any], ...] = (
    {
        "name": "errors",
        "default": True,
        "collects": "exception type, message, stack, tags and breadcrumbs",
        "never_collects": "locals and source lines unless explicitly enabled",
    },
    {
        "name": "logs",
        "default": True,
        "collects": "explicit log messages, levels, templates and attributes",
        "never_collects": "unhandled stdlib log records unless the handler is installed",
    },
    {
        "name": "metrics",
        "default": True,
        "collects": "metric names, types, values and allowlisted tags",
        "never_collects": "high-cardinality tag values beyond the guard",
    },
    {
        "name": "tracing",
        "default": False,
        "collects": "spans, trace identifiers, operations, durations and attributes",
        "never_collects": "request or response bodies",
    },
    {
        "name": "sessions",
        "default": True,
        "collects": "session name, outcome, duration and crash-free markers",
        "never_collects": "user identifiers unless configured in scope",
    },
    {
        "name": "jobs",
        "default": True,
        "collects": "check-in identifiers, status, schedule and duration",
        "never_collects": "job payloads",
    },
    {
        "name": "crash_files",
        "default": False,
        "collects": "faulthandler dumps, watchdog dumps and exit classification",
        "never_collects": "heap contents or process memory",
    },
    {
        "name": "database",
        "default": False,
        "collects": "sanitised SQL, operation names, durations and row counts",
        "never_collects": "SQL literals, bound parameter values or credentials",
    },
    {
        "name": "queues",
        "default": False,
        "collects": "queue publish and consume spans, destinations and message identifiers",
        "never_collects": "message payloads",
    },
    {
        "name": "source_context",
        "default": False,
        "collects": "bounded and redacted source lines when explicitly enabled",
        "never_collects": "source lines by default",
    },
    {
        "name": "locals",
        "default": False,
        "collects": "allowlisted local variables, sanitised and redacted",
        "never_collects": "local variables by default or any non-allowlisted name",
    },
    {
        "name": "profiling",
        "default": False,
        "collects": "sampled stack profiles and frame counts",
        "never_collects": "locals or source lines",
    },
    {
        "name": "performance",
        "default": False,
        "collects": "span timing summaries and slow-operation findings",
        "never_collects": "request payloads",
    },
    {
        "name": "serverless",
        "default": False,
        "collects": "invocation timing, cold-start markers and flush outcomes",
        "never_collects": "event payloads",
    },
    {
        "name": "health",
        "default": True,
        "collects": "interpreter, memory, descriptor, cgroup and event-loop facts",
        "never_collects": "environment variable values",
    },
)


def data_manifest(
    config: Optional[Config] = None,
    env: Optional[Mapping[str, str]] = None,
) -> dict[str, Any]:
    active = config or Config.from_environment(env or os.environ)
    enabled = {
        "tracing": active.tracing_enabled,
        "profiling": active.profiling,
        "performance": active.perf != "off",
    }
    capabilities = []
    for capability in _CAPABILITIES:
        item = dict(capability)
        item["enabled"] = enabled.get(item["name"], item["default"])
        capabilities.append(item)
    return {
        "sdk": "strelton-python",
        "version": __version__,
        "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "environment": active.environment,
        "release": active.release,
        "capabilities": capabilities,
        "privacy": {
            "locals_default": False,
            "locals_allowlist": [],
            "source_context_default": False,
            "source_bundles": "explicit CLI opt-in; tenant-secret class",
        },
    }


__all__ = ["data_manifest"]

from __future__ import annotations

import math
import os
import sys
import time
from collections.abc import Callable, Iterable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any, Optional

from strelton.observability.tracing import start_span

_PLATFORMS = (
    ("vllm", ("VLLM_PORT", "VLLM_USE_V1", "VLLM_RAY_PORT"), ("vllm",)),
    (
        "triton",
        ("TRITON_MODEL", "TRITON_SERVER_URL", "TRITONSERVER_HTTP_PORT"),
        ("tritonclient", "tritonserver"),
    ),
    (
        "torchserve",
        ("TS_CONFIG_FILE", "TORCHSERVE_HTTP_PORT", "TORCHSERVE_MANAGEMENT_PORT"),
        ("torchserve",),
    ),
    ("bentoml", ("BENTOML_PORT", "BENTOML_SERVICE"), ("bentoml",)),
    (
        "ray-serve",
        ("RAY_SERVE_HTTP_PORT", "RAY_SERVE_CONTROLLER"),
        ("ray.serve",),
    ),
    ("hf-tgi", ("TGI_PORT", "TEXT_GENERATION_INFERENCE_PORT"), ("text_generation",)),
)


@dataclass(frozen=True)
class ModelServing:
    name: str
    runtime: str
    detected_by: str
    metadata: dict[str, str] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "runtime": self.runtime,
            "detected_by": self.detected_by,
            "metadata": dict(self.metadata),
        }


@dataclass(frozen=True)
class ModelServingHealth:
    platform: str
    queue_depth: Optional[int] = None
    batch_size: Optional[float] = None
    tokens_per_second: Optional[float] = None
    time_to_first_token_ms: Optional[float] = None
    gpu_memory_bytes: Optional[int] = None
    requests_total: Optional[int] = None
    errors_total: Optional[int] = None
    metadata: dict[str, str] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "platform": self.platform,
            "queue_depth": self.queue_depth,
            "batch_size": self.batch_size,
            "tokens_per_second": self.tokens_per_second,
            "time_to_first_token_ms": self.time_to_first_token_ms,
            "gpu_memory_bytes": self.gpu_memory_bytes,
            "requests_total": self.requests_total,
            "errors_total": self.errors_total,
            "metadata": dict(self.metadata),
        }


@dataclass
class ServingCall:
    platform: str
    name: str
    started: float
    status: str = "ok"
    metrics: dict[str, Any] = field(default_factory=dict)

    def set(self, key: str, value: Any) -> None:
        self.metrics[str(key)] = value

    def fail(self) -> None:
        self.status = "error"


def detect_model_serving(
    env: Optional[Mapping[str, str]] = None,
    modules: Optional[Iterable[str]] = None,
) -> ModelServing:
    values = dict(os.environ if env is None else env)
    loaded = tuple(sys.modules if modules is None else modules)
    for name, env_keys, module_names in _PLATFORMS:
        matched_env = tuple(key for key in env_keys if key in values)
        if matched_env:
            return ModelServing(
                name,
                name,
                "environment",
                {"env_keys": ",".join(matched_env)},
            )
        matched_module = next(
            (item for item in module_names if _module_loaded(item, loaded)),
            "",
        )
        if matched_module:
            return ModelServing(
                name,
                name,
                "module",
                {"module": matched_module},
            )
    return ModelServing("unknown", "unknown", "none")


def collect_model_serving_health(
    metrics: Optional[Mapping[str, Any]] = None,
    *,
    platform: Optional[str] = None,
    env: Optional[Mapping[str, str]] = None,
    modules: Optional[Iterable[str]] = None,
) -> ModelServingHealth:
    serving = detect_model_serving(env, modules)
    values = dict(metrics or {})
    return ModelServingHealth(
        platform=str(platform or serving.name),
        queue_depth=_integer(values.get("queue_depth")),
        batch_size=_number(values.get("batch_size")),
        tokens_per_second=_number(values.get("tokens_per_second")),
        time_to_first_token_ms=_number(values.get("time_to_first_token_ms")),
        gpu_memory_bytes=_integer(values.get("gpu_memory_bytes")),
        requests_total=_integer(values.get("requests_total")),
        errors_total=_integer(values.get("errors_total")),
        metadata=_metadata(values.get("metadata")),
    )


def model_serving_event(
    health: Optional[ModelServingHealth] = None,
    *,
    handler: Optional[Callable[[dict[str, Any]], Any]] = None,
    metrics: Optional[Mapping[str, Any]] = None,
    platform: Optional[str] = None,
    env: Optional[Mapping[str, str]] = None,
    modules: Optional[Iterable[str]] = None,
) -> dict[str, Any]:
    current = (
        collect_model_serving_health(
            metrics,
            platform=platform,
            env=env,
            modules=modules,
        )
        if health is None
        else health
    )
    event = {"type": "model_serving_health", **current.as_dict()}
    if handler is not None:
        handler(event)
    return event


@contextmanager
def instrument_model_serving(
    name: str = "",
    *,
    platform: Optional[str] = None,
    handler: Optional[Callable[[dict[str, Any]], Any]] = None,
    env: Optional[Mapping[str, str]] = None,
    modules: Optional[Iterable[str]] = None,
) -> Iterator[ServingCall]:
    serving = detect_model_serving(env, modules)
    selected = str(platform or serving.name)
    call = ServingCall(selected, str(name), time.perf_counter())
    span = start_span(f"model serving {name or selected}", op="ai.serving")
    try:
        with span:
            try:
                yield call
            except BaseException:
                call.status = "error"
                raise
            span.set_attribute("ai.serving.platform", selected)
            span.set_attribute("ai.serving.name", call.name)
            if call.status == "error":
                span.set_status("error")
    finally:
        event = {
            "type": "model_serving",
            "platform": selected,
            "name": call.name,
            "status": call.status,
            "duration_ms": round((time.perf_counter() - call.started) * 1000.0, 3),
            "metrics": dict(call.metrics),
        }
        if handler is not None:
            handler(event)


def _module_loaded(name: str, loaded: tuple[str, ...]) -> bool:
    return any(item == name or item.startswith(name + ".") for item in loaded)


def _integer(value: Any) -> Optional[int]:
    if isinstance(value, bool):
        return None
    try:
        number = int(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if number >= 0 else None


def _number(value: Any) -> Optional[float]:
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if not math.isfinite(number) or number < 0:
        return None
    return number


def _metadata(value: Any) -> dict[str, str]:
    if not isinstance(value, Mapping):
        return {}
    result: dict[str, str] = {}
    for key, item in value.items():
        if not isinstance(key, str) or not isinstance(item, (str, int, float)):
            continue
        result[key[:64]] = str(item)[:200]
        if len(result) >= 16:
            break
    return result


__all__ = [
    "ModelServing",
    "ModelServingHealth",
    "ServingCall",
    "collect_model_serving_health",
    "detect_model_serving",
    "instrument_model_serving",
    "model_serving_event",
]

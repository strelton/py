from __future__ import annotations

import importlib
import math
from collections.abc import Callable, Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass
from typing import Any, Optional

DeviceProvider = Callable[[], Sequence[Mapping[str, Any]]]

_THROTTLE_REASONS = (
    (0x1, "gpu_idle"),
    (0x2, "applications_clocks_setting"),
    (0x4, "sw_power_cap"),
    (0x8, "hw_slowdown"),
    (0x10, "sync_boost"),
    (0x20, "sw_thermal_slowdown"),
    (0x40, "hw_thermal_slowdown"),
    (0x80, "hw_power_brake_slowdown"),
    (0x100, "display_clock_setting"),
)


@dataclass(frozen=True)
class GpuHealth:
    index: int
    name: str = "unknown"
    utilization_percent: Optional[float] = None
    memory_used_bytes: Optional[int] = None
    memory_total_bytes: Optional[int] = None
    temperature_c: Optional[float] = None
    power_watts: Optional[float] = None
    ecc_errors: Optional[int] = None
    throttle_reasons: tuple[str, ...] = ()
    processes: tuple[dict[str, Any], ...] = ()

    def as_dict(self) -> dict[str, Any]:
        return {
            "index": self.index,
            "name": self.name,
            "utilization_percent": self.utilization_percent,
            "memory_used_bytes": self.memory_used_bytes,
            "memory_total_bytes": self.memory_total_bytes,
            "temperature_c": self.temperature_c,
            "power_watts": self.power_watts,
            "ecc_errors": self.ecc_errors,
            "throttle_reasons": list(self.throttle_reasons),
            "processes": [dict(item) for item in self.processes],
        }


def collect_gpu_health(
    provider: Optional[DeviceProvider] = None,
) -> tuple[GpuHealth, ...]:
    raw = _nvml_devices() if provider is None else provider()
    devices: list[GpuHealth] = []
    for index, item in enumerate(raw):
        if isinstance(item, Mapping):
            devices.append(_device(index, item))
    return tuple(devices)


def gpu_health_event(
    devices: Optional[Sequence[GpuHealth]] = None,
    *,
    provider: Optional[DeviceProvider] = None,
    handler: Optional[Callable[[dict[str, Any]], Any]] = None,
) -> dict[str, Any]:
    current = collect_gpu_health(provider) if devices is None else tuple(devices)
    event = {
        "type": "gpu_health",
        "count": len(current),
        "devices": [device.as_dict() for device in current],
    }
    if handler is not None:
        handler(event)
    return event


def _device(index: int, item: Mapping[str, Any]) -> GpuHealth:
    return GpuHealth(
        index=index,
        name=_text(item.get("name"), 120) or "unknown",
        utilization_percent=_number(item.get("utilization_percent"), 100.0),
        memory_used_bytes=_integer(item.get("memory_used_bytes")),
        memory_total_bytes=_integer(item.get("memory_total_bytes")),
        temperature_c=_number(item.get("temperature_c"), 200.0),
        power_watts=_number(item.get("power_watts"), 2000.0),
        ecc_errors=_integer(item.get("ecc_errors")),
        throttle_reasons=_reasons(item.get("throttle_reasons")),
        processes=_processes(item.get("processes")),
    )


def _nvml_devices() -> tuple[dict[str, Any], ...]:
    try:
        pynvml = importlib.import_module("pynvml")
    except Exception:
        return ()
    try:
        pynvml.nvmlInit()
        count = int(pynvml.nvmlDeviceGetCount())
        devices: list[dict[str, Any]] = []
        for index in range(max(0, count)):
            handle = pynvml.nvmlDeviceGetHandleByIndex(index)
            devices.append(_nvml_device(pynvml, handle, index))
        return tuple(devices)
    except Exception:
        return ()
    finally:
        with suppress(Exception):
            pynvml.nvmlShutdown()


def _nvml_device(pynvml: Any, handle: Any, index: int) -> dict[str, Any]:
    utilization = _value(lambda: pynvml.nvmlDeviceGetUtilizationRates(handle))
    memory = _value(lambda: pynvml.nvmlDeviceGetMemoryInfo(handle))
    power = _value(lambda: pynvml.nvmlDeviceGetPowerUsage(handle))
    flags = _value(
        lambda: pynvml.nvmlDeviceGetCurrentClocksThrottleReasons(handle),
        0,
    )
    return {
        "index": index,
        "name": _value(lambda: pynvml.nvmlDeviceGetName(handle), "unknown"),
        "utilization_percent": getattr(utilization, "gpu", None),
        "memory_used_bytes": getattr(memory, "used", None),
        "memory_total_bytes": getattr(memory, "total", None),
        "temperature_c": _value(
            lambda: pynvml.nvmlDeviceGetTemperature(
                handle,
                pynvml.NVML_TEMPERATURE_GPU,
            )
        ),
        "power_watts": None if power is None else float(power) / 1000.0,
        "ecc_errors": _nvml_ecc(pynvml, handle),
        "throttle_reasons": _nvml_throttle(flags),
        "processes": _nvml_processes(pynvml, handle),
    }


def _nvml_ecc(pynvml: Any, handle: Any) -> Optional[int]:
    corrected = _value(
        lambda: pynvml.nvmlDeviceGetTotalEccErrors(
            handle,
            pynvml.NVML_MEMORY_ERROR_TYPE_CORRECTED,
            pynvml.NVML_VOLATILE_ECC,
        )
    )
    uncorrected = _value(
        lambda: pynvml.nvmlDeviceGetTotalEccErrors(
            handle,
            pynvml.NVML_MEMORY_ERROR_TYPE_UNCORRECTED,
            pynvml.NVML_VOLATILE_ECC,
        )
    )
    if corrected is None and uncorrected is None:
        return None
    return int(corrected or 0) + int(uncorrected or 0)


def _nvml_throttle(flags: Any) -> tuple[str, ...]:
    try:
        value = int(flags or 0)
    except (TypeError, ValueError, OverflowError):
        return ()
    return tuple(name for bit, name in _THROTTLE_REASONS if value & bit)


def _nvml_processes(pynvml: Any, handle: Any) -> tuple[dict[str, Any], ...]:
    items: list[dict[str, Any]] = []
    for name in (
        "nvmlDeviceGetComputeRunningProcesses",
        "nvmlDeviceGetGraphicsRunningProcesses",
    ):
        getter = getattr(pynvml, name, None)
        if getter is None:
            continue
        for process in _call(getter, handle) or ():
            pid = _integer(getattr(process, "pid", None))
            if pid is None:
                continue
            items.append(
                {
                    "pid": pid,
                    "memory_bytes": _integer(
                        getattr(process, "usedGpuMemory", None)
                    ),
                }
            )
            if len(items) >= 32:
                return tuple(items)
    return tuple(items)


def _value(getter: Callable[[], Any], default: Any = None) -> Any:
    try:
        return getter()
    except Exception:
        return default


def _call(getter: Callable[..., Any], *args: Any) -> Any:
    try:
        return getter(*args)
    except Exception:
        return None


def _text(value: Any, limit: int) -> str:
    if not isinstance(value, str):
        return ""
    return value[:limit]


def _integer(value: Any) -> Optional[int]:
    if isinstance(value, bool):
        return None
    try:
        number = int(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if number >= 0 else None


def _number(value: Any, maximum: float) -> Optional[float]:
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if not math.isfinite(number) or number < 0 or number > maximum:
        return None
    return number


def _reasons(value: Any) -> tuple[str, ...]:
    if isinstance(value, str):
        raw: Sequence[Any] = value.split(",")
    elif isinstance(value, Sequence):
        raw = value
    else:
        return ()
    result: list[str] = []
    for item in raw[:16]:
        text = _text(item, 64).strip()
        if text:
            result.append(text)
    return tuple(result)


def _processes(value: Any) -> tuple[dict[str, Any], ...]:
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes)):
        return ()
    result: list[dict[str, Any]] = []
    for item in value[:32]:
        if not isinstance(item, Mapping):
            continue
        pid = _integer(item.get("pid"))
        if pid is None:
            continue
        result.append(
            {
                "pid": pid,
                "memory_bytes": _integer(item.get("memory_bytes")),
            }
        )
    return tuple(result)


__all__ = [
    "DeviceProvider",
    "GpuHealth",
    "collect_gpu_health",
    "gpu_health_event",
]

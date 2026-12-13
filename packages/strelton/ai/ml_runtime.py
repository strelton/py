from __future__ import annotations

import importlib.metadata
import importlib.util
from dataclasses import dataclass, replace
from typing import Any, Callable, Optional

_FRAMEWORKS = ("torch", "tensorflow", "jax")


@dataclass(frozen=True)
class RuntimeAvailability:
    framework: str
    available: bool
    version: Optional[str]

    def as_dict(self) -> dict[str, Any]:
        return {
            "framework": self.framework,
            "available": self.available,
            "version": self.version,
        }


@dataclass(frozen=True)
class MLRuntimeFacts:
    framework: str
    cuda_available: bool
    device_count: int
    devices: tuple[str, ...]
    compilation_count: int
    recompilation_count: int
    dataloader_workers: int
    dataloader_starvation: int
    oom_count: int
    last_oom_allocated_bytes: Optional[int]
    last_oom_reserved_bytes: Optional[int]
    version: Optional[str]

    def as_dict(self) -> dict[str, Any]:
        return {
            "framework": self.framework,
            "cuda_available": self.cuda_available,
            "device_count": self.device_count,
            "devices": list(self.devices),
            "compilation_count": self.compilation_count,
            "recompilation_count": self.recompilation_count,
            "dataloader_workers": self.dataloader_workers,
            "dataloader_starvation": self.dataloader_starvation,
            "oom_count": self.oom_count,
            "last_oom_allocated_bytes": self.last_oom_allocated_bytes,
            "last_oom_reserved_bytes": self.last_oom_reserved_bytes,
            "version": self.version,
        }


class MLRuntimeMonitor:
    def __init__(
        self,
        *,
        max_frameworks: int = 8,
        handler: Optional[Callable[[dict[str, Any]], Any]] = None,
    ) -> None:
        if max_frameworks < 1:
            raise ValueError("max_frameworks must be positive")
        self.max_frameworks = int(max_frameworks)
        self.handler = handler
        self._facts: dict[str, MLRuntimeFacts] = {}

    def record(
        self,
        framework: str,
        *,
        cuda_available: bool = False,
        device_count: int = 0,
        devices: tuple[str, ...] = (),
        compilation_count: int = 0,
        recompilation_count: int = 0,
        dataloader_workers: int = 0,
        dataloader_starvation: int = 0,
        version: Optional[str] = None,
    ) -> MLRuntimeFacts:
        name = _name(framework)
        _count("device_count", device_count)
        _count("compilation_count", compilation_count)
        _count("recompilation_count", recompilation_count)
        _count("dataloader_workers", dataloader_workers)
        _count("dataloader_starvation", dataloader_starvation)
        old = self._facts.get(name)
        facts = MLRuntimeFacts(
            framework=name,
            cuda_available=bool(cuda_available),
            device_count=device_count,
            devices=tuple(str(item)[:64] for item in devices)[:16],
            compilation_count=compilation_count,
            recompilation_count=recompilation_count,
            dataloader_workers=dataloader_workers,
            dataloader_starvation=dataloader_starvation,
            oom_count=old.oom_count if old else 0,
            last_oom_allocated_bytes=old.last_oom_allocated_bytes if old else None,
            last_oom_reserved_bytes=old.last_oom_reserved_bytes if old else None,
            version=str(version)[:64] if version is not None else (old.version if old else None),
        )
        self._store(facts)
        return facts

    def oom(
        self,
        framework: str,
        *,
        allocated_bytes: Optional[int] = None,
        reserved_bytes: Optional[int] = None,
    ) -> MLRuntimeFacts:
        name = _name(framework)
        for label, value in (
            ("allocated_bytes", allocated_bytes),
            ("reserved_bytes", reserved_bytes),
        ):
            if value is not None:
                _count(label, value)
        old = self._facts.get(name)
        facts = replace(
            old
            if old is not None
            else MLRuntimeFacts(name, False, 0, (), 0, 0, 0, 0, 0, None, None, None),
            oom_count=(old.oom_count if old else 0) + 1,
            last_oom_allocated_bytes=allocated_bytes
            if allocated_bytes is not None
            else (old.last_oom_allocated_bytes if old else None),
            last_oom_reserved_bytes=reserved_bytes
            if reserved_bytes is not None
            else (old.last_oom_reserved_bytes if old else None),
        )
        self._store(facts)
        return facts

    def summary(self) -> dict[str, Any]:
        facts = list(self._facts.values())
        return {
            "frameworks": len(facts),
            "cuda": sum(1 for item in facts if item.cuda_available),
            "devices": sum(item.device_count for item in facts),
            "oom": sum(item.oom_count for item in facts),
            "compilations": sum(item.compilation_count for item in facts),
            "recompilations": sum(item.recompilation_count for item in facts),
            "dataloader_starvation": sum(item.dataloader_starvation for item in facts),
            "runtime": [item.as_dict() for item in facts],
            "max_frameworks": self.max_frameworks,
        }

    def event(self) -> dict[str, Any]:
        event = {"type": "ml_runtime", **self.summary()}
        if self.handler is not None:
            self.handler(event)
        return event

    def reset(self) -> None:
        self._facts.clear()

    def _store(self, facts: MLRuntimeFacts) -> None:
        if facts.framework not in self._facts and len(self._facts) >= self.max_frameworks:
            victim = next(iter(self._facts))
            self._facts.pop(victim)
        self._facts[facts.framework] = facts
        if self.handler is not None:
            self.handler({"type": "ml_runtime", **facts.as_dict()})


def detect_ml_runtimes(
    frameworks: tuple[str, ...] = _FRAMEWORKS,
) -> tuple[RuntimeAvailability, ...]:
    found: list[RuntimeAvailability] = []
    for framework in frameworks:
        name = _name(framework)
        try:
            available = importlib.util.find_spec(name) is not None
        except (ImportError, ValueError):
            available = False
        version = None
        if available:
            try:
                version = importlib.metadata.version(name)
            except importlib.metadata.PackageNotFoundError:
                version = None
        found.append(RuntimeAvailability(name, available, version))
    return tuple(found)


def _name(framework: str) -> str:
    if not isinstance(framework, str) or not framework.strip():
        raise ValueError("framework is required")
    return framework.strip().lower()[:64]


def _count(label: str, value: int) -> None:
    if type(value) is not int or value < 0:
        raise ValueError(f"{label} must be a non-negative integer")


__all__ = [
    "MLRuntimeFacts",
    "MLRuntimeMonitor",
    "RuntimeAvailability",
    "detect_ml_runtimes",
]

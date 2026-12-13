import atexit
import builtins
import importlib.metadata
import json
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Optional, cast


@dataclass(frozen=True)
class ImportRecord:
    module: str
    duration: float


class ImportTimer:
    def __init__(self, *, limit: int = 1000) -> None:
        self.limit = max(1, int(limit))
        self.records: list[ImportRecord] = []
        self._original: Optional[Callable[..., Any]] = None

    def __enter__(self) -> "ImportTimer":
        self._original = builtins.__import__
        original = self._original

        def timed(
            name: str,
            globals_: Optional[dict[str, Any]] = None,
            locals_: Optional[dict[str, Any]] = None,
            fromlist: tuple[str, ...] = (),
            level: int = 0,
        ) -> Any:
            start = time.perf_counter()
            try:
                return original(name, globals_, locals_, fromlist, level)
            finally:
                if len(self.records) < self.limit:
                    self.records.append(
                        ImportRecord(
                            module=str(name),
                            duration=time.perf_counter() - start,
                        )
                    )

        builtins.__import__ = cast(Any, timed)
        return self

    def __exit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        if self._original is not None:
            builtins.__import__ = self._original
            self._original = None

    def slowest(self, limit: int = 20) -> list[dict[str, Any]]:
        ordered = sorted(
            self.records,
            key=lambda record: record.duration,
            reverse=True,
        )
        return [
            {
                "module": record.module,
                "duration_ms": round(record.duration * 1000.0, 3),
            }
            for record in ordered[: max(1, int(limit))]
        ]


@dataclass
class ImportSnapshot:
    baseline: frozenset[str] = field(
        default_factory=lambda: frozenset(sys.modules),
    )

    def new_modules(self) -> list[str]:
        return sorted(set(sys.modules) - self.baseline)

    def report(self, timer: Optional[ImportTimer] = None) -> dict[str, Any]:
        data = import_inventory(timer)
        data["new_modules"] = self.new_modules()
        return data


def install_exit_hook(path: str) -> ImportSnapshot:
    snapshot = ImportSnapshot()

    def write() -> None:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            json.dumps(snapshot.report(), sort_keys=True),
            encoding="utf-8",
        )
        target.chmod(0o600)

    atexit.register(write)
    return snapshot


def import_inventory(timer: Optional[ImportTimer] = None) -> dict[str, Any]:
    distributions, available = _loaded_distributions()
    return {
        "slow_imports": timer.slowest() if timer is not None else [],
        "loaded_distributions": distributions,
        "metadata_available": available,
        "module_count": len(sys.modules),
    }


def _loaded_distributions() -> tuple[list[dict[str, Any]], bool]:
    try:
        packages = importlib.metadata.packages_distributions()
    except Exception:
        return [], False
    seen: dict[str, set[str]] = {}
    for module in sys.modules:
        top = module.split(".", 1)[0]
        for name in packages.get(top, ()):
            seen.setdefault(name, set()).add(top)
    result = []
    for name in sorted(seen):
        try:
            version = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            version = "unknown"
        result.append(
            {
                "name": name,
                "version": version,
                "modules": sorted(seen[name]),
            }
        )
    return result, True


__all__ = [
    "ImportRecord",
    "ImportSnapshot",
    "ImportTimer",
    "import_inventory",
    "install_exit_hook",
]

import importlib
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Optional


class PoolError(ValueError):
    pass


@dataclass(frozen=True)
class PoolSnapshot:
    name: str
    size: int
    checked_out: int
    overflow: int = 0
    waiters: int = 0
    timestamp: float = 0.0

    @property
    def utilization(self) -> float:
        return self.checked_out / self.size

    @property
    def saturation(self) -> float:
        return (self.checked_out + self.waiters) / self.size

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "size": self.size,
            "checked_out": self.checked_out,
            "overflow": self.overflow,
            "waiters": self.waiters,
            "utilization": round(self.utilization, 4),
            "saturation": round(self.saturation, 4),
        }


@dataclass
class PoolObserver:
    limit: int = 100
    _snapshots: dict[str, deque[PoolSnapshot]] = field(
        default_factory=dict,
        init=False,
        repr=False,
    )
    _lock: threading.Lock = field(
        default_factory=threading.Lock,
        init=False,
        repr=False,
    )

    def __post_init__(self) -> None:
        if self.limit < 1:
            raise PoolError("limit must be at least one")

    def observe(
        self,
        name: str,
        size: int,
        checked_out: int,
        *,
        overflow: int = 0,
        waiters: int = 0,
        at: Optional[float] = None,
    ) -> PoolSnapshot:
        if not name:
            raise PoolError("pool name is required")
        values = {
            "size": size,
            "checked_out": checked_out,
            "overflow": overflow,
            "waiters": waiters,
        }
        for key, value in values.items():
            if type(value) is not int or value < 0:
                raise PoolError(f"{key} must be a non-negative integer")
        if size == 0:
            raise PoolError("pool size must be positive")
        snapshot = PoolSnapshot(
            name=name,
            size=size,
            checked_out=checked_out,
            overflow=overflow,
            waiters=waiters,
            timestamp=time.monotonic() if at is None else float(at),
        )
        with self._lock:
            self._snapshots.setdefault(name, deque(maxlen=self.limit)).append(snapshot)
        return snapshot

    def latest(self, name: str) -> Optional[PoolSnapshot]:
        with self._lock:
            snapshots = self._snapshots.get(name)
            return snapshots[-1] if snapshots else None

    def snapshots(self, name: str) -> list[PoolSnapshot]:
        with self._lock:
            return list(self._snapshots.get(name, ()))

    def summary(self, name: str) -> dict[str, Any]:
        snapshots = self.snapshots(name)
        if not snapshots:
            return {"name": name, "samples": 0}
        latest = snapshots[-1]
        return {
            "name": name,
            "samples": len(snapshots),
            "latest": latest.as_dict(),
            "average_utilization": round(
                sum(item.utilization for item in snapshots) / len(snapshots),
                4,
            ),
            "maximum_saturation": round(
                max(item.saturation for item in snapshots),
                4,
            ),
        }

    def findings(self, threshold: float = 0.9) -> list[dict[str, Any]]:
        if not 0.0 <= threshold <= 1.0:
            raise PoolError("threshold must be between zero and one")
        result: list[dict[str, Any]] = []
        with self._lock:
            names = sorted(self._snapshots)
        for name in names:
            latest = self.latest(name)
            if latest is not None and latest.saturation >= threshold:
                result.append(
                    {
                        "pool": name,
                        "saturation": round(latest.saturation, 4),
                        "waiters": latest.waiters,
                    }
                )
        return result

    def clear(self, name: Optional[str] = None) -> None:
        with self._lock:
            if name is None:
                self._snapshots.clear()
            else:
                self._snapshots.pop(name, None)


def _pool_value(pool: Any, *names: str) -> Any:
    for name in names:
        value = getattr(pool, name, None)
        if value is None:
            continue
        return value() if callable(value) else value
    return None


def snapshot_from(pool: Any, name: str = "pool") -> PoolSnapshot:
    size = _pool_value(pool, "size")
    checked_out = _pool_value(pool, "checkedout", "checked_out")
    overflow = max(0, int(_pool_value(pool, "overflow", "_max_overflow") or 0))
    waiters = max(0, int(_pool_value(pool, "waiters") or 0))
    if size is None or checked_out is None:
        raise PoolError("pool does not expose size and checked-out counts")
    values = {
        "size": int(size),
        "checked_out": int(checked_out),
        "overflow": int(overflow or 0),
        "waiters": int(waiters or 0),
    }
    if values["size"] <= 0 or any(
        value < 0 for key, value in values.items() if key != "size"
    ):
        raise PoolError("pool counters are out of range")
    return PoolSnapshot(
        name=name,
        size=values["size"],
        checked_out=values["checked_out"],
        overflow=values["overflow"],
        waiters=values["waiters"],
        timestamp=time.monotonic(),
    )


def attach_sqlalchemy(
    engine: Any,
    observer: PoolObserver,
    *,
    name: str = "sqlalchemy",
) -> Callable[..., None]:
    try:
        event = importlib.import_module("sqlalchemy").event
    except (ImportError, AttributeError) as exc:
        raise PoolError("SQLAlchemy is not installed") from exc

    def record(*args: Any) -> None:
        snapshot = snapshot_from(engine.pool, name=name)
        observer.observe(
            snapshot.name,
            snapshot.size,
            snapshot.checked_out,
            overflow=snapshot.overflow,
            waiters=snapshot.waiters,
        )

    event.listen(engine, "checkout", record)
    event.listen(engine, "checkin", record)
    return record


__all__ = [
    "PoolError",
    "PoolObserver",
    "PoolSnapshot",
    "attach_sqlalchemy",
    "snapshot_from",
]

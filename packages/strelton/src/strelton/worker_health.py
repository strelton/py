import threading
from dataclasses import dataclass
from typing import Any, Optional


@dataclass
class WorkerHealth:
    name: str = "worker"
    workers: int = 1
    restarts: int = 0
    timeouts: int = 0
    kills: int = 0
    recycles: int = 0
    max_requests: Optional[int] = None

    def __post_init__(self) -> None:
        self._lock = threading.Lock()

    def record_restart(self) -> None:
        with self._lock:
            self.restarts += 1

    def record_timeout(self) -> None:
        with self._lock:
            self.timeouts += 1

    def record_kill(self) -> None:
        with self._lock:
            self.kills += 1

    def record_recycle(self) -> None:
        with self._lock:
            self.recycles += 1

    def set_workers(self, count: int) -> None:
        with self._lock:
            self.workers = max(0, int(count))

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            values: dict[str, Any] = {
                "name": self.name,
                "workers": self.workers,
                "restarts": self.restarts,
                "timeouts": self.timeouts,
                "kills": self.kills,
                "recycles": self.recycles,
                "max_requests": self.max_requests,
            }
        unhealthy = values["kills"] > 0 or values["timeouts"] > 2
        degraded = values["restarts"] > 0 or values["recycles"] > 0
        values["status"] = "unhealthy" if unhealthy else "degraded" if degraded else "ok"
        return values


__all__ = ["WorkerHealth"]

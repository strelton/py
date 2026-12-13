from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass(frozen=True)
class ConcurrencyProposal:
    kind: str
    current: Optional[float]
    suggested: Optional[float]
    confidence: float
    risk: str
    evidence: dict[str, Any] = field(default_factory=dict)
    message: str = ""


class ConcurrencyAdvisor:
    def __init__(
        self,
        *,
        pool_high: float = 0.8,
        pool_low: float = 0.2,
        lag_high_ms: float = 100.0,
        cpu_high: float = 0.85,
        cpu_low: float = 0.3,
    ) -> None:
        self.pool_high = pool_high
        self.pool_low = pool_low
        self.lag_high_ms = lag_high_ms
        self.cpu_high = cpu_high
        self.cpu_low = cpu_low

    def analyze(
        self,
        *,
        pool_utilization: Optional[float] = None,
        pool_wait_ms: Optional[float] = None,
        pool_size: Optional[float] = None,
        loop_lag_ms: Optional[float] = None,
        cpu_utilization: Optional[float] = None,
        queue_depth: Optional[float] = None,
        workers: Optional[float] = None,
    ) -> tuple[ConcurrencyProposal, ...]:
        proposals: list[ConcurrencyProposal] = []
        if pool_utilization is not None and pool_utilization >= self.pool_high:
            suggested = _grow(pool_size, 1.5) if pool_size else None
            proposals.append(
                ConcurrencyProposal(
                    "pool_saturation",
                    pool_size,
                    suggested,
                    min(0.95, 0.6 + (pool_utilization - self.pool_high)),
                    "medium",
                    {
                        "pool_utilization": pool_utilization,
                        "pool_wait_ms": pool_wait_ms,
                    },
                    "raise the pool size or remove connection leaks",
                )
            )
        if (
            (loop_lag_ms is not None and loop_lag_ms >= self.lag_high_ms)
            or (cpu_utilization is not None and cpu_utilization >= self.cpu_high)
            or (queue_depth is not None and queue_depth > 0)
        ):
            suggested = _grow(workers, 1.5) if workers else None
            evidence = {
                "loop_lag_ms": loop_lag_ms,
                "cpu_utilization": cpu_utilization,
                "queue_depth": queue_depth,
            }
            proposals.append(
                ConcurrencyProposal(
                    "worker_starvation",
                    workers,
                    suggested,
                    min(0.9, 0.55 + (queue_depth or 0) / 100.0),
                    "medium",
                    evidence,
                    "add workers or reduce blocking work in the event loop",
                )
            )
        if (
            pool_utilization is not None
            and pool_utilization <= self.pool_low
            and (cpu_utilization is None or cpu_utilization <= self.cpu_low)
            and (queue_depth is None or queue_depth == 0)
        ):
            suggested = _shrink(workers or pool_size, 0.75)
            proposals.append(
                ConcurrencyProposal(
                    "over_provisioned",
                    workers or pool_size,
                    suggested,
                    0.55,
                    "low",
                    {
                        "pool_utilization": pool_utilization,
                        "cpu_utilization": cpu_utilization,
                    },
                    "reduce workers or pool size after a canary",
                )
            )
        return tuple(proposals)


def _grow(value: Optional[float], factor: float) -> Optional[float]:
    return max(1.0, round(float(value) * factor, 2)) if value else None


def _shrink(value: Optional[float], factor: float) -> Optional[float]:
    return max(1.0, round(float(value) * factor, 2)) if value else None


__all__ = ["ConcurrencyAdvisor", "ConcurrencyProposal"]

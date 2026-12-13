import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Optional


class PerformanceLoopError(ValueError):
    pass


@dataclass(frozen=True)
class PerfFinding:
    kind: str
    summary: str
    explanation: str
    impact: float
    confidence: float
    endpoint: str = ""
    evidence: Mapping[str, Any] = field(default_factory=dict)
    proposal: str = ""
    risk: str = "R1"

    def __post_init__(self) -> None:
        if not self.kind or not self.summary:
            raise PerformanceLoopError("findings need a kind and summary")
        if not 0.0 <= self.impact <= 1.0 or not 0.0 <= self.confidence <= 1.0:
            raise PerformanceLoopError("impact and confidence must be between zero and one")

    @property
    def score(self) -> float:
        return round(self.impact * self.confidence, 6)

    def as_dict(self) -> dict[str, Any]:
        return {
            "type": "perf_finding",
            "kind": self.kind,
            "summary": self.summary,
            "explanation": self.explanation,
            "endpoint": self.endpoint,
            "impact": round(self.impact, 4),
            "confidence": round(self.confidence, 4),
            "score": self.score,
            "evidence": dict(self.evidence),
            "proposal": self.proposal,
            "risk": self.risk,
        }


def detect_worker_starvation(
    *,
    arrival_rate: float,
    workers: int,
    service_time: float,
    queue_wait: float,
    endpoint: str = "",
) -> Optional[PerfFinding]:
    _positive(arrival_rate, "arrival_rate")
    _positive(workers, "workers")
    _positive(service_time, "service_time")
    if queue_wait < 0:
        raise PerformanceLoopError("queue_wait must not be negative")
    utilization = arrival_rate * service_time / workers
    if utilization < 0.8 or queue_wait < 0.1:
        return None
    needed = max(workers, math.ceil(arrival_rate * service_time / 0.7))
    impact = min(1.0, queue_wait / 1.0)
    confidence = min(1.0, 0.5 + utilization / 2.0)
    return PerfFinding(
        kind="worker_starvation",
        summary=f"{workers} workers are saturated at {utilization:.0%} utilisation",
        explanation=(
            f"Arrival rate {arrival_rate:.2f}/s with {service_time * 1000:.0f} ms "
            f"service time needs {arrival_rate * service_time:.2f} busy workers; "
            f"the observed queue wait is {queue_wait * 1000:.0f} ms."
        ),
        impact=impact,
        confidence=confidence,
        endpoint=endpoint,
        evidence={
            "arrival_rate": arrival_rate,
            "workers": workers,
            "service_time_ms": round(service_time * 1000.0, 3),
            "utilization": round(utilization, 4),
            "queue_wait_ms": round(queue_wait * 1000.0, 3),
        },
        proposal=f"raise workers from {workers} to {needed}",
        risk="R2",
    )


def detect_memory_pressure(
    *,
    rss: int,
    limit: int,
    growth_rate: float = 0.0,
    endpoint: str = "",
) -> Optional[PerfFinding]:
    _positive(rss, "rss")
    _positive(limit, "limit")
    if growth_rate < 0:
        raise PerformanceLoopError("growth_rate must not be negative")
    ratio = rss / limit
    if ratio < 0.7:
        return None
    seconds = (limit - rss) / growth_rate if growth_rate > 0 else None
    impact = min(1.0, ratio)
    confidence = 0.9 if ratio >= 0.9 else 0.7
    return PerfFinding(
        kind="memory_pressure",
        summary=f"memory is at {ratio:.0%} of the cgroup limit",
        explanation=(
            f"RSS is {rss / (1024 * 1024):.1f} MiB against a {limit / (1024 * 1024):.1f} MiB "
            f"limit"
            + (
                f" and the growth rate leaves {seconds:.0f} seconds before the limit."
                if seconds is not None
                else "."
            )
        ),
        impact=impact,
        confidence=confidence,
        endpoint=endpoint,
        evidence={
            "rss_bytes": rss,
            "limit_bytes": limit,
            "usage_ratio": round(ratio, 4),
            "growth_rate": growth_rate,
            "seconds_to_limit": round(seconds, 3) if seconds is not None else None,
        },
        proposal="recycle workers with max-requests and reduce memory per worker",
        risk="R3",
    )


def detect_pool_saturation(
    *,
    name: str,
    size: int,
    checked_out: int,
    waiters: int = 0,
    max_connections: Optional[int] = None,
) -> Optional[PerfFinding]:
    _positive(size, "size")
    if checked_out < 0 or waiters < 0:
        raise PerformanceLoopError("pool counters must not be negative")
    saturation = (checked_out + waiters) / size
    if saturation < 0.9:
        return None
    proposed = max(size, math.ceil((checked_out + waiters) / 0.75))
    capped = max_connections is not None and proposed > max_connections
    if capped and max_connections is not None:
        proposed = int(max_connections)
    return PerfFinding(
        kind="pool_saturation",
        summary=f"{name} pool saturation is {saturation:.0%}",
        explanation=(
            f"The {name} pool has {checked_out} checked out and {waiters} waiting "
            f"against a size of {size}."
            + (" The proposal is capped by the database connection limit." if capped else "")
        ),
        impact=min(1.0, saturation - 0.5),
        confidence=0.85,
        evidence={
            "pool": name,
            "size": size,
            "checked_out": checked_out,
            "waiters": waiters,
            "saturation": round(saturation, 4),
            "max_connections": max_connections,
        },
        proposal=f"resize {name} from {size} to {proposed}",
        risk="R3" if capped else "R2",
    )


def detect_n_plus_one(findings: Sequence[Any]) -> list[PerfFinding]:
    result: list[PerfFinding] = []
    for item in findings:
        count = int(getattr(item, "count", 0))
        total = float(getattr(item, "total_duration", 0.0))
        if count < 2:
            continue
        suggestion = str(getattr(item, "suggestion", "eager-load the relation"))
        result.append(
            PerfFinding(
                kind="n_plus_one",
                summary=f"{count} near-identical queries in one request",
                explanation=(
                    f"{getattr(item, 'statement', 'statement')} ran {count} times and "
                    f"took {total * 1000:.1f} ms in total. {suggestion}."
                ),
                impact=min(1.0, total / 0.5),
                confidence=min(0.99, 0.5 + count / 20.0),
                evidence={
                    "fingerprint": getattr(item, "fingerprint", ""),
                    "system": getattr(item, "system", ""),
                    "count": count,
                    "total_duration_ms": round(total * 1000.0, 3),
                    "frames": list(getattr(item, "frames", ())),
                },
                proposal=suggestion,
                risk="R1",
            )
        )
    return result


def detect_blocking_async(
    stalls: Sequence[Any],
    *,
    threshold: float = 0.1,
    endpoint: str = "",
) -> Optional[PerfFinding]:
    blocking = [
        stall
        for stall in stalls
        if float(getattr(stall, "duration", 0.0)) >= threshold
    ]
    if not blocking:
        return None
    total = sum(float(getattr(stall, "duration", 0.0)) for stall in blocking)
    maximum = max(float(getattr(stall, "duration", 0.0)) for stall in blocking)
    return PerfFinding(
        kind="blocking_async",
        summary=f"{len(blocking)} event-loop stalls, worst {maximum * 1000:.0f} ms",
        explanation=(
            "A synchronous call blocked the event loop. Move blocking I/O or CPU work "
            "to an executor or an async client."
        ),
        impact=min(1.0, total / 1.0),
        confidence=0.9,
        endpoint=endpoint,
        evidence={
            "stalls": len(blocking),
            "total_ms": round(total * 1000.0, 3),
            "maximum_ms": round(maximum * 1000.0, 3),
            "threshold_ms": round(threshold * 1000.0, 3),
        },
        proposal="move the blocking call to an executor or use an async client",
        risk="R1",
    )


def detect_missing_cache(
    *,
    endpoint: str,
    repeat_rate: float,
    average_duration: float,
    idempotent: bool = True,
) -> Optional[PerfFinding]:
    if not endpoint:
        raise PerformanceLoopError("endpoint is required")
    if not 0.0 <= repeat_rate <= 1.0:
        raise PerformanceLoopError("repeat_rate must be between zero and one")
    if average_duration < 0:
        raise PerformanceLoopError("average_duration must not be negative")
    if not idempotent or repeat_rate < 0.5 or average_duration < 0.05:
        return None
    saving = repeat_rate * average_duration
    return PerfFinding(
        kind="missing_cache",
        summary=f"{endpoint} repeats {repeat_rate:.0%} of the time",
        explanation=(
            f"Idempotent requests to {endpoint} repeat at {repeat_rate:.0%} with an "
            f"average duration of {average_duration * 1000:.0f} ms; a cache could "
            f"avoid roughly {saving * 1000:.0f} ms per request."
        ),
        impact=min(1.0, saving / 0.5),
        confidence=0.8,
        endpoint=endpoint,
        evidence={
            "repeat_rate": repeat_rate,
            "average_duration_ms": round(average_duration * 1000.0, 3),
            "idempotent": idempotent,
        },
        proposal="add a short-lived cache for this idempotent endpoint",
        risk="R1",
    )


def detect_leaky_worker(
    *,
    growth_bytes: int,
    limit_bytes: int,
    rss_bytes: int,
) -> Optional[PerfFinding]:
    _positive(limit_bytes, "limit_bytes")
    if growth_bytes <= 0 or rss_bytes < 0:
        return None
    ratio = rss_bytes / limit_bytes
    if ratio < 0.5:
        return None
    seconds = (limit_bytes - rss_bytes) / growth_bytes if growth_bytes else None
    return PerfFinding(
        kind="leaky_worker",
        summary="worker memory is growing",
        explanation=(
            f"RSS is {rss_bytes / (1024 * 1024):.1f} MiB and growing by "
            f"{growth_bytes / (1024 * 1024):.2f} MiB per sample."
            + (
                f" The limit is about {seconds:.0f} samples away."
                if seconds is not None
                else ""
            )
        ),
        impact=min(1.0, ratio),
        confidence=0.8,
        evidence={
            "growth_bytes": growth_bytes,
            "limit_bytes": limit_bytes,
            "rss_bytes": rss_bytes,
            "usage_ratio": round(ratio, 4),
        },
        proposal="recycle workers with max-requests while the leak is fixed",
        risk="R2",
    )


def detect_cold_start(
    *,
    total_ms: float,
    budget_ms: float,
    phases: Sequence[Mapping[str, Any]] = (),
) -> Optional[PerfFinding]:
    if total_ms < 0 or budget_ms <= 0:
        raise PerformanceLoopError("cold-start durations must be valid")
    if total_ms <= budget_ms:
        return None
    slowest = max(
        (phase for phase in phases if isinstance(phase, Mapping)),
        key=lambda phase: float(phase.get("duration_ms", 0.0)),
        default={},
    )
    return PerfFinding(
        kind="cold_start",
        summary=f"cold start is {total_ms:.0f} ms over a {budget_ms:.0f} ms budget",
        explanation=(
            f"Cold start took {total_ms:.0f} ms against a {budget_ms:.0f} ms budget."
            + (
                f" The slowest phase is {slowest.get('name')} at "
                f"{slowest.get('duration_ms')} ms."
                if slowest
                else ""
            )
        ),
        impact=min(1.0, (total_ms - budget_ms) / budget_ms),
        confidence=0.85,
        evidence={
            "total_ms": round(total_ms, 3),
            "budget_ms": round(budget_ms, 3),
            "phases": [dict(phase) for phase in phases],
        },
        proposal="lazy-load heavy imports and trim startup dependencies",
        risk="R1",
    )


def rank_findings(findings: Sequence[PerfFinding]) -> list[PerfFinding]:
    return sorted(
        findings,
        key=lambda finding: (-finding.score, finding.kind, finding.endpoint),
    )


def explain(finding: PerfFinding) -> str:
    parts = [finding.summary + ".", finding.explanation]
    if finding.proposal:
        parts.append(f"Proposal ({finding.risk}): {finding.proposal}.")
    if finding.evidence:
        parts.append(
            "Evidence: "
            + ", ".join(
                f"{key}={value}"
                for key, value in sorted(finding.evidence.items())
                if value is not None
            )
            + "."
        )
    return " ".join(part.strip() for part in parts if part)


def _positive(value: Any, name: str) -> None:
    if not isinstance(value, (int, float)) or isinstance(value, bool) or value <= 0:
        raise PerformanceLoopError(f"{name} must be positive")


__all__ = [
    "PerfFinding",
    "PerformanceLoopError",
    "detect_blocking_async",
    "detect_cold_start",
    "detect_leaky_worker",
    "detect_memory_pressure",
    "detect_missing_cache",
    "detect_n_plus_one",
    "detect_pool_saturation",
    "detect_worker_starvation",
    "explain",
    "rank_findings",
]

from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass(frozen=True)
class VerificationResult:
    verdict: str
    confidence: float
    baseline: dict[str, float]
    candidate: dict[str, float]
    deltas: dict[str, float]
    reasons: tuple[str, ...] = ()


@dataclass
class ChangeRecord:
    name: str
    baseline_config: dict[str, Any]
    candidate_config: dict[str, Any]
    headroom: dict[str, float] = field(default_factory=dict)
    approved_by: Optional[str] = None
    applied: bool = False


class Verification:
    def __init__(
        self,
        *,
        min_samples: int = 30,
        latency_tolerance: float = 0.05,
        error_tolerance: float = 0.01,
    ) -> None:
        self.min_samples = max(1, int(min_samples))
        self.latency_tolerance = max(0.0, float(latency_tolerance))
        self.error_tolerance = max(0.0, float(error_tolerance))

    def evaluate(
        self,
        baseline: dict[str, float],
        candidate: dict[str, float],
        *,
        samples: int,
        headroom: Optional[dict[str, float]] = None,
    ) -> VerificationResult:
        reasons: list[str] = []
        deltas = {
            key: round(candidate.get(key, 0.0) - baseline.get(key, 0.0), 6)
            for key in ("latency_p50", "latency_p99", "error_rate", "throughput")
        }
        if samples < self.min_samples:
            return VerificationResult(
                "inconclusive",
                0.0,
                baseline,
                candidate,
                deltas,
                ("insufficient_samples",),
            )
        if headroom:
            for key, limit in headroom.items():
                if key in deltas and abs(deltas[key]) > abs(float(limit)):
                    reasons.append(f"beyond_headroom:{key}")
        base_error = baseline.get("error_rate", 0.0)
        cand_error = candidate.get("error_rate", 0.0)
        if cand_error > base_error + self.error_tolerance:
            reasons.append("error_rate_guard")
        base_p99 = baseline.get("latency_p99", 0.0)
        cand_p99 = candidate.get("latency_p99", 0.0)
        if base_p99 > 0 and cand_p99 > base_p99 * (1.0 + self.latency_tolerance):
            reasons.append("latency_guard")
        if reasons:
            refused = any(item.startswith("beyond_headroom") for item in reasons)
            verdict = "refused" if refused else "regressed"
            return VerificationResult(
                verdict,
                self._confidence(samples),
                baseline,
                candidate,
                deltas,
                tuple(reasons),
            )
        improved = (
            deltas["latency_p50"] < 0
            or deltas["latency_p99"] < 0
            or deltas["throughput"] > 0
        )
        if not improved:
            return VerificationResult(
                "inconclusive",
                self._confidence(samples),
                baseline,
                candidate,
                deltas,
                ("no_measurable_improvement",),
            )
        return VerificationResult(
            "improved",
            self._confidence(samples),
            baseline,
            candidate,
            deltas,
            (),
        )

    def _confidence(self, samples: int) -> float:
        return round(min(0.99, samples / max(self.min_samples, 1) * 0.5), 3)

    def apply(self, record: ChangeRecord, *, reviewer: Optional[str] = None) -> bool:
        if reviewer:
            record.approved_by = reviewer
        if record.approved_by is None:
            raise PermissionError("change requires approval")
        record.applied = True
        return True

    def undo(self, record: ChangeRecord) -> dict[str, Any]:
        if not record.applied:
            raise RuntimeError("change is not applied")
        record.applied = False
        return dict(record.baseline_config)


__all__ = ["ChangeRecord", "Verification", "VerificationResult"]

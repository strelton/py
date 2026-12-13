import math
import time
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Optional

from .verification import Verification, VerificationResult

_ALLOWED_ACTIONS = frozenset(
    {
        "batch_size",
        "cache_ttl_s",
        "max_requests",
        "pool_size",
        "timeout_s",
        "workers",
    }
)


class PlaybookError(ValueError):
    pass


class PlaybookDeniedError(PermissionError):
    pass


@dataclass(frozen=True)
class TuningAction:
    kind: str
    value: float
    minimum: float
    maximum: float
    unit: str = ""

    def __post_init__(self) -> None:
        if self.kind not in _ALLOWED_ACTIONS:
            raise PlaybookError("unsupported tuning action")
        if not _finite(self.value) or not _finite(self.minimum) or not _finite(self.maximum):
            raise PlaybookError("action values must be finite")
        if self.minimum > self.maximum:
            raise PlaybookError("action minimum exceeds maximum")
        if self.value < self.minimum or self.value > self.maximum:
            raise PlaybookError("action value is outside its bounds")

    def as_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "value": self.value,
            "minimum": self.minimum,
            "maximum": self.maximum,
            "unit": self.unit,
        }


@dataclass(frozen=True)
class CanaryPlan:
    percent: float = 5.0
    duration_s: float = 60.0
    guard_metrics: tuple[str, ...] = ("latency_p99", "error_rate")

    def __post_init__(self) -> None:
        if not _finite(self.percent) or self.percent <= 0 or self.percent > 50:
            raise PlaybookError("canary percent must be between zero and fifty")
        if not _finite(self.duration_s) or self.duration_s <= 0 or self.duration_s > 3600:
            raise PlaybookError("canary duration must be between zero and one hour")
        if not self.guard_metrics:
            raise PlaybookError("at least one guard metric is required")

    def as_dict(self) -> dict[str, Any]:
        return {
            "percent": self.percent,
            "duration_s": self.duration_s,
            "guard_metrics": list(self.guard_metrics),
        }


@dataclass(frozen=True)
class Receipt:
    receipt_id: str
    kind: str
    status: str
    detail: str = ""
    at: float = 0.0

    def as_dict(self) -> dict[str, Any]:
        return {
            "receipt_id": self.receipt_id,
            "kind": self.kind,
            "status": self.status,
            "detail": self.detail,
            "at": self.at,
        }


@dataclass
class Proposal:
    name: str
    action: TuningAction
    before: dict[str, Any]
    after: dict[str, Any]
    canary: CanaryPlan
    headroom: dict[str, float] = field(default_factory=dict)
    status: str = "proposed"
    approved_by: Optional[str] = None
    verdict: str = ""
    receipts: list[Receipt] = field(default_factory=list)


class TuningPlaybook:
    def __init__(
        self,
        *,
        min_samples: int = 30,
        max_canary_percent: float = 50.0,
        verification: Optional[Verification] = None,
    ) -> None:
        if max_canary_percent <= 0 or max_canary_percent > 50:
            raise PlaybookError("max canary percent must be between zero and fifty")
        self.verification = verification or Verification(min_samples=min_samples)
        self.max_canary_percent = float(max_canary_percent)

    def propose(
        self,
        name: str,
        action: TuningAction,
        *,
        before: Mapping[str, Any],
        after: Mapping[str, Any],
        headroom: Optional[Mapping[str, Any]] = None,
        canary: Optional[CanaryPlan] = None,
        host_agent: Optional[Any] = None,
    ) -> Proposal:
        if not isinstance(name, str) or not name.strip():
            raise PlaybookError("proposal name is required")
        if not isinstance(before, Mapping) or not isinstance(after, Mapping):
            raise PlaybookError("before and after must be mappings")
        old_value = _number(before.get(action.kind))
        new_value = _number(after.get(action.kind))
        if old_value is None or new_value is None:
            raise PlaybookError("before and after must contain the action value")
        limits = _headroom(headroom)
        limit = limits.get(action.kind)
        if limit is not None and abs(new_value - old_value) > abs(limit):
            raise PlaybookDeniedError("proposal exceeds measured headroom")
        plan = canary or CanaryPlan()
        if plan.percent > self.max_canary_percent:
            raise PlaybookDeniedError("canary percent exceeds the playbook ceiling")
        proposal = Proposal(
            name=name.strip()[:200],
            action=action,
            before=dict(before),
            after=dict(after),
            canary=plan,
            headroom=limits,
        )
        self._record(proposal, "proposal", "proposed")
        self._notify(host_agent, "proposed", proposal)
        return proposal

    def approve(self, proposal: Proposal, reviewer: str) -> Proposal:
        if proposal.status not in {"proposed", "approved"}:
            raise PlaybookError("proposal is not awaiting approval")
        if not isinstance(reviewer, str) or not reviewer.strip():
            raise PlaybookDeniedError("a named reviewer is required")
        proposal.approved_by = reviewer.strip()[:120]
        proposal.status = "approved"
        self._record(proposal, "approval", "approved", proposal.approved_by)
        return proposal

    def apply(
        self,
        proposal: Proposal,
        *,
        host_agent: Optional[Any] = None,
    ) -> Proposal:
        if proposal.status != "approved" or proposal.approved_by is None:
            raise PlaybookDeniedError("proposal requires approval before apply")
        if proposal.canary.percent > self.max_canary_percent:
            raise PlaybookDeniedError("canary percent exceeds the playbook ceiling")
        proposal.status = "applied"
        self._record(proposal, "apply", "applied", proposal.approved_by)
        self._notify(host_agent, "applied", proposal)
        return proposal

    def verify(
        self,
        proposal: Proposal,
        baseline: Mapping[str, float],
        candidate: Mapping[str, float],
        *,
        samples: int,
        host_agent: Optional[Any] = None,
    ) -> VerificationResult:
        if proposal.status != "applied":
            raise PlaybookError("proposal is not applied")
        result = self.verification.evaluate(
            dict(baseline),
            dict(candidate),
            samples=samples,
            headroom=proposal.headroom,
        )
        proposal.verdict = result.verdict
        self._record(proposal, "verification", result.verdict, ",".join(result.reasons))
        if result.verdict == "improved":
            proposal.status = "verified"
        elif result.verdict in {"regressed", "refused"}:
            proposal.status = "undone"
            self._record(proposal, "undo", "undone", result.verdict)
        else:
            proposal.status = "inconclusive"
        self._notify(host_agent, proposal.status, proposal)
        return result

    def undo(
        self,
        proposal: Proposal,
        *,
        reason: str = "",
        host_agent: Optional[Any] = None,
    ) -> dict[str, Any]:
        if proposal.status not in {"applied", "verified", "inconclusive"}:
            raise PlaybookError("proposal cannot be undone from its current state")
        proposal.status = "undone"
        self._record(proposal, "undo", "undone", reason)
        self._notify(host_agent, "undone", proposal)
        return dict(proposal.before)

    def receipts(self, proposal: Proposal) -> tuple[Receipt, ...]:
        return tuple(proposal.receipts)

    def _record(
        self,
        proposal: Proposal,
        kind: str,
        status: str,
        detail: str = "",
    ) -> None:
        receipt = Receipt(
            receipt_id=f"{proposal.name}-{len(proposal.receipts) + 1}",
            kind=kind,
            status=status,
            detail=str(detail)[:200],
            at=round(time.time(), 3),
        )
        proposal.receipts.append(receipt)

    def _notify(self, host_agent: Optional[Any], phase: str, proposal: Proposal) -> None:
        if host_agent is None:
            return
        try:
            host_agent.enqueue(
                {
                    "type": "tuning_playbook",
                    "phase": phase,
                    "proposal": proposal.name,
                    "action": proposal.action.kind,
                    "status": proposal.status,
                    "canary_percent": proposal.canary.percent,
                    "receipts": len(proposal.receipts),
                }
            )
        except Exception:
            return


def _headroom(value: Optional[Mapping[Any, Any]]) -> dict[str, float]:
    if not isinstance(value, Mapping):
        return {}
    result: dict[str, float] = {}
    for key, item in value.items():
        if not isinstance(key, str):
            continue
        number = _number(item)
        if number is not None and number >= 0:
            result[key[:64]] = number
        if len(result) >= 16:
            break
    return result


def _number(value: Any) -> Optional[float]:
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def _finite(value: Any) -> bool:
    return _number(value) is not None


__all__ = [
    "CanaryPlan",
    "PlaybookDeniedError",
    "PlaybookError",
    "Proposal",
    "Receipt",
    "TuningAction",
    "TuningPlaybook",
]

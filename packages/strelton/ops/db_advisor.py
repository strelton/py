from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Callable, Optional

from strelton.integrations.db import sanitize_statement, statement_fingerprint
from strelton.observability.n_plus_one import NPlusOneDetector, NPlusOneFinding

_READ_ONLY = re.compile(r"^\s*(?:select|with|show|explain)\b", re.IGNORECASE)
_WRITE = re.compile(
    r"\b(?:insert|update|delete|merge|create|alter|drop|truncate|grant|revoke|copy)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class DbProposal:
    kind: str
    fingerprint: str
    statement: str
    system: str
    count: int
    confidence: float
    suggestion: str


class DatabaseAdvisor:
    def __init__(self, *, threshold: int = 3, window: float = 60.0) -> None:
        self.detector = NPlusOneDetector(threshold=threshold, window=window)
        self._proposals: dict[str, DbProposal] = {}

    def observe(
        self,
        statement: str,
        *,
        duration: float = 0.0,
        system: str = "",
        frames: Optional[list[str]] = None,
        timestamp: Optional[float] = None,
    ) -> Optional[DbProposal]:
        finding = self.detector.observe(
            statement,
            duration=duration,
            system=system,
            frames=frames,
            timestamp=timestamp,
        )
        if finding is None:
            return None
        proposal = self._proposal(finding)
        self._proposals[proposal.fingerprint] = proposal
        return proposal

    def _proposal(self, finding: NPlusOneFinding) -> DbProposal:
        kind = "eager_load" if finding.frames else "index"
        confidence = min(0.95, 0.5 + finding.count / 20.0)
        suggestion = finding.suggestion
        if kind == "index":
            suggestion = "review the filter columns and add an index if selective"
        return DbProposal(
            kind=kind,
            fingerprint=finding.fingerprint,
            statement=finding.statement,
            system=finding.system,
            count=finding.count,
            confidence=round(confidence, 3),
            suggestion=suggestion,
        )

    def proposals(self) -> tuple[DbProposal, ...]:
        return tuple(self._proposals.values())

    def explain(
        self,
        statement: str,
        explain_fn: Callable[[str], Any],
        *,
        read_only: bool = True,
    ) -> Any:
        sanitized = sanitize_statement(statement)
        if not read_only:
            raise PermissionError("EXPLAIN requires a read-only connection")
        if not _READ_ONLY.match(sanitized) or _WRITE.search(sanitized):
            raise ValueError("EXPLAIN is limited to read-only statements")
        return explain_fn(sanitized)


def statement_key(statement: str) -> str:
    return statement_fingerprint(sanitize_statement(statement))


__all__ = ["DatabaseAdvisor", "DbProposal", "statement_key"]

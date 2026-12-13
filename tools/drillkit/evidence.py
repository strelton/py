import json
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

EVIDENCE_ROOT = Path(__file__).resolve().parents[2] / "docs" / "workbook" / "EVIDENCE" / "drills"


@dataclass
class DrillResult:
    drill_id: str
    passed: bool
    duration_ms: float
    invariants: dict[str, bool]
    details: str = ""
    artifacts: dict[str, str] = field(default_factory=dict)


class EvidenceStore:
    def __init__(self, root: Path = EVIDENCE_ROOT) -> None:
        self.root = root

    def write(self, result: DrillResult, stdout: str = "", stderr: str = "") -> Path:
        stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
        target = self.root / result.drill_id / stamp
        target.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(asdict(result), indent=2, sort_keys=True) + "\n"
        (target / "result.json").write_text(payload, encoding="utf-8")
        (target / "stdout.txt").write_text(stdout, encoding="utf-8")
        (target / "stderr.txt").write_text(stderr, encoding="utf-8")
        return target

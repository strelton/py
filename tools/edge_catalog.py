from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from drillkit.__main__ import REGISTRY

ROOT = Path(__file__).resolve().parents[1]
WORKBOOK = ROOT / "STRELTON_PY_ULTIMATE_SDK_WORKBOOK.txt"
LEDGER = ROOT / "docs" / "workbook" / "EDGE-CASES.md"
STATUSES = {"covered", "partial", "simulated"}


def workbook_cases() -> list[tuple[str, str]]:
    text = WORKBOOK.read_text(encoding="utf-8")
    section = text.split("12.6 THE PYTHON EDGE-CASE CATALOG", 1)[1]
    section = section.split("12.7 THE FIRST DAY CHECKLIST", 1)[0]
    return [
        (f"{family}-{number}", title.strip())
        for family, number, title in re.findall(
            r"^\s{2}([EOPFA])-(\d{3})\s+(.+)$", section, re.MULTILINE
        )
    ]


def ledger_rows() -> tuple[list[list[str]], list[str]]:
    rows: list[list[str]] = []
    problems: list[str] = []
    for line in LEDGER.read_text(encoding="utf-8").splitlines():
        if not line.startswith("| D-EDG-"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) != 6:
            problems.append(f"malformed row: {line}")
            continue
        rows.append(cells)
    return rows, problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="strelton-edge-catalog")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    cases = workbook_cases()
    rows, problems = ledger_rows()
    if len(cases) != len(rows):
        problems.append(f"catalog has {len(cases)} cases but ledger has {len(rows)} rows")
    for index, (case, row) in enumerate(zip(cases, rows), start=1):
        expected_id = f"D-EDG-{index:03d}"
        case_id, title = case
        row_id, source, row_title, drills, status, _note = row
        if row_id != expected_id:
            problems.append(f"{expected_id}: found id {row_id}")
        if source != case_id:
            problems.append(f"{expected_id}: source {source} does not match {case_id}")
        if row_title != title:
            problems.append(f"{expected_id}: title does not match the workbook")
        names = re.findall(r"`([^`]+)`", drills)
        if not names:
            problems.append(f"{expected_id}: no drill mapped")
        for name in names:
            if name not in REGISTRY:
                problems.append(f"{expected_id}: unknown drill {name}")
        if status not in STATUSES:
            problems.append(f"{expected_id}: invalid status {status}")
    covered = sum(1 for row in rows if row[4] == "covered")
    simulated = sum(1 for row in rows if row[4] == "simulated")
    partial = sum(1 for row in rows if row[4] == "partial")
    result = {
        "cases": len(cases),
        "rows": len(rows),
        "covered": covered,
        "simulated": simulated,
        "partial": partial,
        "problems": problems,
    }
    if args.json:
        print(json.dumps(result, sort_keys=True))
    else:
        print(
            f"{len(rows)} rows, {covered} covered, {simulated} simulated, "
            f"{partial} partial, {len(problems)} problems"
        )
        for problem in problems:
            print(problem)
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main())

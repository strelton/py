#!/usr/bin/env python3
import argparse
import ast
import json
import re
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
WORKBOOK = ROOT / "STRELTON_PY_ULTIMATE_SDK_WORKBOOK.txt"
RUNTIME = ROOT / "packages" / "strelton" / "src" / "strelton"
OUT_JSON = ROOT / "docs" / "workbook" / "EVIDENCE" / "scorecard" / "scorecard.json"
OUT_MD = ROOT / "docs" / "workbook" / "SCORECARD.md"

CATEGORY_NAMES = {
    "E": "errors",
    "C": "context",
    "T": "tracing",
    "L": "logs",
    "M": "metrics",
    "H": "runtime_health",
    "S": "sessions",
    "J": "jobs",
    "F": "feature_flags",
    "A": "ai_ml_gpu",
    "X": "security_posture",
    "D": "data_stores",
    "Q": "privacy",
    "N": "transport_persistence",
    "P": "profiling",
}


def count_public_symbols(root: Path) -> int:
    total = 0
    for path in sorted(root.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                if not node.name.startswith("_"):
                    total += 1
            elif isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name) and not target.id.startswith("_"):
                        total += 1
            elif (
                isinstance(node, ast.AnnAssign)
                and isinstance(node.target, ast.Name)
                and not node.target.id.startswith("_")
            ):
                total += 1
    return total


def build() -> dict[str, Any]:
    text = WORKBOOK.read_text(encoding="utf-8")
    capability_pattern = r"\bPCAP-([A-Z])(\d{2})\b"
    capability_ids = sorted(
        {f"{letter}{number}" for letter, number in re.findall(capability_pattern, text)}
    )
    drill_pattern = r"\bD-([A-Z]+)-(\d{3})\b"
    drill_ids = sorted(
        {f"{family}-{number}" for family, number in re.findall(drill_pattern, text)}
    )
    plan_ids = sorted({f"P-{number}" for number in re.findall(r"\bP-(\d{3})\b", text)})
    by_category = Counter(capability_id[0] for capability_id in capability_ids)
    return {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "catalog": {
            "capabilities_total": len(capability_ids),
            "capabilities_by_category": {
                CATEGORY_NAMES.get(letter, letter): count
                for letter, count in sorted(by_category.items())
            },
            "drills_total": len(drill_ids),
            "plan_items_total": len(plan_ids),
        },
        "implemented": {
            "public_symbols": count_public_symbols(RUNTIME),
        },
        "sentry_baseline": None,
        "notes": [
            "Sentry baseline recorded in EVIDENCE/comparison/baseline/SENTRY.md (P-008 complete).",
            "Implemented public symbols is a lower-bound proxy, not a capability count.",
        ],
    }


def render_markdown(data: dict[str, Any]) -> str:
    lines = [
        "# SCORECARD",
        "",
        f"Generated: {data['generated_at']}",
        "",
        "## Catalog (from the workbook)",
        "",
        "| Metric | Count |",
        "|---|---|",
        f"| Capabilities (PCAP ids) | {data['catalog']['capabilities_total']} |",
        f"| Drills (D-* ids) | {data['catalog']['drills_total']} |",
        f"| Plan items (P-* ids) | {data['catalog']['plan_items_total']} |",
        "",
        "### Capabilities by category",
        "",
        "| Category | Count |",
        "|---|---|",
    ]
    for name, count in data["catalog"]["capabilities_by_category"].items():
        lines.append(f"| {name} | {count} |")
    lines += [
        "",
        "## Implemented",
        "",
        "| Metric | Value |",
        "|---|---|",
        f"| Public symbols in runtime package | {data['implemented']['public_symbols']} |",
        "",
        "## Sentry baseline",
        "",
        "Recorded in `EVIDENCE/comparison/baseline/SENTRY.md`: Sentry 3.1.0 wheel, "
        "sha256 and commit `5f9ef55`.",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="scorecard")
    parser.add_argument("--json", default=str(OUT_JSON))
    parser.add_argument("--markdown", default=str(OUT_MD))
    args = parser.parse_args(argv)
    data = build()
    json_path = Path(args.json)
    md_path = Path(args.markdown)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    md_path.write_text(render_markdown(data), encoding="utf-8")
    print(
        "scorecard: "
        f"{data['catalog']['capabilities_total']} capabilities, "
        f"{data['catalog']['drills_total']} drills, "
        f"{data['implemented']['public_symbols']} implemented symbols"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

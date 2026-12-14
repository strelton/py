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
RUNTIME = ROOT / "packages" / "strelton"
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




def count_registered_drills() -> int:
    tree = ast.parse((ROOT / "tools" / "drillkit" / "__main__.py").read_text(encoding="utf-8"))
    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        for target in node.targets:
            if (
                isinstance(target, ast.Name)
                and target.id == "REGISTRY"
                and isinstance(node.value, ast.Dict)
            ):
                return sum(
                    1
                    for key in node.value.keys
                    if isinstance(key, ast.Constant) and isinstance(key.value, str)
                )
    return 0


def count_done_plan_items() -> int:
    text = (ROOT / "docs" / "workbook" / "PROGRESS.md").read_text(encoding="utf-8")
    return len(re.findall(r"^\| P-\d{3} \|.*\| done \|", text, re.MULTILINE))


def sentry_baseline() -> dict[str, Any]:
    path = (
        ROOT
        / "docs"
        / "workbook"
        / "EVIDENCE"
        / "comparison"
        / "baseline"
        / "SENTRY.md"
    )
    text = path.read_text(encoding="utf-8")
    blocks = [
        json.loads(match.group(0))
        for match in re.finditer(
            r'\{\s*"capture_1000_ms".*?\}', text, re.DOTALL
        )
    ]
    by_name = {block["name"]: block for block in blocks}
    if "sentry" not in by_name or "strelton" not in by_name:
        return {"source": str(path.relative_to(ROOT)), "available": False}
    interpreter = re.search(r"Run ([0-9-]+) on (CPython [0-9.]+)\.", text)
    commit = re.search(r"git rev-parse --short HEAD\n([0-9a-f]+)", text)
    wheel = re.search(r"Wheel: `([^`]+)`, (\d+) KiB", text)
    sha256 = re.search(r"\n([0-9a-f]{64})\n", text)
    metrics = [
        ("import_ms", "import"),
        ("rss_delta_kb", "rss_delta"),
        ("init_ms", "init"),
        ("capture_1000_ms", "capture_1000"),
    ]
    comparison: dict[str, Any] = {}
    for key, label in metrics:
        sentry_value = float(by_name["sentry"][key])
        strelton_value = float(by_name["strelton"][key])
        if sentry_value < strelton_value:
            better = "sentry"
        elif strelton_value < sentry_value:
            better = "strelton"
        else:
            better = "tie"
        comparison[label] = {
            "sentry": sentry_value,
            "strelton": strelton_value,
            "ratio": round(strelton_value / sentry_value, 4)
            if sentry_value
            else None,
            "better": better,
        }
    return {
        "source": str(path.relative_to(ROOT)),
        "available": True,
        "run_date": interpreter.group(1) if interpreter else "",
        "interpreter": interpreter.group(2) if interpreter else "",
        "commit": commit.group(1) if commit else "",
        "wheel": {
            "name": wheel.group(1) if wheel else "",
            "kib": int(wheel.group(2)) if wheel else 0,
            "sha256": sha256.group(1) if sha256 else "",
        },
        "sentry": by_name["sentry"],
        "strelton": by_name["strelton"],
        "comparison": comparison,
    }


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
        "executed": {
            "registered_drills": count_registered_drills(),
            "done_plan_items": count_done_plan_items(),
        },
        "sentry_baseline": sentry_baseline(),
        "notes": [
            "Sentry baseline recorded in EVIDENCE/comparison/baseline/SENTRY.md (P-008 complete).",
            "Implemented public symbols is a lower-bound proxy, not a capability count.",
            "The Sentry comparison is a single-run harness, not a statistical benchmark.",
            "Init and capture configurations differ; read those rows as directional only.",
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
    executed = data.get("executed", {})
    lines += [
        "",
        "## Implemented",
        "",
        "| Metric | Value |",
        "|---|---|",
        f"| Public symbols in runtime package | {data['implemented']['public_symbols']} |",
        f"| Registered drills | {executed.get('registered_drills', 0)} |",
        f"| Done plan items | {executed.get('done_plan_items', 0)} |",
        "",
        "## Sentry baseline",
        "",
    ]
    baseline = data.get("sentry_baseline") or {}
    if baseline.get("available"):
        sentry = baseline["sentry"]
        strelton = baseline["strelton"]
        lines += [
            f"Source: `{baseline['source']}`. Run {baseline['run_date']} on "
            f"{baseline['interpreter']}. Commit `{baseline['commit']}`. "
            f"Wheel `{baseline['wheel']['name']}` "
            f"({baseline['wheel']['kib']} KiB).",
            "",
            f"| Metric | Sentry {sentry['version']} | Strelton {strelton['version']} "
            "| Strelton / Sentry | Better |",
            "|---|---|---|---|---|",
        ]
        for key, label, unit in [
            ("import", "Import", "ms"),
            ("rss_delta", "RSS delta", "KiB"),
            ("init", "Init", "ms"),
            ("capture_1000", "Capture 1000", "ms"),
        ]:
            row = baseline["comparison"][key]
            ratio = row["ratio"]
            ratio_text = "—" if ratio is None else f"{ratio:.3f}x"
            lines.append(
                f"| {label} | {row['sentry']:,.1f} {unit} "
                f"| {row['strelton']:,.1f} {unit} | {ratio_text} "
                f"| {row['better'].title()} |"
            )
        lines += [
            "",
            "Single-run harness. Init and capture configurations differ; read "
            "those rows as directional only.",
            "",
        ]
    else:
        lines += ["Baseline unavailable.", ""]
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

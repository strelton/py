from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from strelton.ops.verify import run_verify

ROOT = Path(__file__).resolve().parents[1]


def test_verify_pipeline_reports_every_stage():
    result = run_verify(timeout=2.0)
    assert result["ok"] is True
    stages = {stage["stage"]: stage for stage in result["stages"]}
    assert set(stages) == {
        "config",
        "init",
        "error",
        "message",
        "log",
        "metric",
        "trace",
        "transport",
    }
    assert all(stage["ok"] for stage in stages.values())
    assert result["events"] >= 6


def test_verify_reports_framework_stage():
    result = run_verify(framework="flask", timeout=2.0)
    stages = {stage["stage"]: stage for stage in result["stages"]}
    assert "framework" in stages
    assert stages["framework"]["ok"] is True
    assert result["framework"] == "flask"


def test_verify_rejects_invalid_dsn_before_init():
    result = run_verify("not-a-dsn")
    assert result["ok"] is False
    assert [stage["stage"] for stage in result["stages"]] == ["config"]
    assert result["stages"][0]["ok"] is False


def test_verify_rejects_unsupported_framework():
    result = run_verify(framework="unknown-framework")
    stages = {stage["stage"]: stage for stage in result["stages"]}
    assert stages["framework"]["ok"] is False
    assert "choose one of" in stages["framework"]["fix"]


def test_verify_cli_json_and_exit_code():
    result = subprocess.run(
        [sys.executable, "-m", "strelton", "--json", "verify"],
        cwd=ROOT,
        env={"PYTHONPATH": str(ROOT / "packages")},
        text=True,
        capture_output=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["ok"] is True


def test_verify_cli_human_output_and_failure_exit_code():
    result = subprocess.run(
        [sys.executable, "-m", "strelton", "verify", "--dsn", "not-a-dsn"],
        cwd=ROOT,
        env={"PYTHONPATH": str(ROOT / "packages")},
        text=True,
        capture_output=True,
        check=False,
    )
    assert result.returncode == 1
    assert "[FAIL] config:" in result.stdout
    assert "fix:" in result.stdout
    assert result.stdout.rstrip().endswith("FAIL")

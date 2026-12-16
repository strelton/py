from __future__ import annotations

import json
import subprocess
import sys


def _run_canary() -> dict:
    result = subprocess.run(
        [sys.executable, "tools/canary.py"],
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    )
    return json.loads(result.stdout)


def test_canary_emits_expected_event():
    assert _run_canary()["ok"] is True


def test_canary_runs_eight_deterministic_profiles():
    first = _run_canary()
    second = _run_canary()
    assert first["canaries"] == 8
    assert first["digest"] == second["digest"]
    assert len(first["digest"]) == 64

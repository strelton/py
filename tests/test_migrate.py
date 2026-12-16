from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from strelton.ops.migrate import run_migration

ROOT = Path(__file__).resolve().parents[1]


def test_sentry_migration_preview_is_non_destructive(tmp_path):
    app = tmp_path / "app.py"
    original = (
        "import sentry_sdk\n"
        "sentry_sdk.init(dsn='https://example.invalid/1')\n"
        "sentry_sdk.capture_message('hello')\n"
    )
    app.write_text(original, encoding="utf-8")
    result = run_migration(tmp_path)
    assert result["ok"] is True
    assert result["mode"] == "preview"
    entry = result["files"][0]
    assert entry["path"] == "app.py"
    assert len(entry["matches"]) == 3
    assert "import strelton" in entry["diff"]
    assert "strelton.init" in entry["diff"]
    assert app.read_text(encoding="utf-8") == original


def test_sentry_migration_apply_creates_backup(tmp_path):
    app = tmp_path / "app.py"
    app.write_text(
        "from sentry_sdk import init, capture_exception\n"
        "init(dsn='https://example.invalid/1')\n",
        encoding="utf-8",
    )
    result = run_migration(tmp_path, apply=True)
    assert result["ok"] is True
    assert result["applied"] == ["app.py"]
    assert "sentry_sdk" not in app.read_text(encoding="utf-8")
    assert "from strelton import init, capture_exception" in app.read_text(
        encoding="utf-8"
    )
    backup = tmp_path / "app.py.strelton.bak"
    assert backup.exists()
    assert "from sentry_sdk import" in backup.read_text(encoding="utf-8")


def test_sentry_migration_flags_unsupported_surfaces(tmp_path):
    app = tmp_path / "app.py"
    app.write_text(
        "import sentry_sdk\n"
        "from sentry_sdk.integrations.django import DjangoIntegration\n"
        "sentry_sdk.profiler.start_profiler()\n",
        encoding="utf-8",
    )
    result = run_migration(tmp_path, apply=True)
    assert result["ok"] is False
    assert result["unsupported_files"] == ["app.py"]
    assert "sentry_sdk.profiler" in result["files"][0]["unsupported"]
    assert "sentry_sdk.integrations" in result["files"][0]["unsupported"]
    assert result["files"][0]["applied"] is False
    assert "sentry_sdk" in app.read_text(encoding="utf-8")


def test_sentry_migration_cli_json(tmp_path):
    app = tmp_path / "app.py"
    app.write_text("import sentry_sdk\n", encoding="utf-8")
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "strelton",
            "--json",
            "migrate",
            "from-sentry",
            "--root",
            str(tmp_path),
        ],
        cwd=ROOT,
        env={"PYTHONPATH": str(ROOT / "packages")},
        text=True,
        capture_output=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["ok"] is True
    assert payload["files"][0]["path"] == "app.py"

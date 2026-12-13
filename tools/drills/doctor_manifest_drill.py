import contextlib
import io
import json
import os
import sys
import tempfile
from pathlib import Path

from strelton import cli
from strelton.config import Config
from strelton.doctor import run_doctor
from strelton.manifest import data_manifest

KEY = "bra_test_" + "d" * 24


def main() -> int:
    checks: dict[str, bool] = {}
    env = {
        "STRELTON_DSN": f"http://{KEY}@127.0.0.1:9/demo",
        "STRELTON_ENVIRONMENT": "staging",
    }
    report = run_doctor(env=env)
    checks["doctor"] = (
        report.get("ok") is True
        and report.get("issues") == []
        and report.get("checks", {}).get("import_gate") is True
        and report.get("checks", {}).get("dsn_present") is True
        and KEY not in json.dumps(report)
    )
    checks["doctor_facts"] = (
        isinstance(report.get("checks", {}).get("python"), str)
        and isinstance(report.get("checks", {}).get("free_threaded"), bool)
        and isinstance(report.get("checks", {}).get("frameworks"), list)
        and report.get("checks", {}).get("process_model") in {
            "single",
            "prefork",
            "container",
            "serverless",
        }
    )
    checks["fingerprint"] = (
        isinstance(report.get("checks", {}).get("key_fingerprint"), str)
        and len(report["checks"]["key_fingerprint"]) == 16
    )
    outdated = run_doctor(env={**env, "STRELTON_LATEST_VERSION": "99.0.0"})
    checks["outdated"] = outdated["checks"]["outdated_sdk"] == "outdated"

    with tempfile.TemporaryDirectory() as directory:
        fake = Path(directory) / "strelton"
        fake.mkdir()
        (fake / "__init__.py").write_text("", encoding="utf-8")
        sys.path.insert(0, directory)
        try:
            duplicate = run_doctor(env=env)
        finally:
            sys.path.remove(directory)
        checks["duplicate"] = bool(duplicate["checks"]["duplicate_sdk"])

    manifest = data_manifest(
        env={
            **env,
            "STRELTON_TRACING": "1",
            "STRELTON_PROFILING": "1",
            "STRELTON_PERF": "observe",
        }
    )
    capabilities = {item["name"]: item for item in manifest["capabilities"]}
    checks["manifest"] = (
        manifest.get("sdk") == "strelton-python"
        and capabilities["errors"]["enabled"] is True
        and capabilities["tracing"]["enabled"] is True
        and capabilities["profiling"]["enabled"] is True
        and capabilities["performance"]["enabled"] is True
        and capabilities["source_context"]["enabled"] is False
        and capabilities["locals"]["enabled"] is False
        and manifest.get("privacy", {}).get("locals_default") is False
        and KEY not in json.dumps(manifest)
    )
    direct = Config.from_environment(env)
    checks["config_manifest"] = data_manifest(direct)["environment"] == "staging"

    with tempfile.TemporaryDirectory() as directory:
        old = dict(os.environ)
        try:
            os.environ.update(env)
            os.environ["STRELTON_CONFIG_DIR"] = directory
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                code = cli.main(["--json", "manifest"])
            payload = json.loads(output.getvalue())
            checks["cli_manifest"] = (
                code == 0
                and payload.get("ok") is True
                and len(payload.get("manifest", {}).get("capabilities", [])) > 0
                and KEY not in output.getvalue()
            )
            doctor_output = io.StringIO()
            with contextlib.redirect_stdout(doctor_output):
                doctor_code = cli.main(["--json", "doctor"])
            doctor_payload = json.loads(doctor_output.getvalue())
            checks["cli_doctor"] = (
                doctor_code == 0
                and doctor_payload.get("ok") is True
                and KEY not in doctor_output.getvalue()
            )
        finally:
            os.environ.clear()
            os.environ.update(old)

    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from ingest.simulator import IngestServer

from strelton.connection import key_fingerprint

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "packages" / "strelton" / "src"
KEY = "bra_test_" + "f" * 24


def _run(env, *args):
    completed = subprocess.run(
        [sys.executable, "-m", "strelton.cli", "--json", *args],
        capture_output=True,
        text=True,
        env=env,
        timeout=30,
        check=False,
    )
    payload = json.loads(completed.stdout) if completed.stdout.strip() else {}
    return completed, payload


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ)
        env["PYTHONPATH"] = os.pathsep.join(
            [str(SRC), env.get("PYTHONPATH", "")]
        )
        env["STRELTON_CONFIG_DIR"] = tmp
        env.pop("STRELTON_DSN", None)
        env.pop("STRELTON_KEY", None)
        env.pop("STRELTON_API_TOKEN", None)
        login, login_payload = _run(
            env, "login", "--token", KEY, "--project", "demo"
        )
        credentials_path = Path(tmp) / "credentials.json"
        credentials = json.loads(credentials_path.read_text())
        credentials_mode = credentials_path.stat().st_mode & 0o777
        login_ok = (
            login.returncode == 0
            and login_payload.get("authenticated") is True
            and login_payload.get("key_fingerprint") == key_fingerprint(KEY)
            and KEY not in login.stdout + login.stderr
            and credentials.get("token") == KEY
            and credentials_mode == 0o600
        )
        whoami, whoami_payload = _run(env, "whoami")
        whoami_ok = (
            whoami.returncode == 0
            and whoami_payload.get("authenticated") is True
            and whoami_payload.get("key_fingerprint") == key_fingerprint(KEY)
            and KEY not in whoami.stdout + whoami.stderr
        )
        server = IngestServer().start()
        try:
            dsn = f"http://{KEY}@127.0.0.1:{server.port}/demo"
            init, init_payload = _run(
                env,
                "init",
                "--dsn",
                dsn,
                "--environment",
                "staging",
                "--release",
                "1.0",
            )
            config_path = Path(tmp) / "config.json"
            config_mode = (
                config_path.stat().st_mode & 0o777 if config_path.exists() else 0
            )
            init_ok = (
                init.returncode == 0
                and init_payload.get("initialized") is True
                and init_payload.get("connection", {}).get("project") == "demo"
                and KEY not in init.stdout + init.stderr
                and config_mode == 0o600
            )
            show, show_payload = _run(env, "config", "show")
            show_ok = (
                show.returncode == 0
                and show_payload.get("config", {})
                .get("connection", {})
                .get("project")
                == "demo"
                and KEY not in show.stdout + show.stderr
            )
            doctor, doctor_payload = _run(env, "doctor")
            doctor_ok = (
                doctor.returncode == 0
                and doctor_payload.get("ok") is True
                and doctor_payload.get("checks", {}).get("import_gate") is True
                and KEY not in doctor.stdout + doctor.stderr
            )
            send, send_payload = _run(
                env,
                "send-event",
                "--dsn",
                dsn,
                "--message",
                "cli event",
                "--mode",
                "inline",
            )
            received = server.requests()
            send_ok = (
                send.returncode == 0
                and send_payload.get("sent") is True
                and any(
                    request["payload"].get("message") == "cli event"
                    for request in received
                )
                and KEY not in send.stdout + send.stderr
            )
        finally:
            server.stop()
        with tempfile.TemporaryDirectory() as bad_tmp:
            bad_env = dict(env)
            bad_env["STRELTON_CONFIG_DIR"] = bad_tmp
            bad, _ = _run(bad_env, "login", "--token", "nope")
            bad_ok = (
                bad.returncode == 2
                and "invalid token" in bad.stderr
                and not (Path(bad_tmp) / "credentials.json").exists()
            )
        with tempfile.TemporaryDirectory() as empty_tmp:
            empty_env = dict(env)
            empty_env["STRELTON_CONFIG_DIR"] = empty_tmp
            missing, _ = _run(empty_env, "whoami")
            missing_ok = (
                missing.returncode == 2 and "not logged in" in missing.stderr
            )
        checks = {
            "login": login_ok,
            "whoami": whoami_ok,
            "init": init_ok,
            "config": show_ok,
            "doctor": doctor_ok,
            "send": send_ok,
            "bad_login": bad_ok,
            "missing": missing_ok,
            "json": isinstance(json.dumps(received), str),
        }
        print(json.dumps(checks, sort_keys=True))
        return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())

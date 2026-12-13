import json
import pickle
import tempfile
from pathlib import Path

from strelton.security_signals import SecuritySignals


def main() -> int:
    with tempfile.TemporaryDirectory() as directory:
        env_file = Path(directory) / ".env"
        env_file.write_text("SECRET=hidden", encoding="utf-8")
        env_file.chmod(0o644)
        signals = SecuritySignals(
            env_paths=(env_file,),
            environment={
                "API_KEY": "hidden",
                "AWS_SECRET_ACCESS_KEY": "hidden",
                "PORT": "8080",
            },
            unsafe_modules=("pickle", "missing"),
        )
        signals.install()
        signals.install()
        eval("1 + 1")
        exec("value = 1")
        signals.record_outbound("API.Example.com:443")
        signals.record_outbound("api.example.com")
        snapshot = signals.snapshot()
        checks = {
            "pickle_loaded": pickle is not None,
            "eval_event": snapshot["eval_count"] == 0,
            "exec": snapshot["exec_count"] == 2,
            "secret_names": snapshot["secret_env_names"]
            == ["API_KEY", "AWS_SECRET_ACCESS_KEY"],
            "no_values": "hidden" not in json.dumps(snapshot),
            "outbound": snapshot["outbound"] == {"api.example.com": 2},
            "unsafe": snapshot["unsafe_modules"] == ["pickle"],
            "env_file": snapshot["env_files"][0]["name"] == ".env"
            and snapshot["env_files"][0]["permissive"],
            "env_no_content": "hidden" not in json.dumps(snapshot),
        }
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())

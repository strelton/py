import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import types
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from strelton import cli
from strelton.explain import explain_event, explain_text
from strelton.inventory import ImportSnapshot, ImportTimer, import_inventory


def main() -> int:
    checks: dict[str, bool] = {}
    event = {
        "event_id": "evt_1",
        "event_type": "exception",
        "type": "exception",
        "message": "boom",
        "sdk": {"name": "strelton"},
        "scope": {"user": {"id": "[Filtered]"}},
        "context": {"password": "[Filtered]", "long": "__truncated__"},
        "frames": [{"module": "app", "function": "view", "in_app": True}],
        "sampled": False,
        "dedupe": {"fingerprint": "abc123", "suppressed": 2},
    }
    explanation = explain_event(event, sample_rate=0.25)
    checks["explain"] = (
        explanation["event_id"] == "evt_1"
        and explanation["built"]["scope_keys"] == ["user"]
        and explanation["redaction"]["filtered"] == 2
        and explanation["redaction"]["truncated"] == 1
        and "scope.user.id" in explanation["redaction"]["filtered_fields"]
        and explanation["sampling"]["sampled"] is False
        and explanation["grouping"]["fingerprint"] == "abc123"
        and explanation["grouping"]["suppressed"] == 2
    )
    text = explain_text(explanation)
    checks["text"] = "evt_1" in text and "Redaction" in text and "abc123" in text

    with ImportTimer() as timer:
        __import__("colorsys")

    inventory = import_inventory(timer)
    checks["inventory"] = (
        isinstance(inventory["slow_imports"], list)
        and any(
            item["module"] == "colorsys" for item in inventory["slow_imports"]
        )
        and isinstance(inventory["loaded_distributions"], list)
        and inventory["metadata_available"] is True
        and inventory["module_count"] > 0
    )

    snapshot = ImportSnapshot()
    sys.modules["strelton_snapshot_probe"] = types.ModuleType(
        "strelton_snapshot_probe"
    )
    checks["snapshot"] = (
        "strelton_snapshot_probe" in snapshot.new_modules()
        and "new_modules" in snapshot.report()
    )
    del sys.modules["strelton_snapshot_probe"]

    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "event.json"
        path.write_text(json.dumps(event), encoding="utf-8")
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = cli.main(["--json", "explain", "--file", str(path)])
        payload = json.loads(output.getvalue())
        checks["cli_explain"] = (
            code == 0
            and payload["ok"] is True
            and payload["explanation"]["event_id"] == "evt_1"
            and "Redaction" in payload["text"]
        )
        inventory_output = io.StringIO()
        with contextlib.redirect_stdout(inventory_output):
            inventory_code = cli.main(["--json", "deps", "inventory"])
        inventory_payload = json.loads(inventory_output.getvalue())
        checks["cli_inventory"] = (
            inventory_code == 0
            and inventory_payload["ok"] is True
            and "loaded_distributions" in inventory_payload["inventory"]
        )

        seen: list[dict[str, Any]] = []

        class EventHandler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                seen.append(
                    {
                        "path": self.path,
                        "auth": self.headers.get("Authorization"),
                    }
                )
                body = json.dumps(event).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, fmt: str, *args: Any) -> None:
                return

        server = ThreadingHTTPServer(("127.0.0.1", 0), EventHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            remote_output = io.StringIO()
            with contextlib.redirect_stdout(remote_output):
                remote_code = cli.main(
                    [
                        "--json",
                        "explain",
                        "evt_1",
                        "--remote",
                        "--url",
                        f"http://127.0.0.1:{server.server_port}",
                        "--token",
                        "test-token",
                    ]
                )
        finally:
            server.shutdown()
            server.server_close()
        remote_payload = json.loads(remote_output.getvalue())
        checks["remote_explain"] = (
            remote_code == 0
            and remote_payload["ok"] is True
            and remote_payload["explanation"]["event_id"] == "evt_1"
            and seen == [{"path": "/events/evt_1", "auth": "Bearer test-token"}]
            and "test-token" not in remote_output.getvalue()
        )

        hook_path = Path(directory) / "importtime.json"
        env = dict(os.environ)
        env["STRELTON_IMPORTTIME_PATH"] = str(hook_path)
        script = (
            "import strelton; "
            "strelton.init('http://bra_test_"
            + "i" * 24
            + "@127.0.0.1:9/demo', mode='inline'); "
            "strelton.close()"
        )
        completed = subprocess.run(
            [sys.executable, "-c", script],
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
        )
        hook_payload = (
            json.loads(hook_path.read_text(encoding="utf-8"))
            if hook_path.is_file()
            else {}
        )
        checks["startup_hook"] = (
            completed.returncode == 0
            and hook_payload.get("module_count", 0) > 0
            and isinstance(hook_payload.get("new_modules"), list)
        )

    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())

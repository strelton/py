import contextlib
import io
import json
import os
import stat
import sys
import tempfile
import threading
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from strelton import cli
from strelton.source_context import (
    LocalsPolicy,
    SourceContextPolicy,
    capture_frame_context,
    capture_locals,
    capture_source_context,
    create_source_bundle,
)


def _frame() -> Any:
    safe = 42
    unknown = object()
    password = "hunter2"
    _ = (safe, unknown, password)
    return sys._getframe()


def main() -> int:
    checks: dict[str, bool] = {}
    frame = _frame()
    checks["off_by_default"] = (
        capture_locals(frame) == {}
        and capture_source_context(frame) == {}
        and capture_frame_context(frame) == {}
    )

    locals_result = capture_locals(
        frame,
        LocalsPolicy(
            enabled=True,
            allowlist=("safe", "unknown", "missing"),
        ),
    )
    unknown = locals_result.get("unknown", {})
    checks["locals"] = (
        locals_result.get("safe") == 42
        and "missing" not in locals_result
        and isinstance(unknown, dict)
        and "0x" not in json.dumps(unknown)
        and "object at" not in json.dumps(unknown)
        and "password" not in locals_result
    )

    source = capture_source_context(
        frame,
        SourceContextPolicy(enabled=True, context_lines=2, max_lines=4),
    )
    checks["source"] = (
        source.get("function") == "_frame"
        and bool(source.get("lines"))
        and all(
            isinstance(line.get("number"), int)
            and isinstance(line.get("text"), str)
            for line in source.get("lines", [])
        )
        and "hunter2" not in json.dumps(source)
    )
    context = capture_frame_context(
        frame,
        locals_policy=LocalsPolicy(enabled=True, allowlist=("safe",)),
        source_policy=SourceContextPolicy(enabled=True),
    )
    checks["combined"] = (
        context.get("locals", {}).get("safe") == 42
        and "source" in context
    )
    no_line = SimpleNamespace(
        f_code=SimpleNamespace(co_filename=__file__, co_name="no_line"),
        f_lineno=None,
    )
    guarded = capture_source_context(no_line, SourceContextPolicy(enabled=True))
    checks["none_lineno"] = (
        guarded.get("lineno") == 1 and bool(guarded.get("lines"))
    )

    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        app = root / "app"
        app.mkdir()
        (app / "main.py").write_text(
            'password = "hunter2"\nprint("hello")\n',
            encoding="utf-8",
        )
        (app / "util.py").write_text("VALUE = 1\n", encoding="utf-8")
        (app / "__pycache__").mkdir()
        (app / "__pycache__" / "main.py").write_text("x = 1\n")
        (app / ".venv").mkdir()
        (app / ".venv" / "lib.py").write_text("y = 1\n")
        (app / "notes.txt").write_text("not source\n")
        output = root / "bundle.zip"
        result = create_source_bundle([app], output)
        names = set(result.files)
        checks["bundle"] = (
            names == {"main.py", "util.py"}
            and result.bytes_written > 0
            and stat.S_IMODE(output.stat().st_mode) == 0o600
        )
        with zipfile.ZipFile(output) as bundle:
            checks["bundle_content"] = set(bundle.namelist()) == names

        cli_output = io.StringIO()
        with contextlib.redirect_stdout(cli_output):
            code = cli.main(
                [
                    "--json",
                    "sourcebundle",
                    "--path",
                    str(app),
                    "--output",
                    str(root / "cli.zip"),
                ]
            )
        payload = json.loads(cli_output.getvalue())
        checks["cli"] = (
            code == 0
            and payload.get("ok") is True
            and payload.get("files") == 2
        )

        cli_error = io.StringIO()
        with contextlib.redirect_stderr(cli_error):
            upload_code = cli.main(
                [
                    "--json",
                    "sourcebundle",
                    "--path",
                    str(app),
                    "--output",
                    str(root / "upload.zip"),
                    "--upload",
                ]
            )
        checks["upload_guard"] = (
            upload_code == 2
            and "token" in cli_error.getvalue()
        )

        uploads: list[dict[str, Any]] = []

        class UploadHandler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                length = int(self.headers.get("Content-Length", "0"))
                uploads.append(
                    {
                        "path": self.path,
                        "auth": self.headers.get("Authorization"),
                        "body": self.rfile.read(length),
                    }
                )
                self.send_response(202)
                self.send_header("Content-Length", "0")
                self.end_headers()

            def log_message(self, fmt: str, *args: Any) -> None:
                return

        upload_server = ThreadingHTTPServer(("127.0.0.1", 0), UploadHandler)
        thread = threading.Thread(target=upload_server.serve_forever, daemon=True)
        thread.start()
        saved_token = os.environ.get("STRELTON_API_TOKEN")
        os.environ["STRELTON_API_TOKEN"] = "test-token"
        upload_output = io.StringIO()
        try:
            with contextlib.redirect_stdout(upload_output):
                upload_ok = cli.main(
                    [
                        "--json",
                        "sourcebundle",
                        "--path",
                        str(app),
                        "--output",
                        str(root / "upload-ok.zip"),
                        "--upload",
                        "--url",
                        f"http://127.0.0.1:{upload_server.server_port}",
                    ]
                )
        finally:
            upload_server.shutdown()
            upload_server.server_close()
            if saved_token is None:
                os.environ.pop("STRELTON_API_TOKEN", None)
            else:
                os.environ["STRELTON_API_TOKEN"] = saved_token
        upload_payload = json.loads(upload_output.getvalue())
        checks["upload"] = (
            upload_ok == 0
            and upload_payload.get("status") == 202
            and len(uploads) == 1
            and uploads[0]["path"] == "/source-bundles"
            and uploads[0]["auth"] == "Bearer test-token"
            and zipfile.ZipFile(io.BytesIO(uploads[0]["body"])).namelist()
            == ["main.py", "util.py"]
        )

    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())

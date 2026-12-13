import contextlib
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from typing import Any

from ingest.simulator import IngestServer

from strelton.launchers import detect_launcher

KEY = "bra_test_" + "n" * 24

WSGI_APP = '''\
import os
import strelton
_INITIALIZED = False
def app(environ, start_response):
    global _INITIALIZED
    if not _INITIALIZED:
        strelton.init(
            dsn=os.environ["DRILL_DSN"],
            mode=os.environ.get("DRILL_MODE", "thread"),
        )
        _INITIALIZED = True
    strelton.capture_message("launcher-wsgi", "info")
    strelton.flush(1.0)
    start_response("200 OK", [("Content-Type", "text/plain")])
    return [b"ok"]
'''

ASGI_APP = '''\
import os
import strelton
_INITIALIZED = False
async def app(scope, receive, send):
    global _INITIALIZED
    if scope["type"] != "http":
        return
    if not _INITIALIZED:
        strelton.init(dsn=os.environ["DRILL_DSN"], mode="thread")
        _INITIALIZED = True
    strelton.capture_message("launcher-asgi", "info")
    strelton.flush(1.0)
    await send({"type": "http.response.start", "status": 200, "headers": []})
    await send({"type": "http.response.body", "body": b"ok"})
'''


def main() -> int:
    checks: dict[str, bool] = {}
    checks["gunicorn_facts"] = _facts(
        [
            "gunicorn",
            "-w",
            "3",
            "-k",
            "gthread",
            "--threads",
            "4",
            "--preload",
            "--max-requests",
            "50",
            "-t",
            "30",
            "app:app",
        ],
        workers=3,
        threads=4,
        worker_class="gthread",
        preload=True,
        max_requests=50,
        timeout=30.0,
    )
    checks["uvicorn_facts"] = _facts(
        ["uvicorn", "app:app", "--workers", "2", "--reload"],
        workers=2,
        async_mode=True,
        preload=True,
    )
    checks["uwsgi_facts"] = _facts(
        [
            "uwsgi",
            "--processes",
            "2",
            "--threads",
            "8",
            "--lazy-apps",
            "--max-requests",
            "100",
            "--harakiri",
            "20",
        ],
        workers=2,
        threads=8,
        worker_class="threads",
        preload=False,
        lazy_apps=True,
        max_requests=100,
        timeout=20.0,
    )
    checks["uwsgi_no_threads"] = _facts(
        ["uwsgi", "-p", "2"],
        workers=2,
        threads=1,
        worker_class="sync",
    )
    checks["hypercorn_facts"] = _facts(
        ["hypercorn", "app:app", "--workers", "2", "--graceful-timeout", "15"],
        workers=2,
        async_mode=True,
        timeout=15.0,
    )
    checks["daphne_facts"] = _facts(
        ["daphne", "-p", "8000", "app:app"],
        workers=1,
        async_mode=True,
    )
    checks["env_detection"] = (
        detect_launcher(["python", "x"], {"GUNICORN_CMD_ARGS": "--workers 2"}) is not None
        and detect_launcher(["python", "x"], {"UWSGI_ORIGINAL_CMD": "uwsgi"}) is not None
        and detect_launcher(["python", "x"], {}) is None
    )

    server = IngestServer().start()
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        (root / "launcher_wsgi.py").write_text(WSGI_APP, encoding="utf-8")
        (root / "launcher_asgi.py").write_text(ASGI_APP, encoding="utf-8")
        dsn = f"http://{KEY}@127.0.0.1:{server.port}/demo"
        env = {
            **os.environ,
            "DRILL_DSN": dsn,
            "PYTHONPATH": os.pathsep.join(
                [
                    str(root),
                    str(Path(__file__).resolve().parents[2] / "packages" / "strelton" / "src"),
                    os.environ.get("PYTHONPATH", ""),
                ]
            ),
            "PATH": os.pathsep.join(
                [os.path.expanduser("~/.local/bin"), os.environ.get("PATH", "")]
            ),
        }
        try:
            checks["real_gunicorn"] = _run_launcher(
                server,
                root,
                env,
                [
                    sys.executable,
                    "-m",
                    "gunicorn",
                    "-w",
                    "1",
                    "--threads",
                    "1",
                    "-b",
                    "127.0.0.1:{port}",
                    "launcher_wsgi:app",
                ],
                "launcher-wsgi",
            )
            checks["real_uvicorn"] = _run_launcher(
                server,
                root,
                env,
                [
                    sys.executable,
                    "-m",
                    "uvicorn",
                    "launcher_asgi:app",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    "{port}",
                    "--workers",
                    "1",
                    "--log-level",
                    "warning",
                ],
                "launcher-asgi",
            )
            checks["real_hypercorn"] = _run_launcher(
                server,
                root,
                env,
                [
                    sys.executable,
                    "-m",
                    "hypercorn",
                    "launcher_asgi:app",
                    "--bind",
                    "127.0.0.1:{port}",
                    "--workers",
                    "1",
                ],
                "launcher-asgi",
            )
            checks["real_daphne"] = _run_launcher(
                server,
                root,
                env,
                [
                    sys.executable,
                    "-m",
                    "daphne",
                    "-b",
                    "127.0.0.1",
                    "-p",
                    "{port}",
                    "launcher_asgi:app",
                ],
                "launcher-asgi",
            )
            uwsgi = shutil.which("uwsgi", path=env["PATH"])
            checks["uwsgi_available"] = bool(uwsgi)
            if uwsgi:
                checks["real_uwsgi_no_threads"] = _run_launcher(
                    server,
                    root,
                    {**env, "DRILL_MODE": "inline"},
                    [
                        uwsgi,
                        "--http",
                        "127.0.0.1:{port}",
                        "--module",
                        "launcher_wsgi:app",
                        "--master",
                        "--processes",
                        "1",
                        "--need-app",
                        "--die-on-term",
                    ],
                    "launcher-wsgi",
                )
                checks["real_uwsgi_threads"] = _run_launcher(
                    server,
                    root,
                    {**env, "DRILL_MODE": "thread"},
                    [
                        uwsgi,
                        "--http",
                        "127.0.0.1:{port}",
                        "--module",
                        "launcher_wsgi:app",
                        "--master",
                        "--processes",
                        "1",
                        "--threads",
                        "2",
                        "--enable-threads",
                        "--need-app",
                        "--die-on-term",
                    ],
                    "launcher-wsgi",
                )
        finally:
            server.stop()

    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


def _facts(argv: list[str], **expected: Any) -> bool:
    facts = detect_launcher(argv, {})
    if facts is None:
        return False
    return all(getattr(facts, key) == value for key, value in expected.items())


def _run_launcher(
    server: IngestServer,
    cwd: Path,
    env: dict[str, str],
    command: list[str],
    marker: str,
) -> bool:
    port = _free_port()
    argv = [part.replace("{port}", str(port)) for part in command]
    before = len(server.requests())
    process = subprocess.Popen(
        argv,
        cwd=str(cwd),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    try:
        if not _wait_ready(port, 15.0):
            return False
        if _get(port) != b"ok":
            return False
        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline:
            requests = server.requests()[before:]
            if any(request["payload"].get("message") == marker for request in requests):
                return True
            time.sleep(0.05)
        return False
    finally:
        _stop(process)


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _wait_ready(port: int, timeout: float) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            _get(port)
            return True
        except OSError:
            time.sleep(0.05)
    return False


def _get(port: int) -> bytes:
    with urllib.request.urlopen(
        f"http://127.0.0.1:{port}/launcher",
        timeout=2.0,
    ) as response:
        return response.read()


def _stop(process: subprocess.Popen[bytes]) -> None:
    if process.poll() is not None:
        return
    try:
        os.killpg(os.getpgid(process.pid), signal.SIGTERM)
    except ProcessLookupError:
        return
    try:
        process.wait(timeout=5.0)
    except subprocess.TimeoutExpired:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(os.getpgid(process.pid), signal.SIGKILL)
        process.wait(timeout=5.0)


if __name__ == "__main__":
    raise SystemExit(main())

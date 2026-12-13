#!/usr/bin/env python3
import argparse
import json
import secrets
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

FAULTS = ("ok", "status500", "status429", "slow", "close")
EVIDENCE_DIR = Path(__file__).resolve().parents[2] / "docs" / "workbook" / "EVIDENCE" / "ingest"


class Recorder:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.lock = threading.Lock()
        self.entries: list[dict[str, Any]] = []
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text("", encoding="utf-8")

    def record(self, entry: dict[str, Any]) -> int:
        with self.lock:
            entry["sequence"] = len(self.entries) + 1
            entry["received_at"] = time.time()
            self.entries.append(entry)
            with self.path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(entry, sort_keys=True) + "\n")
            return int(entry["sequence"])

    def snapshot(self) -> list[dict[str, Any]]:
        with self.lock:
            return list(self.entries)

    def count(self) -> int:
        with self.lock:
            return len(self.entries)


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request: Any, client_address: Any) -> None:
        error = sys.exc_info()[1]
        if isinstance(error, (BrokenPipeError, ConnectionResetError)):
            return
        super().handle_error(request, client_address)


class Handler(BaseHTTPRequestHandler):
    server_version = "StreltonIngest/0.1"

    def log_message(self, fmt: str, *args: object) -> None:
        return

    def _send(self, status: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, sort_keys=True).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        wire = getattr(self.server, "wire", "")
        if wire:
            self.send_header("X-Strelton-Wire", wire)
        self.end_headers()
        self.wfile.write(body)

    def _authorized(self) -> bool:
        return self.headers.get("X-Strelton-Token") == self.server.token

    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0]
        if path == "/__health":
            self._send(200, {"status": "ok"})
            return
        if path == "/__requests":
            if not self._authorized():
                self._send(403, {"error": "forbidden"})
                return
            self._send(200, {"count": self.server.recorder.count()})
            return
        self._send(404, {"error": "not found"})

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length)
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send(400, {"error": "invalid json"})
            return
        self.server.recorder.record(
            {
                "path": self.path,
                "payload": payload,
                "bytes": len(raw),
                "headers": {
                    key: (
                        "[Filtered]"
                        if key.lower()
                        in {"authorization", "cookie", "x-strelton-key"}
                        else value
                    )
                    for key, value in self.headers.items()
                },
            }
        )
        fault = self.server.fault
        if fault == "status500":
            self._send(500, {"error": "injected"})
        elif fault == "status429":
            self.send_response(429)
            self.send_header("Retry-After", "1")
            self.send_header("Content-Length", "0")
            self.end_headers()
        elif fault == "slow":
            time.sleep(self.server.slow_seconds)
            self._send(202, {"accepted": True})
        elif fault == "close":
            self.close_connection = True
            self.connection.close()
        else:
            self._send(202, {"accepted": True})


class IngestServer:
    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 0,
        record_path: Path | None = None,
        token: str | None = None,
        fault: str = "ok",
        slow_seconds: float = 2.0,
        wire: str = "",
    ) -> None:
        if fault not in FAULTS:
            raise ValueError(f"unknown fault {fault!r}")
        stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
        path = record_path or EVIDENCE_DIR / f"ingest-{stamp}-{secrets.token_hex(4)}.jsonl"
        self.recorder = Recorder(path)
        self.token = token or secrets.token_urlsafe(16)
        self.httpd = Server((host, port), Handler)
        self.httpd.recorder = self.recorder
        self.httpd.token = self.token
        self.httpd.fault = fault
        self.httpd.slow_seconds = slow_seconds
        self.httpd.wire = wire
        self._thread: threading.Thread | None = None

    @property
    def port(self) -> int:
        return int(self.httpd.server_address[1])

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def start(self) -> "IngestServer":
        self._thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self._thread.start()
        return self

    def stop(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()
        if self._thread is not None:
            self._thread.join(timeout=5)

    def set_fault(self, fault: str) -> None:
        if fault not in FAULTS:
            raise ValueError(f"unknown fault {fault!r}")
        self.httpd.fault = fault

    def requests(self) -> list[dict[str, Any]]:
        return self.recorder.snapshot()


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="ingest-simulator")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--fault", choices=FAULTS, default="ok")
    parser.add_argument("--record", default=None)
    args = parser.parse_args(argv)
    record_path = Path(args.record) if args.record else None
    server = IngestServer(
        host=args.host,
        port=args.port,
        fault=args.fault,
        record_path=record_path,
    ).start()
    print(json.dumps({"base_url": server.base_url, "token": server.token}, sort_keys=True))
    try:
        while True:
            time.sleep(1.0)
    except KeyboardInterrupt:
        server.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

#!/usr/bin/env python3
from __future__ import annotations

import argparse
import gzip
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
    def __init__(self, path: Path, deterministic: bool = False) -> None:
        self.path = path
        self.deterministic = deterministic
        self.lock = threading.Lock()
        self.entries: list[dict[str, Any]] = []
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text("", encoding="utf-8")

    def record(self, entry: dict[str, Any]) -> int:
        with self.lock:
            entry["sequence"] = len(self.entries) + 1
            entry["received_at"] = (
                float(entry["sequence"]) if self.deterministic else time.time()
            )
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
        if self.headers.get("Content-Encoding") == "gzip":
            try:
                raw = gzip.decompress(raw)
            except OSError:
                self._send(400, {"error": "invalid gzip"})
                return
        content_type = self.headers.get("Content-Type", "")
        if content_type.startswith("application/x-strelton-envelope"):
            try:
                items = _parse_envelope(raw)
            except (UnicodeDecodeError, json.JSONDecodeError, ValueError):
                self._send(400, {"error": "invalid envelope"})
                return
            if not items:
                self._send(400, {"error": "empty envelope"})
                return
            for item in items:
                self.server.recorder.record(
                    {
                        "path": self.path,
                        "payload": item,
                        "bytes": len(raw),
                        "envelope": True,
                        "headers": _headers(self.headers),
                    }
                )
        else:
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
                    "envelope": False,
                    "headers": _headers(self.headers),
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


def _headers(headers: Any) -> dict[str, str]:
    return {
        key: (
            "[Filtered]"
            if key.lower() in {"authorization", "cookie", "x-strelton-key"}
            else value
        )
        for key, value in headers.items()
    }


def _parse_envelope(raw: bytes) -> list[dict[str, Any]]:
    lines = raw.splitlines()
    if len(lines) < 3:
        return []
    items: list[dict[str, Any]] = []
    index = 1
    while index + 1 < len(lines):
        header = json.loads(lines[index].decode("utf-8"))
        index += 1
        length = header.get("length") if isinstance(header, dict) else None
        body = lines[index]
        index += 1
        if length is not None:
            body = body[: int(length)]
        item = json.loads(body.decode("utf-8"))
        if not isinstance(item, dict):
            raise ValueError("envelope item must be an object")
        items.append(item)
    return items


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
        deterministic: bool = False,
    ) -> None:
        if fault not in FAULTS:
            raise ValueError(f"unknown fault {fault!r}")
        if deterministic:
            path = record_path or EVIDENCE_DIR / "ingest-deterministic.jsonl"
        else:
            stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
            path = record_path or EVIDENCE_DIR / f"ingest-{stamp}-{secrets.token_hex(4)}.jsonl"
        self.recorder = Recorder(path, deterministic)
        self.token = token or (
            "deterministic-token" if deterministic else secrets.token_urlsafe(16)
        )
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

    def start(self) -> IngestServer:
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
    parser.add_argument("--deterministic", action="store_true")
    args = parser.parse_args(argv)
    record_path = Path(args.record) if args.record else None
    server = IngestServer(
        host=args.host,
        port=args.port,
        fault=args.fault,
        record_path=record_path,
        deterministic=args.deterministic,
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

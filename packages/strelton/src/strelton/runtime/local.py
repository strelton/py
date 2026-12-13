import ipaddress
import json
import secrets
import threading
import time
import uuid
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Optional, cast
from urllib.parse import parse_qs, urlparse

from strelton.ops.explain import explain_event

_ALLOWED_TYPES = {
    "event",
    "exception",
    "check_in",
    "transaction",
    "span",
    "log",
    "metric",
    "job",
    "session",
    "finding",
    "performance",
    "envelope",
}
_MAX_BODY = 1024 * 1024
_FAULTS = ("ok", "status500", "status429", "slow", "close")


def validate_payload(payload: Any) -> str:
    if not isinstance(payload, dict):
        return "payload must be an object"
    kind = payload.get("type")
    if not isinstance(kind, str) or not kind:
        return "payload type is required"
    if kind not in _ALLOWED_TYPES:
        return "payload type is not supported"
    if kind == "envelope":
        items = payload.get("items")
        if not isinstance(items, list):
            return "envelope items must be a list"
        for item in items:
            reason = validate_payload(item)
            if reason:
                return reason
    return ""


class LocalStore:
    def __init__(self, max_events: int = 500) -> None:
        if max_events < 1:
            raise ValueError("max_events must be positive")
        self._events: deque[dict[str, Any]] = deque(maxlen=max_events)
        self._lock = threading.Lock()

    def add(self, payload: dict[str, Any]) -> str:
        identifier = str(
            payload.get("event_id")
            or payload.get("check_in_id")
            or uuid.uuid4().hex
        )
        entry = {
            "id": identifier,
            "received_at": time.time(),
            "payload": payload,
        }
        with self._lock:
            self._events.appendleft(entry)
        return identifier

    def summaries(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock:
            items = list(self._events)[: max(0, min(limit, 500))]
        return [
            {
                "id": entry["id"],
                "received_at": entry["received_at"],
                "type": entry["payload"].get("type", ""),
                "event_type": entry["payload"].get("event_type", ""),
                "framework": entry["payload"].get("framework", ""),
            }
            for entry in items
        ]

    def get(self, identifier: str) -> Optional[dict[str, Any]]:
        with self._lock:
            for entry in self._events:
                if entry["id"] == identifier:
                    return dict(entry)
        return None

    def filtered(self, types: tuple[str, ...], limit: int = 50) -> list[dict[str, Any]]:
        with self._lock:
            items = list(self._events)
        found = [
            entry
            for entry in items
            if entry["payload"].get("type") in types
        ]
        return found[: max(0, min(limit, 500))]

    def findings(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock:
            items = list(self._events)
        found = [
            entry
            for entry in items
            if entry["payload"].get("type") in ("finding", "performance")
            or entry["payload"].get("event_type") == "finding"
        ]
        return found[: max(0, min(limit, 500))]

    def clear(self) -> None:
        with self._lock:
            self._events.clear()

    def count(self) -> int:
        with self._lock:
            return len(self._events)


class _HTTPServer(ThreadingHTTPServer):
    store: LocalStore
    token: str
    fault: str
    slow_seconds: float


class LocalServer:
    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 0,
        *,
        max_events: int = 500,
        token: Optional[str] = None,
        fault: str = "ok",
        slow_seconds: float = 0.5,
    ) -> None:
        if not _is_loopback(host):
            raise ValueError("local server binds loopback addresses only")
        if fault not in _FAULTS:
            raise ValueError(f"unknown fault {fault!r}")
        self.store = LocalStore(max_events)
        self.token = token or secrets.token_urlsafe(24)
        self.httpd = _HTTPServer((host, port), _Handler)
        self.httpd.store = self.store
        self.httpd.token = self.token
        self.httpd.fault = fault
        self.httpd.slow_seconds = slow_seconds
        self._thread: Optional[threading.Thread] = None

    @property
    def port(self) -> int:
        return int(self.httpd.server_address[1])

    @property
    def base_url(self) -> str:
        host = str(self.httpd.server_address[0])
        if ":" in host:
            host = f"[{host}]"
        return f"http://{host}:{self.port}"

    @property
    def inspector_url(self) -> str:
        return f"{self.base_url}/?token={self.token}"

    def start(self) -> "LocalServer":
        self._thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self._thread.start()
        return self

    def stop(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()
        if self._thread is not None:
            self._thread.join(timeout=5)

    def set_fault(self, fault: str) -> None:
        if fault not in _FAULTS:
            raise ValueError(f"unknown fault {fault!r}")
        self.httpd.fault = fault


def _is_loopback(host: str) -> bool:
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


class _Handler(BaseHTTPRequestHandler):
    server_version = "StreltonLocal/0.1"

    def log_message(self, fmt: str, *args: object) -> None:
        return

    def _server(self) -> _HTTPServer:
        return cast(_HTTPServer, self.server)

    def _send_json(self, status: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, sort_keys=True).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_html(self, status: int, body: str) -> None:
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _authorized(self) -> bool:
        token = self.headers.get("X-Strelton-Token", "")
        if not token:
            token = parse_qs(urlparse(self.path).query).get("token", [""])[0]
        return secrets.compare_digest(token, self._server().token)

    def _read_json(self) -> tuple[Any, str]:
        length = int(self.headers.get("Content-Length", "0"))
        if length > _MAX_BODY:
            return None, "payload too large"
        raw = self.rfile.read(length)
        try:
            return json.loads(raw.decode("utf-8")), ""
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None, "invalid json"

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        if path == "/__health":
            self._send_json(200, {"status": "ok", "events": self._server().store.count()})
            return
        if path == "/":
            if not self._authorized():
                self._send_html(403, "<h1>Forbidden</h1>")
                return
            self._send_html(200, _INSPECTOR)
            return
        if not self._authorized():
            self._send_json(403, {"error": "forbidden"})
            return
        if path == "/api/events":
            query = parse_qs(parsed.query)
            limit = _limit(query.get("limit", ["50"])[0])
            self._send_json(200, {"events": self._server().store.summaries(limit)})
            return
        if path.startswith("/api/events/"):
            parts = path.split("/")
            identifier = parts[3] if len(parts) > 3 else ""
            entry = self._server().store.get(identifier)
            if entry is None:
                self._send_json(404, {"error": "not found"})
                return
            if len(parts) > 4 and parts[4] == "explain":
                self._send_json(
                    200,
                    {"explanation": explain_event(entry["payload"])},
                )
                return
            self._send_json(200, {"event": entry})
            return
        if path == "/api/findings":
            self._send_json(200, {"findings": self._server().store.findings()})
            return
        if path in ("/api/traces", "/api/logs", "/api/metrics", "/api/jobs", "/api/performance"):
            types = {
                "/api/traces": ("span", "transaction"),
                "/api/logs": ("log",),
                "/api/metrics": ("metric",),
                "/api/jobs": ("job",),
                "/api/performance": ("performance",),
            }[path]
            key = path.rsplit("/", 1)[-1]
            self._send_json(
                200,
                {key: self._server().store.filtered(types)},
            )
            return
        self._send_json(404, {"error": "not found"})

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        if not self._authorized():
            self._send_json(403, {"error": "forbidden"})
            return
        if path == "/__clear":
            self._server().store.clear()
            self._send_json(200, {"ok": True})
            return
        if path == "/__fault":
            payload, reason = self._read_json()
            if reason:
                self._send_json(400, {"error": reason})
                return
            fault = payload.get("fault") if isinstance(payload, dict) else None
            if fault not in _FAULTS:
                self._send_json(400, {"error": "unknown fault"})
                return
            self._server().fault = fault
            self._send_json(200, {"ok": True, "fault": fault})
            return
        if path == "/__replay":
            payload, reason = self._read_json()
            if reason:
                self._send_json(400, {"error": reason})
                return
            events = payload.get("events") if isinstance(payload, dict) else payload
            if not isinstance(events, list):
                self._send_json(400, {"error": "events must be a list"})
                return
            accepted = 0
            for event in events:
                if not validate_payload(event):
                    self._server().store.add(event)
                    accepted += 1
            self._send_json(202, {"accepted": accepted})
            return
        if path != "/__ingest":
            self._send_json(404, {"error": "not found"})
            return
        payload, reason = self._read_json()
        if reason:
            self._send_json(400, {"error": reason})
            return
        reason = validate_payload(payload)
        if reason:
            self._send_json(400, {"error": reason})
            return
        identifier = self._server().store.add(payload)
        fault = self._server().fault
        if fault == "status500":
            self._send_json(500, {"error": "injected"})
        elif fault == "status429":
            self.send_response(429)
            self.send_header("Retry-After", "1")
            self.send_header("Content-Length", "0")
            self.end_headers()
        elif fault == "slow":
            time.sleep(self._server().slow_seconds)
            self._send_json(202, {"accepted": True, "id": identifier})
        elif fault == "close":
            self.close_connection = True
            self.connection.close()
        else:
            self._send_json(202, {"accepted": True, "id": identifier})


def _limit(value: str) -> int:
    try:
        return max(1, min(int(value), 500))
    except ValueError:
        return 50


_INSPECTOR = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Strelton local</title>
<style>
body{font-family:ui-sans-serif,system-ui,sans-serif;margin:0;background:#0f1115;color:#e6e8ee}
header{padding:18px 24px;border-bottom:1px solid #2a2f3a;display:flex;gap:16px;align-items:center}
h1{font-size:18px;margin:0}
main{display:grid;grid-template-columns:320px 1fr;min-height:calc(100vh - 61px)}
#list{border-right:1px solid #2a2f3a;overflow:auto;padding:12px}
#detail{padding:20px;overflow:auto}
.item{padding:10px;border-radius:6px;cursor:pointer;margin-bottom:6px;background:#171b23}
.item:hover{background:#202633}
.meta{color:#9aa4b2;font-size:12px;margin-top:4px}
pre{white-space:pre-wrap;word-break:break-word;background:#171b23;padding:14px;border-radius:8px}
button{background:#2b5cff;color:white;border:0;border-radius:6px;padding:8px 12px;cursor:pointer}
nav{display:flex;gap:6px;margin-left:auto}
</style>
</head>
<body>
<header>
<h1>Strelton local inspector</h1>
<span id="count" class="meta"></span>
<nav>
<button data-kind="events" data-endpoint="/api/events">All</button>
<button data-kind="traces" data-endpoint="/api/traces">Traces</button>
<button data-kind="logs" data-endpoint="/api/logs">Logs</button>
<button data-kind="metrics" data-endpoint="/api/metrics">Metrics</button>
<button data-kind="jobs" data-endpoint="/api/jobs">Jobs</button>
<button data-kind="performance" data-endpoint="/api/performance">Performance</button>
</nav>
<button id="refresh">Refresh</button>
</header>
<main><div id="list"></div><div id="detail"><p class="meta">Select an event.</p></div></main>
<script>
const token = new URLSearchParams(location.search).get('token') || '';
const list = document.getElementById('list');
const detail = document.getElementById('detail');
const count = document.getElementById('count');
let kind = 'events';
async function load(){
  const response = await fetch('/api/' + kind + '?limit=100&token=' + encodeURIComponent(token));
  if(!response.ok){ detail.textContent = 'Forbidden. Open the URL with the token.'; return; }
  const data = await response.json();
  const items = data[kind] || [];
  count.textContent = items.length + ' ' + kind;
  list.textContent = '';
  for(const event of items){
    const item = document.createElement('div');
    item.className = 'item';
    item.innerHTML = '<strong></strong><div class="meta"></div>';
    item.querySelector('strong').textContent = event.type + ' ' + event.id;
    item.querySelector('.meta').textContent = new Date(event.received_at * 1000).toLocaleString();
    item.onclick = () => show(event.id);
    list.appendChild(item);
  }
}
async function show(id){
  const response = await fetch(
    '/api/events/' + encodeURIComponent(id) + '?token=' + encodeURIComponent(token)
  );
  const data = await response.json();
  detail.textContent = '';
  const title = document.createElement('h2');
  title.textContent = id;
  const pre = document.createElement('pre');
  pre.textContent = JSON.stringify(data.event ? data.event.payload : data, null, 2);
  detail.append(title, pre);
}
document.getElementById('refresh').onclick = load;
document.querySelectorAll('[data-kind]').forEach((button) => {
  button.onclick = () => { kind = button.dataset.kind; load(); };
});
load();
</script>
</body>
</html>
"""


__all__ = ["LocalServer", "LocalStore", "validate_payload"]

import json
import urllib.error
import urllib.request

from strelton.local import LocalServer, validate_payload

TOKEN = "local-token"


def main() -> int:
    checks: dict[str, bool] = {}
    server = LocalServer(token=TOKEN).start()
    try:
        checks["loopback"] = _rejects_non_loopback()
        checks["token"] = len(server.token) > 0 and TOKEN in server.inspector_url
        checks["health"] = _call(server, "GET", "/__health")[0] == 200
        checks["forbidden"] = _call(server, "GET", "/api/events", token="")[0] == 403
        checks["html_forbidden"] = _call(server, "GET", "/", token="")[0] == 403
        html_status, html_body = _call(server, "GET", "/?token=" + TOKEN)
        checks["html"] = (
            html_status == 200
            and "Strelton local inspector" in html_body
            and "api/events" in html_body
            and "api/traces" in html_body
            and "api/logs" in html_body
            and "api/metrics" in html_body
            and "api/jobs" in html_body
            and "api/performance" in html_body
        )

        event = {
            "type": "event",
            "event_id": "evt_local",
            "event_type": "exception",
            "message": "boom",
            "context": {"password": "[Filtered]"},
        }
        status, body = _post(server, "/__ingest", event)
        checks["ingest"] = status == 202 and json.loads(body)["id"] == "evt_local"
        status, _ = _post(server, "/__ingest", {"event_id": "missing-type"})
        checks["strict"] = status == 400

        status, body = _call(server, "GET", "/api/events")
        events = json.loads(body)["events"]
        checks["list"] = status == 200 and any(item["id"] == "evt_local" for item in events)
        status, body = _call(server, "GET", "/api/events/evt_local")
        detail = json.loads(body)
        checks["detail"] = (
            status == 200 and detail["event"]["payload"]["event_id"] == "evt_local"
        )
        status, body = _call(server, "GET", "/api/events/evt_local/explain")
        explanation = json.loads(body)["explanation"]
        checks["explain"] = (
            status == 200
            and explanation["redaction"]["filtered"] == 1
        )

        status, _ = _post(server, "/__fault", {"fault": "status500"})
        checks["fault_set"] = status == 200
        status, _ = _post(server, "/__ingest", event)
        checks["fault"] = status == 500
        _post(server, "/__fault", {"fault": "ok"})

        status, body = _post(
            server,
            "/__replay",
            [
                {"type": "event", "event_id": "replay_1"},
                {"type": "event", "event_id": "replay_2"},
            ],
        )
        checks["replay"] = status == 202 and json.loads(body)["accepted"] == 2

        status, _ = _post(
            server,
            "/__ingest",
            {"type": "finding", "event_id": "finding_1", "event_type": "finding"},
        )
        checks["finding_ingest"] = status == 202
        status, body = _call(server, "GET", "/api/findings")
        checks["findings"] = status == 200 and len(json.loads(body)["findings"]) == 1
        for kind in ("span", "log", "metric", "job", "performance"):
            _post(
                server,
                "/__ingest",
                {"type": kind, "event_id": f"{kind}_1"},
            )
        status, body = _call(server, "GET", "/api/traces")
        checks["traces"] = (
            status == 200
            and [item["id"] for item in json.loads(body)["traces"]] == ["span_1"]
        )
        status, body = _call(server, "GET", "/api/logs")
        checks["logs"] = (
            status == 200
            and [item["id"] for item in json.loads(body)["logs"]] == ["log_1"]
        )
        status, body = _call(server, "GET", "/api/metrics")
        checks["metrics"] = (
            status == 200
            and [item["id"] for item in json.loads(body)["metrics"]] == ["metric_1"]
        )
        status, body = _call(server, "GET", "/api/jobs")
        checks["jobs"] = (
            status == 200
            and [item["id"] for item in json.loads(body)["jobs"]] == ["job_1"]
        )
        status, body = _call(server, "GET", "/api/performance")
        checks["performance"] = (
            status == 200
            and [item["id"] for item in json.loads(body)["performance"]]
            == ["performance_1"]
        )

        status, _ = _post(server, "/__clear", {})
        checks["clear"] = status == 200 and server.store.count() == 0
        checks["validate"] = (
            validate_payload({"type": "event"}) == ""
            and validate_payload({"type": "unknown"}) != ""
            and validate_payload({"type": "envelope", "items": []}) == ""
        )
    finally:
        server.stop()
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


def _call(server, method, path, token=TOKEN):
    headers = {"X-Strelton-Token": token} if token else {}
    request = urllib.request.Request(
        server.base_url + path,
        method=method,
        headers=headers,
    )
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            return response.status, response.read().decode("utf-8")
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode("utf-8")


def _post(server, path, payload):
    data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        server.base_url + path,
        data=data,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "X-Strelton-Token": TOKEN,
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            return response.status, response.read().decode("utf-8")
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode("utf-8")


def _rejects_non_loopback() -> bool:
    try:
        LocalServer(host="0.0.0.0")
    except ValueError:
        return True
    return False


if __name__ == "__main__":
    raise SystemExit(main())

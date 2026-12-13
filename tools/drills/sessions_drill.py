import json
import tempfile
from pathlib import Path

from ingest.simulator import IngestServer

import strelton
from strelton.consent import ALL_CATEGORIES

KEY = "bra_test_" + "s" * 24


def main() -> int:
    server = IngestServer().start()
    dsn = f"http://{KEY}@127.0.0.1:{server.port}/demo"
    checks: dict[str, bool] = {}
    with tempfile.TemporaryDirectory() as directory:
        markers = Path(directory)
        try:
            checks["init"] = strelton.init(dsn=dsn, mode="inline")

            with strelton.request_session(
                "checkout",
                attributes={"route": "/checkout"},
            ):
                pass
            strelton.flush(2.0)
            ok = _last(server, "session")
            checks["request_ok"] = (
                ok.get("status") == "ok"
                and ok.get("mode") == "request"
                and ok.get("name") == "checkout"
                and ok.get("attributes", {}).get("route") == "/checkout"
                and ok.get("release") is not None
            )

            try:
                with strelton.request_session("errored"):
                    raise ValueError("bad request")
            except ValueError:
                pass
            strelton.flush(2.0)
            errored = _last(server, "session")
            checks["request_errored"] = (
                errored.get("status") == "errored"
                and errored.get("errors") == 1
            )

            try:
                with strelton.request_session("crashed"):
                    raise SystemExit(2)
            except SystemExit:
                pass
            strelton.flush(2.0)
            crashed = _last(server, "session")
            checks["request_crashed"] = (
                crashed.get("status") == "crashed"
                and crashed.get("errors") == 1
            )

            with strelton.process_session("worker", marker_dir=markers):
                pass
            strelton.flush(2.0)
            clean = _last(server, "session")
            checks["process_clean"] = (
                clean.get("status") == "ok"
                and clean.get("mode") == "process"
                and not list(markers.glob("*.json"))
            )

            abandoned = strelton.process_session("worker", marker_dir=markers)
            abandoned.__enter__()
            with strelton.process_session("worker", marker_dir=markers):
                pass
            strelton.flush(2.0)
            statuses = [
                event.get("status")
                for event in _all(server, "session")
                if event.get("mode") == "process"
            ]
            checks["process_crash"] = (
                statuses.count("crashed") == 1
                and statuses.count("ok") == 2
            )

            before = len(server.requests())
            with strelton.request_session("sampled", sample_rate=0.0):
                pass
            strelton.flush(2.0)
            checks["sampling"] = len(server.requests()) == before

            strelton.set_consent(["errors"])
            with strelton.request_session("consent"):
                pass
            strelton.flush(2.0)
            checks["consent"] = not any(
                event.get("name") == "consent"
                for event in _all(server, "session")
            )
            strelton.set_consent(list(ALL_CATEGORIES))

            checks["capture_direct"] = strelton.capture_session(
                "direct",
                "ok",
                duration=0.1,
                attributes={"route": "/direct"},
            ) is not None
            strelton.flush(2.0)
            direct = _last(server, "session")
            checks["direct_event"] = (
                direct.get("name") == "direct"
                and direct.get("duration") == 0.1
            )

            @strelton.request_session("decorated")
            def decorated() -> int:
                return 7

            checks["decorator_value"] = decorated() == 7
            strelton.flush(2.0)
            checks["decorator_event"] = _last(server, "session").get(
                "name"
            ) == "decorated"
        finally:
            strelton.close()
            server.stop()
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


def _all(server: IngestServer, event_type: str) -> list[dict[str, object]]:
    return [
        payload
        for request in server.requests()
        if isinstance(payload := request.get("payload"), dict)
        and payload.get("event_type") == event_type
    ]


def _last(server: IngestServer, event_type: str) -> dict[str, object]:
    events = _all(server, event_type)
    return events[-1] if events else {}


if __name__ == "__main__":
    raise SystemExit(main())

import json

from ingest.simulator import IngestServer

import strelton
from strelton.concurrency import (
    ConcurrentCounter,
    gil_enabled,
    is_free_threaded,
    run_thread_stress,
    threading_facts,
)
from strelton.logs import capture_log
from strelton.metrics import counter
from strelton.scopes import isolation

KEY = "bra_test_" + "t" * 24


def main() -> int:
    server = IngestServer().start()
    dsn = f"http://{KEY}@127.0.0.1:{server.port}/demo"
    checks: dict[str, bool] = {}
    try:
        facts = threading_facts()
        checks["detection"] = (
            isinstance(facts.free_threaded, bool)
            and facts.implementation
            and facts.version
            and (facts.free_threaded == (gil_enabled() is False))
            and is_free_threaded() == facts.free_threaded
        )

        counter_value = ConcurrentCounter()
        counter_result = run_thread_stress(
            lambda _worker, _iteration: counter_value.increment(),
            workers=8,
            iterations=500,
        )
        checks["counter"] = (
            counter_result.completed == 4000
            and not counter_result.errors
            and counter_value.value == 4000
        )

        checks["init"] = strelton.init(dsn=dsn, mode="thread")

        def capture(worker: int, iteration: int) -> None:
            with isolation(request_id=f"worker-{worker}"):
                strelton.capture_event(
                    {
                        "type": "thread",
                        "event_type": "thread",
                        "worker": worker,
                        "iteration": iteration,
                    }
                )

        capture_result = run_thread_stress(
            capture,
            workers=4,
            iterations=50,
        )

        metric_result = run_thread_stress(
            lambda worker, _iteration: counter(
                "thread_stress",
                tags={"worker": str(worker)},
            ),
            workers=4,
            iterations=50,
        )

        log_result = run_thread_stress(
            lambda worker, _iteration: capture_log(
                "thread stress",
                attributes={"worker": str(worker)},
            ),
            workers=4,
            iterations=20,
        )

        session_result = run_thread_stress(
            lambda worker, _iteration: _session(worker),
            workers=4,
            iterations=1,
        )

        strelton.flush(5.0)
        checks["capture_threads"] = (
            capture_result.completed == 200
            and not capture_result.errors
            and _count(server, "thread") == 200
        )
        checks["metric_threads"] = (
            metric_result.completed == 200
            and not metric_result.errors
            and _count(server, "metric", name="thread_stress") == 200
        )
        checks["log_threads"] = (
            log_result.completed == 80
            and not log_result.errors
            and _count(server, "log") == 80
        )
        checks["session_threads"] = (
            session_result.completed == 4
            and not session_result.errors
            and _count(server, "session") == 4
        )
        request_ids = {
            event.get("scope", {}).get("request_id")
            for event in _events(server, "thread")
        }
        checks["isolation"] = request_ids == {
            "worker-0",
            "worker-1",
            "worker-2",
            "worker-3",
        }
        checks["no_deadlock"] = (
            capture_result.elapsed < 10.0
            and metric_result.elapsed < 10.0
            and log_result.elapsed < 10.0
        )
        checks["free_threaded_probe"] = facts.free_threaded in {True, False}
    finally:
        strelton.close()
        server.stop()
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


def _session(worker: int) -> None:
    with strelton.request_session(f"stress-{worker}"):
        pass


def _events(
    server: IngestServer,
    event_type: str,
    *,
    name: str = "",
) -> list[dict[str, object]]:
    result = []
    for request in server.requests():
        payload = request.get("payload", {})
        if not isinstance(payload, dict):
            continue
        if payload.get("event_type") != event_type:
            continue
        if name and payload.get("name") != name:
            continue
        result.append(payload)
    return result


def _count(server: IngestServer, event_type: str, *, name: str = "") -> int:
    return len(_events(server, event_type, name=name))


if __name__ == "__main__":
    raise SystemExit(main())

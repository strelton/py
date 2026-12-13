import json

from strelton.runtime.constrained import (
    FetchTransport,
    detect_constrained_runtime,
    runtime_event,
)


def main() -> int:
    pyodide = detect_constrained_runtime({}, modules=["pyodide"], platform="emscripten")
    workers = detect_constrained_runtime(
        {"CLOUDFLARE_WORKER": "1"}, modules=[], platform="linux"
    )
    by_module = detect_constrained_runtime({}, modules=["workers"], platform="linux")
    missing = detect_constrained_runtime({}, modules=["json"], platform="linux")

    calls: list[tuple[str, dict]] = []

    def fetch(url, options):
        calls.append((url, options))
        return {"ok": True, "status": 200}

    transport = FetchTransport("https://example.test/events", fetch)
    sent = transport.send({"type": "event", "value": 1})
    stats = transport.stats()

    failed_transport = FetchTransport(
        "https://example.test/events",
        lambda url, options: {"ok": False, "status": 500},
        max_retries=1,
    )
    failed = failed_transport.send({"type": "event"})

    raised_transport = FetchTransport(
        "https://example.test/events",
        lambda url, options: (_ for _ in ()).throw(RuntimeError("secret")),
    )
    raised = raised_transport.send({"type": "event"})

    dropped_transport = FetchTransport(
        "https://example.test/events",
        fetch,
        max_body=8,
    )
    dropped = dropped_transport.send({"type": "large"})

    event = runtime_event(pyodide)

    invalid = 0
    for call in (
        lambda: FetchTransport("", fetch),
        lambda: FetchTransport("https://x", None),
        lambda: FetchTransport("https://x", fetch, max_body=0),
        lambda: FetchTransport("https://x", fetch, max_retries=-1),
    ):
        try:
            call()
        except ValueError:
            invalid += 1

    checks = {
        "detect": pyodide is not None
        and pyodide.name == "pyodide"
        and pyodide.threads is False
        and pyodide.sockets is False
        and workers is not None
        and workers.name == "cloudflare-workers"
        and by_module is not None
        and by_module.name == "cloudflare-workers"
        and missing is None,
        "send": sent
        and stats["sent"] == 1
        and stats["queued"] == 0
        and stats["mode"] == "fetch"
        and calls[0][0] == "https://example.test/events"
        and calls[0][1]["method"] == "POST"
        and calls[0][1]["headers"]["Content-Type"] == "application/json"
        and json.loads(calls[0][1]["body"]) == {"type": "event", "value": 1},
        "failures": failed is False
        and failed_transport.stats()["failed"] == 1
        and raised is False
        and raised_transport.stats()["failed"] == 1
        and "secret" not in json.dumps(raised_transport.stats()),
        "drop": dropped is False and dropped_transport.stats()["dropped"] == 1,
        "event": event["type"] == "constrained_runtime"
        and event["detected"] is True
        and event["capabilities"]["delivery"] == "fetch"
        and event["capabilities"]["threads"] is False
        and event["capabilities"]["sockets"] is False,
        "invalid": invalid == 4,
    }
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())

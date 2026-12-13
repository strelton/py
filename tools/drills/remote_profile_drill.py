import json

from strelton.observability.remote_profile import (
    RemoteProfiler,
    RemoteProfileRequest,
    remote_profile_event,
)


def main() -> int:
    sent: list[dict] = []

    def sender(request):
        sent.append(request)
        return {
            "approved": True,
            "samples": [
                {
                    "module": "app.worker",
                    "function": "run",
                    "line": 42,
                    "count": 3,
                    "locals": {"secret": "payload"},
                },
                {"module": "app.db", "function": "query", "line": 9, "count": 2},
                {"module": "bad", "function": "", "line": -1, "count": 1},
            ],
        }

    request = RemoteProfileRequest(
        process_id=123,
        interval_ms=10.0,
        duration_ms=500.0,
        approval_id="approved-1",
        max_samples=10,
        depth=4,
    )
    profiler = RemoteProfiler(sender, max_samples=20, max_depth=8)
    result = profiler.sample(request)
    event = remote_profile_event(request, result)

    denied = RemoteProfiler(lambda request: {"approved": False, "reason": "no"}).sample(
        request
    )
    failed = RemoteProfiler(lambda request: (_ for _ in ()).throw(RuntimeError("secret"))).sample(
        request
    )
    invalid_response = RemoteProfiler(lambda request: "secret").sample(request)

    bounded = RemoteProfiler(
        lambda request: {
            "approved": True,
            "samples": [
                {"module": "m", "function": "f", "line": 1, "count": 1}
                for _ in range(3)
            ],
        },
        max_samples=2,
    ).sample(
        RemoteProfileRequest(1, 1.0, 1.0, "approval", max_samples=2)
    )

    invalid = 0
    for call in (
        lambda: RemoteProfileRequest(0, 1.0, 1.0, "a"),
        lambda: RemoteProfileRequest(1, 0.0, 1.0, "a"),
        lambda: RemoteProfileRequest(1, 1.0, 0.0, "a"),
        lambda: RemoteProfileRequest(1, 1.0, 1.0, ""),
        lambda: RemoteProfiler(sender, max_samples=0),
        lambda: profiler.sample(
            RemoteProfileRequest(1, 1.0, 1.0, "a", max_samples=21)
        ),
        lambda: profiler.sample(RemoteProfileRequest(1, 1.0, 1.0, "a", depth=9)),
    ):
        try:
            call()
        except ValueError:
            invalid += 1

    checks = {
        "approved": result.approved
        and result.status == "ok"
        and len(result.samples) == 2
        and result.samples[0].module == "app.worker"
        and result.samples[0].count == 3
        and result.dropped == 1,
        "request": sent[0]["type"] == "remote_profile_request"
        and sent[0]["process_id"] == 123
        and sent[0]["approval_id"] == "approved-1",
        "denied": denied.status == "denied"
        and denied.reason == "no"
        and denied.samples == (),
        "errors": failed.status == "error"
        and failed.reason == "sender_error"
        and invalid_response.status == "error"
        and invalid_response.reason == "invalid_response",
        "bounds": len(bounded.samples) == 2 and bounded.dropped == 1,
        "event": event["type"] == "remote_profile"
        and event["result"]["samples"] == 2
        and event["result"]["total"] == 5,
        "privacy": "secret" not in json.dumps(event).lower()
        and "payload" not in json.dumps(event).lower()
        and "locals" not in json.dumps(event).lower(),
        "invalid": invalid == 7,
    }
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())

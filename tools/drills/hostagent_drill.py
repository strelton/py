import json

from strelton.hostagent import (
    CorrelationBlock,
    HostAgentError,
    HostAgentLink,
    HostIdentity,
    new_identity,
)


def main() -> int:
    checks: dict[str, bool] = {}
    identity = HostIdentity(
        host_id="host-1",
        process_id=123,
        boot_id="boot-1",
        deploy_id="deploy-1",
        service="api",
        environment="production",
    )
    correlation = CorrelationBlock(
        trace_id="A" * 32,
        span_id="B" * 16,
        request_id="req-1",
        session_id="session-1",
        user_hash="user-hash",
    )
    checks["correlation"] = correlation.as_dict() == {
        "trace_id": "a" * 32,
        "span_id": "b" * 16,
        "request_id": "req-1",
        "session_id": "session-1",
        "user_hash": "user-hash",
    }
    sent = []
    link = HostAgentLink(identity, sender=sent.append, max_queue=2)
    envelope = link.enqueue({"message": "hello"}, correlation)
    checks["envelope"] = (
        envelope["type"] == "host-event"
        and envelope["deploy_id"] == "deploy-1"
        and envelope["identity"]["host_id"] == "host-1"
        and envelope["identity"]["process_id"] == 123
        and envelope["correlation"]["request_id"] == "req-1"
        and envelope["event"] == {"message": "hello"}
        and link.deploy_id == "deploy-1"
    )
    checks["flush"] = (
        link.flush() == 1
        and sent[0] is envelope
        and link.stats() == {"queued": 0, "sent": 1, "failed": 0}
    )

    failed = HostAgentLink(
        identity,
        sender=lambda envelope: (_ for _ in ()).throw(RuntimeError("down")),
        max_queue=2,
    )
    failed.enqueue({"message": "retry"})
    checks["failure"] = (
        failed.flush() == 0
        and failed.stats() == {"queued": 1, "sent": 0, "failed": 1}
    )
    failed.sender = sent.append
    checks["retry"] = failed.flush() == 1 and failed.stats()["queued"] == 0

    small = HostAgentLink(identity, max_queue=1)
    small.enqueue({"message": "one"})
    checks["full"] = _raises(lambda: small.enqueue({"message": "two"}))
    checks["no_sender"] = small.flush() == 0 and small.stats()["queued"] == 1
    checks["close"] = small.close() == 0

    generated = new_identity()
    checks["generated"] = (
        bool(generated.host_id)
        and generated.process_id > 0
        and bool(generated.deploy_id)
    )
    checks["invalid"] = all(
        (
            _raises(
                lambda: HostIdentity(
                    host_id="",
                    process_id=1,
                    boot_id="",
                    deploy_id="d",
                )
            ),
            _raises(
                lambda: HostIdentity(
                    host_id="h",
                    process_id=0,
                    boot_id="",
                    deploy_id="d",
                )
            ),
            _raises(
                lambda: HostIdentity(
                    host_id="h",
                    process_id=1,
                    boot_id="",
                    deploy_id="",
                )
            ),
            _raises(lambda: CorrelationBlock(trace_id="short")),
            _raises(lambda: CorrelationBlock(span_id="short")),
            _raises(lambda: link.enqueue("not a mapping")),
            _raises(lambda: link.enqueue({}, "not a block")),
            _raises(lambda: HostAgentLink(identity, max_queue=0)),
        )
    )
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


def _raises(function) -> bool:
    try:
        function()
    except HostAgentError:
        return True
    return False


if __name__ == "__main__":
    raise SystemExit(main())

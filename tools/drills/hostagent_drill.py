import json
import os
import socket
import tempfile
import threading
from pathlib import Path

from strelton.hostagent import (
    CorrelationBlock,
    HostAgentError,
    HostAgentLink,
    HostIdentity,
    SocketSender,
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
    with tempfile.TemporaryDirectory() as directory:
        path = str(Path(directory) / "host.sock")
        server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        server.bind(path)
        os.chmod(path, 0o600)
        server.listen(1)
        server.settimeout(2)
        received: list[dict[str, object]] = []

        def serve() -> None:
            connection, _ = server.accept()
            data = b""
            with connection:
                while not data.endswith(b"\n"):
                    chunk = connection.recv(65536)
                    if not chunk:
                        break
                    data += chunk
            if data:
                received.append(json.loads(data))

        thread = threading.Thread(target=serve, daemon=True)
        thread.start()
        socket_link = HostAgentLink(identity, sender=SocketSender(path), max_queue=2)
        try:
            socket_link.enqueue({"message": "over-socket"}, correlation)
            checks["socket_flush"] = socket_link.flush() == 1
            thread.join(2.0)
        finally:
            server.close()
        checks["socket_payload"] = (
            len(received) == 1
            and received[0]["event"] == {"message": "over-socket"}
            and received[0]["deploy_id"] == "deploy-1"
            and received[0]["correlation"]["trace_id"] == "a" * 32
        )

        open_path = str(Path(directory) / "open.sock")
        open_server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        open_server.bind(open_path)
        os.chmod(open_path, 0o666)
        open_server.listen(1)
        try:
            checks["socket_permissions"] = _raises(
                lambda: SocketSender(open_path)({"type": "host-event"})
            )
        finally:
            open_server.close()

        regular = Path(directory) / "not-a-socket"
        regular.write_text("x", encoding="utf-8")
        checks["socket_type"] = _raises(
            lambda: SocketSender(str(regular))({"type": "host-event"})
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
    checks["D-HST-001"] = checks["correlation"] and checks["generated"]
    checks["D-HST-002"] = checks["envelope"] and checks["flush"]
    checks["D-HST-003"] = checks["socket_flush"] and checks["socket_payload"]
    checks["D-HST-004"] = checks["socket_permissions"] and checks["socket_type"]
    checks["D-HST-005"] = not hasattr(link, "command") and not hasattr(link, "execute")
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

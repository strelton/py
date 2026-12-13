import json
import tempfile
from pathlib import Path

from strelton.diskqueue import DiskQueue, DiskQueueError


def main() -> int:
    checks: dict[str, bool] = {}
    with tempfile.TemporaryDirectory() as directory:
        queue = DiskQueue(directory, max_events=3, max_bytes=10000)
        first = queue.enqueue({"event": "one", "value": 1})
        second = queue.enqueue({"event": "two", "value": 2})
        third = queue.enqueue({"event": "three", "value": 3})
        checks["enqueue"] = (
            queue.stats()["events"] == 3
            and len({first, second, third}) == 3
        )
        items = queue.peek()
        checks["order"] = (
            [item.payload["event"] for item in items]
            == ["one", "two", "three"]
        )
        checks["ack"] = (
            queue.ack(items[0]) is True
            and queue.ack("missing") is False
            and [item.payload["event"] for item in queue.peek()] == ["two", "three"]
        )
        queue.enqueue({"event": "four"})
        checks["full"] = _raises(
            lambda: queue.enqueue({"event": "five"})
        )

        (Path(directory) / "partial.tmp").write_text("partial", encoding="utf-8")
        checks["recover"] = queue.recover() == 1
        checks["invalid"] = all(
            (
                _raises(lambda: queue.enqueue("not an object")),
                _raises(lambda: DiskQueue(directory, max_events=0)),
            )
        )
        queue.purge()
        checks["purge"] = queue.stats() == {"events": 0, "bytes": 0}
        queue.close()

    with tempfile.TemporaryDirectory() as directory:
        small = DiskQueue(directory, max_events=10, max_bytes=80)
        checks["bytes"] = _raises(
            lambda: small.enqueue({"event": "x" * 100})
        )

    with tempfile.TemporaryDirectory() as directory:
        key = b"secret-key"

        def encrypt(raw: bytes) -> bytes:
            return bytes(
                byte ^ key[index % len(key)]
                for index, byte in enumerate(raw)
            )

        encrypted = DiskQueue(directory, cipher=(encrypt, encrypt))
        encrypted.enqueue({"event": "private-value"})
        item = encrypted.peek()[0]
        raw = (Path(directory) / f"{item.id}.item").read_bytes()
        checks["encrypted"] = (
            item.payload["event"] == "private-value"
            and b"private-value" not in raw
        )

    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


def _raises(function) -> bool:
    try:
        function()
    except DiskQueueError:
        return True
    return False


if __name__ == "__main__":
    raise SystemExit(main())

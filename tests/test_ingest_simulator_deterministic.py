from __future__ import annotations

import json
import urllib.request
from pathlib import Path
from typing import Any

from tools.ingest.simulator import IngestServer


def _post(base_url: str) -> None:
    body = json.dumps({"event_id": "canary", "message": "canary"}).encode("utf-8")
    request = urllib.request.Request(
        f"{base_url}/api/1/store/",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=5) as response:
        assert response.status == 202


def _snapshot(path: Path) -> list[dict[str, Any]]:
    server = IngestServer(record_path=path, deterministic=True).start()
    try:
        _post(server.base_url)
        _post(server.base_url)
        return [
            {
                "sequence": entry["sequence"],
                "received_at": entry["received_at"],
                "payload": entry["payload"],
            }
            for entry in server.requests()
        ]
    finally:
        server.stop()


def test_deterministic_simulator_replays_identically(tmp_path):
    first = _snapshot(tmp_path / "first.jsonl")
    second = _snapshot(tmp_path / "second.jsonl")
    assert first == second
    assert [entry["sequence"] for entry in first] == [1, 2]
    assert [entry["received_at"] for entry in first] == [1.0, 2.0]

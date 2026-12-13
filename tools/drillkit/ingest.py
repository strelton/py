import json
import urllib.error
import urllib.request
from typing import Any


def send_event(
    base_url: str,
    payload: dict[str, Any],
    timeout: float = 10.0,
) -> tuple[int, str]:
    data = json.dumps(payload, sort_keys=True).encode("utf-8")
    request = urllib.request.Request(
        f"{base_url}/ingest",
        data=data,
        method="POST",
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return int(response.status), response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        return int(exc.code), exc.read().decode("utf-8")
    except urllib.error.URLError as exc:
        return -1, str(exc.reason)

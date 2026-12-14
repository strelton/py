import json
import os
import sys

from ingest.simulator import IngestServer

import strelton

KEY = "bra_test_" + "e" * 24


def main() -> int:
    lazy_transport = "strelton.transport" not in sys.modules
    lazy_hooks = "strelton.hooks" not in sys.modules
    lazy_config = "strelton.config" not in sys.modules
    lazy_urllib = "urllib.request" not in sys.modules
    transport_class = strelton.Transport
    lazy_after = "strelton.transport" in sys.modules
    version = strelton.__version__
    no_dsn = strelton.init(dsn="") is False and strelton.is_initialized() is False
    early = strelton.capture_message("early")
    server = IngestServer().start()
    try:
        dsn = f"http://{KEY}@127.0.0.1:{server.port}/demo"
        initialized = strelton.init(
            dsn=dsn,
            environment="staging",
            release="1.0",
            mode="inline",
        )
        strelton.configure_scope(service="checkout")
        message_id = strelton.capture_message("hello", "warning")
        flushed = strelton.flush(2.0)
        message_event = server.requests()[-1]["payload"]
        exception_id = strelton.capture_exception(ValueError("boom"))
        strelton.flush(2.0)
        exception_event = server.requests()[-1]["payload"]
        strelton.close()
        closed = not strelton.is_initialized()
        late = strelton.capture_message("late")
        before_dry = len(server.requests())
        strelton.init(dsn=dsn, dry_run=True, mode="inline")
        strelton.capture_message("dry", "error")
        strelton.flush(2.0)
        dry_ok = len(server.requests()) == before_dry
        strelton.close()
        seen = []
        strelton.init(dsn=dsn, mode="inline", handler=seen.append)
        strelton.capture_message("handler")
        strelton.flush(2.0)
        handler_ok = bool(seen) and seen[-1].get("event_type") == "message"
        strelton.close()
        custom_host = strelton.init(
            dsn=f"https://{KEY}@collect.example.internal/demo",
            allowed_hosts=("collect.example.internal",),
            dry_run=True,
        )
        strelton.close()
        received = [request["payload"] for request in server.requests()]
        checks = {
            "lazy_transport": lazy_transport,
            "lazy_hooks": lazy_hooks,
            "lazy_config": lazy_config,
            "lazy_urllib": lazy_urllib,
            "lazy_after": lazy_after,
            "version": version == strelton.__version__,
            "no_dsn": no_dsn,
            "early": early is None,
            "init": initialized is True,
            "message": message_event.get("event_type") == "message",
            "scope": message_event.get("scope", {}).get("service") == "checkout",
            "environment": message_event.get("environment") == "staging",
            "release": message_event.get("release") == "1.0",
            "sdk": message_event.get("sdk", {}).get("version") == strelton.__version__,
            "process": message_event.get("process", {}).get("pid") == os.getpid(),
            "message_id": isinstance(message_id, str) and len(message_id) == 32,
            "exception": exception_event.get("event_type") == "exception",
            "exception_id": isinstance(exception_id, str) and len(exception_id) == 32,
            "flush": flushed is True,
            "closed": closed,
            "late": late is None,
            "dry_run": dry_ok,
            "handler": handler_ok,
            "custom_host": custom_host is True,
            "lazy_class": transport_class.__name__ == "Transport",
            "scope_export": hasattr(strelton, "scope"),
            "json": isinstance(json.dumps(received), str),
        }
        print(json.dumps(checks, sort_keys=True))
        return 0 if all(checks.values()) else 1
    finally:
        server.stop()


if __name__ == "__main__":
    raise SystemExit(main())

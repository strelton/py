import json
from collections.abc import Callable
from typing import Any

from ingest.simulator import IngestServer

import strelton
from strelton.config import Config
from strelton.consent import ALL_CATEGORIES, allows, consent_scope, default_for_region
from strelton.transport import Transport, TransportConfig

KEY = "bra_test_" + "c" * 24


def main() -> int:
    checks = {
        "region_strict": default_for_region("eu") == frozenset({"errors"}),
        "region_default": default_for_region("us") == ALL_CATEGORIES,
    }
    config = Config.from_environment({"STRELTON_CONSENT_DEFAULT": "errors,logs"})
    checks["config"] = (
        config.consent_default == ("errors", "logs")
        and config.redacted()["consent_default"] == ["errors", "logs"]
    )
    checks["invalid"] = _raises(
        ValueError, lambda: strelton.set_consent(("not-a-category",))
    )
    server = IngestServer().start()
    events: list[dict[str, Any]] = []
    try:
        dsn = f"http://{KEY}@127.0.0.1:{server.port}/demo"
        initialized = strelton.init(
            dsn=dsn,
            mode="inline",
            tracing=True,
            traces_sample_rate=1.0,
            handler=events.append,
        )
        checks["init"] = initialized and strelton.get_consent() == tuple(
            sorted(ALL_CATEGORIES)
        )
        strelton.set_consent({"errors"})
        strelton.capture_message("allowed")
        strelton.flush(2.0)
        checks["allowed"] = (
            len(server.requests()) == 1
            and bool(events)
            and events[-1].get("event_type") == "message"
        )
        with strelton.start_transaction("consent-span"):
            pass
        strelton.flush(2.0)
        checks["span_denied"] = len(server.requests()) == 1
        strelton.withdraw_consent({"errors"})
        strelton.capture_message("denied")
        strelton.flush(2.0)
        checks["withdraw"] = (
            len(server.requests()) == 1 and "errors" not in strelton.get_consent()
        )
        strelton.set_consent({"errors", "logs"})
        with consent_scope({"logs"}):
            checks["scope_inside"] = (
                strelton.get_consent() == ("logs",)
                and allows("logs")
                and not allows("errors")
            )
            strelton.capture_message("scoped-denied")
            strelton.flush(2.0)
            checks["scope_denied"] = len(server.requests()) == 1
        checks["scope_outside"] = allows("errors") and "errors" in strelton.get_consent()
        strelton.configure_scope(
            user="alice",
            session_id="session-1",
            service="checkout",
        )
        strelton.withdraw_consent({"logs"})
        strelton.capture_message("after purge")
        strelton.flush(2.0)
        scope = events[-1].get("scope", {}) if events else {}
        checks["purge_identifiers"] = (
            scope.get("service") == "checkout"
            and "user" not in scope
            and "session_id" not in scope
        )
        checks["purge_event"] = len(server.requests()) == 2
        strelton.withdraw_consent()
        strelton.capture_message("withdrawn")
        strelton.flush(2.0)
        checks["withdraw_all"] = (
            strelton.get_consent() == () and len(server.requests()) == 2
        )
        strelton.close()
        direct = Transport(
            TransportConfig(endpoint=server.base_url, mode="at_exit")
        )
        direct.send({"message": "queued"})
        purged = direct.purge()
        flushed = direct.flush(2.0)
        direct.close()
        checks["transport_purge"] = (
            purged >= 1
            and direct.stats()["purged"] >= 1
            and flushed
            and len(server.requests()) == 2
        )
        strelton.init(dsn=dsn, mode="at_exit")
        strelton.capture_message("queued facade")
        strelton.withdraw_consent()
        strelton.flush(2.0)
        checks["facade_purge"] = len(server.requests()) == 2
        strelton.close()
        print(json.dumps(checks, sort_keys=True))
        return 0 if all(checks.values()) else 1
    finally:
        server.stop()


def _raises(expected: type[BaseException], func: Callable[[], object]) -> bool:
    try:
        func()
    except expected:
        return True
    except Exception:
        return False
    return False


if __name__ == "__main__":
    raise SystemExit(main())

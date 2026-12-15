import json
import os
from collections.abc import Callable

from ingest.simulator import IngestServer

import strelton
from strelton.config import Config, ConfigError
from strelton.dedupe import Deduplicator, event_fingerprint
from strelton.filters import ErrorFilter, FilterError

KEY = "bra_test_" + "f" * 24
ENV_KEYS = (
    "STRELTON_IGNORE_ERRORS",
    "STRELTON_CONTROL_FLOW",
    "STRELTON_DEDUPE_WINDOW",
    "STRELTON_DEDUPE_MAX_ENTRIES",
)


class IgnoredError(Exception):
    pass


def _raises(exc_type: type[BaseException], func: Callable[[], object]) -> bool:
    try:
        func()
    except exc_type:
        return True
    return False


def main() -> int:
    saved = {key: os.environ.get(key) for key in ENV_KEYS}
    server = IngestServer().start()
    dsn = f"http://{KEY}@127.0.0.1:{server.port}/demo"
    try:
        filter_policy = ErrorFilter(
            ("type:ValueError", "module:app.db", "message:*boom*")
        )
        checks = {
            "filter_type": filter_policy.classify(
                {"type": "ValueError", "message": "plain"}
            ).drop,
            "filter_module": filter_policy.classify(
                {
                    "type": "KeyError",
                    "message": "plain",
                    "frames": [{"module": "app.db.users", "in_app": True}],
                }
            ).drop,
            "filter_message": filter_policy.classify(
                {"type": "KeyError", "message": "big boom", "frames": []}
            ).drop,
            "filter_keep": not filter_policy.classify(
                {"type": "KeyError", "message": "ordinary", "frames": []}
            ).drop,
            "filter_control_flow": ErrorFilter().classify(
                {"type": "KeyboardInterrupt", "message": ""}
            ).drop,
            "filter_framework": ErrorFilter().classify(
                {"type": "HTTPException", "message": ""}
            ).drop,
            "filter_capture": not ErrorFilter(
                (), control_flow="capture"
            ).classify({"type": "KeyboardInterrupt", "message": ""}).drop,
            "filter_invalid": _raises(
                FilterError, lambda: ErrorFilter(("type:",))
            ),
            "filter_too_long": _raises(
                FilterError, lambda: ErrorFilter(("message:" + "x" * 300,))
            ),
            "filter_too_many": _raises(
                FilterError, lambda: ErrorFilter(tuple(f"e{i}" for i in range(129)))
            ),
        }

        clock = [0.0]
        dedupe = Deduplicator(10.0, 2, clock=lambda: clock[0])
        first = dedupe.check("fingerprint")
        second = dedupe.check("fingerprint")
        clock[0] = 10.0
        third = dedupe.check("fingerprint")
        clock[0] = 11.0
        dedupe.check("other")
        dedupe.check("third")
        checks.update(
            {
                "dedupe_first": not first.suppressed,
                "dedupe_second": second.suppressed and second.suppressed_count == 1,
                "dedupe_window": not third.suppressed and third.suppressed_count == 1,
                "dedupe_bounded": len(dedupe.stats()) <= 2,
                "dedupe_disabled": not Deduplicator(0).check("x").suppressed,
            }
        )
        event = {
            "type": "ValueError",
            "message": "same",
            "frames": [{"module": "app", "function": "run", "in_app": True}],
        }
        checks["fingerprint_stable"] = event_fingerprint(event) == event_fingerprint(
            dict(event)
        )
        changed = dict(event)
        changed["message"] = "different"
        checks["fingerprint_changes"] = event_fingerprint(event) != event_fingerprint(
            changed
        )
        checks["fingerprint_explicit"] = (
            event_fingerprint({"fingerprint": "custom"}) == "custom"
        )

        config = Config.from_environment(
            {
                "STRELTON_IGNORE_ERRORS": "ValueError,module:app.db,message:*boom*",
                "STRELTON_CONTROL_FLOW": "capture",
                "STRELTON_DEDUPE_WINDOW": "5.5",
                "STRELTON_DEDUPE_MAX_ENTRIES": "10",
            }
        )
        checks.update(
            {
                "config_ignore": config.ignore_errors
                == ("ValueError", "module:app.db", "message:*boom*"),
                "config_control": config.control_flow == "capture",
                "config_window": config.dedupe_window == 5.5,
                "config_entries": config.dedupe_max_entries == 10,
                "config_invalid": _raises(
                    ConfigError,
                    lambda: Config.from_environment(
                        {"STRELTON_CONTROL_FLOW": "invalid"}
                    ),
                ),
            }
        )

        os.environ["STRELTON_IGNORE_ERRORS"] = "type:IgnoredError"
        os.environ["STRELTON_DEDUPE_WINDOW"] = "5.0"
        seen: list[dict[str, object]] = []
        initialized = strelton.init(
            dsn=dsn,
            dry_run=True,
            mode="inline",
            handler=seen.append,
        )
        ignored_id = strelton.capture_exception(IgnoredError("hidden"))
        first_id = strelton.capture_exception(ValueError("same"))
        second_id = strelton.capture_exception(ValueError("same"))
        stats = strelton.get_dedupe_stats()
        checks.update(
            {
                "facade_init": initialized,
                "facade_ignore": ignored_id is None and len(seen) == 1,
                "facade_dedupe": first_id is not None
                and second_id is None
                and len(seen) == 1,
                "facade_stats": len(stats) == 1
                and next(iter(stats.values()))["suppressed"] == 1,
            }
        )
        strelton.clear_dedupe()
        checks["facade_clear"] = strelton.get_dedupe_stats() == {}
        strelton.close()

        os.environ.pop("STRELTON_IGNORE_ERRORS", None)
        os.environ.pop("STRELTON_CONTROL_FLOW", None)
        control_seen: list[dict[str, object]] = []
        strelton.init(
            dsn=dsn,
            dry_run=True,
            mode="inline",
            handler=control_seen.append,
        )
        strelton.capture_exception(KeyboardInterrupt())
        checks["facade_control_drop"] = not control_seen
        strelton.close()

        os.environ["STRELTON_CONTROL_FLOW"] = "capture"
        capture_seen: list[dict[str, object]] = []
        strelton.init(
            dsn=dsn,
            dry_run=True,
            mode="inline",
            handler=capture_seen.append,
        )
        strelton.capture_exception(SystemExit(2))
        checks["facade_control_capture"] = (
            len(capture_seen) == 1 and capture_seen[0].get("type") == "SystemExit"
        )
        strelton.close()

        print(json.dumps(checks, sort_keys=True))
        return 0 if all(checks.values()) else 1
    finally:
        strelton.close()
        server.stop()
        for key, value in saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


if __name__ == "__main__":
    raise SystemExit(main())

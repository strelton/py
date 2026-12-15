import json
import logging
from types import SimpleNamespace

from ingest.simulator import IngestServer

import strelton
from strelton.logs import (
    LogPolicy,
    LogSampler,
    StreltonLogHandler,
    capture_log,
    extract_template,
    install_log_handler,
    json_logger_adapter,
    loguru_sink,
    structlog_processor,
)

KEY = "bra_test_" + "g" * 24


def main() -> int:
    server = IngestServer().start()
    dsn = f"http://{KEY}@127.0.0.1:{server.port}/demo"
    checks: dict[str, bool] = {}
    try:
        checks["init"] = strelton.init(dsn=dsn, mode="inline")
        checks["public"] = strelton.capture_log(
            "public api 7", attributes={"user_id": 7}
        ) is not None
        strelton.flush(2.0)
        public = _last(server)
        checks["public_event"] = (
            public.get("event_type") == "log"
            and public.get("level") == "info"
            and public.get("template") == "public api <num>"
            and public.get("attributes", {}).get("user_id") == 7
        )

        strelton.capture_log(
            "user 123 did 456",
            attributes={"user_id": 5, "secret": "hidden"},
        )
        strelton.flush(2.0)
        log_event = _last(server)
        checks["template"] = log_event.get("template") == "user <num> did <num>"
        checks["allowlist"] = "secret" not in log_event.get("attributes", {})

        strelton.capture_log(
            "db failed",
            level="error",
            exception=ValueError("boom"),
            attributes={"request_id": "req-1"},
        )
        strelton.flush(2.0)
        error_event = _last(server)
        checks["exception_promoted"] = (
            error_event.get("event_type") == "exception"
            and error_event.get("type") == "ValueError"
            and error_event.get("message") == "boom"
            and error_event.get("log_template") == "db failed"
        )

        sampler = LogSampler(rates={"info": 0.0}, seed=1)
        checks["sample_drop"] = (
            sampler.allow("info") is False
            and sampler.allow("error") is True
            and capture_log("dropped", sampler=sampler) is None
            and capture_log("kept", "error", sampler=sampler) is not None
            and sampler.snapshot()["dropped"].get("info", 0) >= 1
        )

        checks["template_extract"] = (
            extract_template("user 42 in 'abc' at 0x1234")
            == "user <num> in <str> at 0x?"
        )

        logger = logging.getLogger("app.drill.logs")
        logger.handlers = []
        logger.propagate = False
        logger.setLevel(logging.INFO)
        handler = install_log_handler(logger, sampler=None)
        checks["handler_idempotent"] = (
            install_log_handler(logger) is handler
            and isinstance(handler, StreltonLogHandler)
        )
        logger.warning("handler 9", extra={"request_id": "req-9"})
        strelton.flush(2.0)
        handled = _last(server)
        checks["handler"] = (
            handled.get("level") == "warning"
            and handled.get("template") == "handler <num>"
            and handled.get("attributes", {}).get("request_id") == "req-9"
        )
        logging.addLevelName(35, "CUSTOM")
        logger.log(35, "custom 10")
        strelton.flush(2.0)
        custom = _last(server)
        checks["custom_level"] = custom.get("level") == "warning"
        logger.removeHandler(handler)
        handler.close()

        extra_logger = logging.getLogger("app.drill.logs.extra")
        extra_logger.handlers = []
        extra_logger.propagate = False
        extra_logger.setLevel(logging.INFO)
        extra_handler = install_log_handler(
            extra_logger, policy=LogPolicy(allowed_attributes=None)
        )
        extra_logger.info("extra %d", 11, extra={"order_id": "o-11"})
        strelton.flush(2.0)
        extra = _last(server)
        extra_attributes = extra.get("attributes", {})
        checks["handler_extra"] = (
            extra.get("message") == "extra 11"
            and extra_attributes.get("order_id") == "o-11"
            and extra_attributes.get("sentry.message.parameters.0") == 11
            and extra_attributes.get("sentry.message.template") == "extra %d"
            and extra_attributes.get("sentry.origin") == "auto.logger.log"
        )
        extra_logger.removeHandler(extra_handler)
        extra_handler.close()

        strelton.logger.info("public {user}", user="u-1")
        strelton.flush(2.0)
        public_parameter = _last(server)
        public_attributes = public_parameter.get("attributes", {})
        checks["logger_parameters"] = (
            public_parameter.get("message") == "public u-1"
            and public_attributes.get("sentry.message.parameters.user") == "u-1"
            and public_attributes.get("sentry.message.template") == "public {user}"
            and public_attributes.get("sentry.origin") == "auto.logger.log"
        )

        structlog_processor(
            SimpleNamespace(name="struct"),
            "info",
            {"event": "struct 3", "user_id": 3, "password": "x"},
        )
        strelton.flush(2.0)
        structured = _last(server)
        checks["structlog"] = (
            structured.get("logger") == "struct"
            and structured.get("template") == "struct <num>"
            and structured.get("attributes", {}).get("user_id") == 3
            and "password" not in structured.get("attributes", {})
        )

        record = {
            "level": SimpleNamespace(name="INFO"),
            "message": "loguru 4",
            "name": "loguru-app",
            "exception": None,
            "extra": {"request_id": "req-4"},
        }
        loguru_sink(SimpleNamespace(record=record))
        strelton.flush(2.0)
        loguru = _last(server)
        checks["loguru"] = (
            loguru.get("logger") == "loguru-app"
            and loguru.get("template") == "loguru <num>"
            and loguru.get("attributes", {}).get("request_id") == "req-4"
        )

        json_logger_adapter(
            {
                "message": "json 5",
                "level": "warning",
                "logger": "json-app",
                "status_code": 500,
            }
        )
        strelton.flush(2.0)
        json_event = _last(server)
        checks["json"] = (
            json_event.get("logger") == "json-app"
            and json_event.get("template") == "json <num>"
            and json_event.get("attributes", {}).get("status_code") == 500
        )
    finally:
        strelton.close()
        server.stop()
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


def _last(server: IngestServer) -> dict[str, object]:
    requests = server.requests()
    if not requests:
        return {}
    payload = requests[-1].get("payload", {})
    return payload if isinstance(payload, dict) else {}


if __name__ == "__main__":
    raise SystemExit(main())

import json
from datetime import timezone

import strelton
from strelton.core.dedupe import event_fingerprint
from strelton.core.matching import match_regex_list
from strelton.integrations.apscheduler import (
    _get_interval_schedule,
    _get_timezone_name,
)
from strelton.integrations.web import WSGIMiddleware
from strelton.observability.transport import _rate_limit_seconds


def main() -> int:
    events: list[dict] = []

    def before_breadcrumb(crumb, hint):
        if crumb.get("message") == "drop":
            return None
        crumb["data"] = {"kept": True}
        return crumb

    def before_send(event, hint):
        if event.get("message") == "drop":
            return None
        if event.get("message") == "raise":
            raise RuntimeError("before_send failed")
        if event.get("type") == "check_in" and event.get("monitor_slug") == "dropped":
            return None
        event["sent"] = True
        return event

    def scrubber(event):
        if event.get("message") == "scrubber-raise":
            raise RuntimeError("scrubber failed")
        event["scrubbed"] = True
        return event

    initialized = strelton.init(
        dsn="https://bra_pub_test@localhost/1",
        dry_run=True,
        tracing=True,
        integrations=[],
        default_integrations=True,
        auto_enabling_integrations=True,
        disabled_integrations=[],
        traces_sampler=lambda context: 1.0,
        before_send=before_send,
        before_breadcrumb=before_breadcrumb,
        event_scrubber=scrubber,
        attach_stacktrace=True,
        server_name="api-1",
        dist="build-7",
        max_breadcrumbs=5,
        send_default_pii=True,
        handler=events.append,
    )
    try:
        strelton.add_breadcrumb(crumb={"category": "ui", "message": "click", "type": "user"})
        strelton.add_breadcrumb(category="ui", message="drop")
        breadcrumbs = strelton.get_breadcrumbs()
        strelton.set_tag("service", "checkout")
        strelton.set_tags({"region": "eu"})
        strelton.set_context("runtime", {"python": "3.13"})
        strelton.set_extra("attempt", 2)
        strelton.set_user({"id": "user-1"})
        strelton.set_level("info")
        strelton.set_attribute("tenant", "acme")
        strelton.set_attributes({"plan": "pro"})
        strelton.remove_attribute("plan")
        strelton.capture_message("default")
        default_level = events[-1].get("level") == "info"
        dropped_id = strelton.capture_message("drop")
        dropped = dropped_id is None and not any(
            event.get("message") == "drop" for event in events
        )
        dropped_checkin = strelton.capture_checkin(
            monitor_slug="dropped", status="in_progress"
        )
        raised_id = strelton.capture_message("raise")
        processor_id = strelton.capture_message("scrubber-raise")
        processor_event = next(
            event for event in reversed(events) if event.get("message") == "scrubber-raise"
        )
        message_id = strelton.capture_message("hello", level="warning")
        message_event = events[-1]
        strelton.add_attachment(b"hello", filename="notes.txt", content_type="text/plain")
        strelton.capture_event({"type": "message", "message": "second"}, {"hint": True})
        attachment_event = events[-1]
        strelton.add_attachment(path="/nonexistent/strelton-missing.txt")
        strelton.capture_message("missing attachment")
        missing_attachment_event = events[-1]
        exception_id = strelton.capture_exception((ValueError, ValueError("boom"), None))
        exception_event = events[-1]
        exception_last_id = strelton.last_event_id()
        metric_count = strelton.metrics.count("requests", 1, attributes={"route": "/"})
        metric_gauge = strelton.metrics.gauge("queue", 3, attributes={"worker": "a"})
        metric_dist = strelton.metrics.distribution("latency", 12.5, attributes={"route": "/"})
        log_id = strelton.logger.info("logged")
        strelton.profiler.start_profiler()
        strelton.profiler.stop_profiler()
        profile_summary = strelton.profiler.current_profiler().summary()
        strelton.new_trace()
        with strelton.start_transaction("checkout") as transaction:
            traceparent = strelton.get_traceparent()
            with strelton.start_span("child") as child:
                child_ok = child.parent_span_id == transaction.span_id
            with strelton.start_span("nonfinite") as special:
                special.set_attribute("positive_inf", float("inf"))
                special.set_attribute("not_a_number", float("nan"))
            strelton.set_transaction_name("checkout.renamed")
            renamed = transaction.name == "checkout.renamed"
        special_span = next(
            event for event in reversed(events) if event.get("name") == "nonfinite"
        )
        strelton.start_session("application")
        strelton.end_session()
        session_event = next(
            event for event in reversed(events) if event.get("event_type") == "session"
        )
        check_in_id = strelton.crons.capture_checkin(
            monitor_slug="nightly",
            status="in_progress",
            monitor_config={"schedule": {"type": "interval", "value": 5, "unit": "minute"}},
        )
        check_in_event = events[-1]
        strelton.capture_checkin(
            monitor_slug="nightly",
            status="ok",
            duration=1.5,
            monitor_config={"schedule": {"type": "interval", "value": 5, "unit": "minute"}},
        )
        finished_check_in = events[-1]

        def wsgi_app(environ, start_response):
            start_response("200 OK", [("Content-Type", "text/plain")])
            return [b"ok"]

        WSGIMiddleware(wsgi_app, tracing=True)(
            {
                "REQUEST_METHOD": "get",
                "PATH_INFO": "/parity",
                "wsgi.url_scheme": "https",
                "HTTP_HOST": "example.test:8443",
                "SERVER_PORT": "8443",
                "REMOTE_ADDR": "203.0.113.9",
                "HTTP_USER_AGENT": "parity-drill",
            },
            lambda status, headers, exc_info=None: None,
        )
        http_span = next(
            event
            for event in reversed(events)
            if event.get("type") == "span" and event.get("op") == "http.server"
        )
        transport_dropped = strelton.get_telemetry()["transport"]["dropped"]
        checks = {
            "initialized": initialized is True,
            "breadcrumb_before_send": len(breadcrumbs) == 1
            and breadcrumbs[0].get("type") == "user"
            and breadcrumbs[0].get("data") == {"kept": True},
            "message_id": isinstance(message_id, str) and len(message_id) == 32,
            "scope_tags": message_event.get("tags")
            == {"service": "checkout", "region": "eu"},
            "scope_context": message_event.get("contexts", {}).get("runtime")
            == {"python": "3.13"},
            "scope_extra": message_event.get("extra") == {"attempt": 2},
            "scope_user": message_event.get("user") == {"id": "user-1"},
            "scope_attributes": message_event.get("attributes") == {"tenant": "acme"},
            "message_level": message_event.get("level") == "warning",
            "default_message_level": default_level,
            "before_send_drop": dropped,
            "checkin_drop_returns_none": dropped_checkin is None,
            "before_send_raises_drops": raised_id is None
            and not any(event.get("message") == "raise" for event in events),
            "processor_raises_keeps_event": isinstance(processor_id, str)
            and processor_event.get("sent") is True,
            "client_report_drops": transport_dropped >= 3,
            "before_send": message_event.get("sent") is True,
            "scrubber": message_event.get("scrubbed") is True,
            "stacktrace": bool(message_event.get("stacktrace")),
            "stacktrace_in_app": any(
                frame.get("in_app") and frame.get("abs_path")
                for frame in message_event.get("stacktrace", {}).get("frames", [])
            )
            and any(
                not frame.get("in_app")
                for frame in message_event.get("stacktrace", {}).get("frames", [])
                if str(frame.get("module", "")).startswith("strelton")
            ),
            "server_name": message_event.get("server_name") == "api-1",
            "dist": message_event.get("dist") == "build-7",
            "last_event_id": exception_last_id == exception_id,
            "attachment": attachment_event.get("attachments", [{}])[0].get("sha256")
            == "2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824",
            "attachment_data": attachment_event.get("attachments", [{}])[0].get("data")
            == "aGVsbG8=",
            "attachment_missing": any(
                item.get("name") == "strelton-missing.txt" and item.get("size") == 0
                for item in missing_attachment_event.get("attachments", [])
            ),
            "exception": exception_event.get("event_type") == "exception"
            and exception_event.get("type") == "ValueError",
            "metric_count": isinstance(metric_count, str),
            "metric_gauge": isinstance(metric_gauge, str),
            "metric_distribution": isinstance(metric_dist, str),
            "log": isinstance(log_id, str),
            "profiler": profile_summary.get("samples") is not None,
            "traceparent": isinstance(traceparent, str)
            and traceparent.startswith("00-")
            and transaction.trace_id in traceparent,
            "child_span": child_ok,
            "nonfinite_attributes": special_span.get("attributes", {}).get(
                "positive_inf"
            )
            == "inf"
            and special_span.get("attributes", {}).get("not_a_number") == "nan",
            "transaction_name": renamed,
            "session": session_event.get("status") == "ok"
            and session_event.get("mode") == "application",
            "fingerprint_list": len(event_fingerprint({"fingerprint": ["a", "b"]})) == 64,
            "rate_limit_header": _rate_limit_seconds("60:organization") == 60.0,
            "rate_limit_longest": _rate_limit_seconds(
                "60:organization, 120:error"
            )
            == 120.0,
            "regex_empty": match_regex_list("value", [""]) is True,
            "regex_invalid": match_regex_list("value", ["["]) is False,
            "crons_event": check_in_event.get("monitor_slug") == "nightly"
            and check_in_event.get("monitor_config", {})
            .get("schedule", {})
            .get("unit")
            == "minute"
            and isinstance(check_in_id, str)
            and len(check_in_id) == 32,
            "crons_finish": finished_check_in.get("status") == "ok"
            and finished_check_in.get("duration") == 1.5
            and finished_check_in.get("check_in_id") != check_in_id,
            "http_start_attributes": http_span.get("attributes", {}).get(
                "http.request.method"
            )
            == "GET"
            and http_span.get("attributes", {}).get("url.path") == "/parity"
            and http_span.get("attributes", {}).get("server.address")
            == "example.test"
            and http_span.get("attributes", {}).get("server.port") == 8443
            and http_span.get("attributes", {}).get("client.address")
            == "203.0.113.9"
            and http_span.get("attributes", {}).get("http.response.status_code")
            == 200
            and http_span.get("attributes", {}).get("user_agent.original")
            == "parity-drill",
            "apscheduler_interval": _get_interval_schedule(300)
            == {"type": "interval", "value": 5, "unit": "minute"}
            and _get_interval_schedule(90) is None,
            "apscheduler_timezone": _get_timezone_name(timezone.utc) == "UTC",
        }
        print(json.dumps(checks, sort_keys=True))
        return 0 if all(checks.values()) else 1
    finally:
        strelton.close()


if __name__ == "__main__":
    raise SystemExit(main())

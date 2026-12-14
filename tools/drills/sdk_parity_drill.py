import json

import strelton
from strelton.core.dedupe import event_fingerprint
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
        event["sent"] = True
        return event

    def scrubber(event):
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
        traces_sampler=lambda context: 0.5,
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
        strelton.capture_message("drop")
        dropped = not any(event.get("message") == "drop" for event in events)
        message_id = strelton.capture_message("hello", level="warning")
        message_event = events[-1]
        strelton.add_attachment(b"hello", filename="notes.txt", content_type="text/plain")
        strelton.capture_event({"type": "message", "message": "second"}, {"hint": True})
        attachment_event = events[-1]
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
            strelton.set_transaction_name("checkout.renamed")
            renamed = transaction.name == "checkout.renamed"
        strelton.start_session("application")
        strelton.end_session()
        session_event = next(
            event for event in reversed(events) if event.get("event_type") == "session"
        )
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
            "before_send": message_event.get("sent") is True,
            "scrubber": message_event.get("scrubbed") is True,
            "stacktrace": bool(message_event.get("stacktrace")),
            "server_name": message_event.get("server_name") == "api-1",
            "dist": message_event.get("dist") == "build-7",
            "last_event_id": exception_last_id == exception_id,
            "attachment": attachment_event.get("attachments", [{}])[0].get("sha256")
            == "2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824",
            "attachment_data": attachment_event.get("attachments", [{}])[0].get("data")
            == "aGVsbG8=",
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
            "transaction_name": renamed,
            "session": session_event.get("status") == "ok"
            and session_event.get("mode") == "application",
            "fingerprint_list": len(event_fingerprint({"fingerprint": ["a", "b"]})) == 64,
            "rate_limit_header": _rate_limit_seconds("60:organization") == 60.0,
        }
        print(json.dumps(checks, sort_keys=True))
        return 0 if all(checks.values()) else 1
    finally:
        strelton.close()


if __name__ == "__main__":
    raise SystemExit(main())

from __future__ import annotations

import builtins
import importlib
import logging
import threading
import time

import pytest
import strelton
from strelton import _facade
from strelton.core.import_hook import register_import_callback
from strelton.integrations import registry
from strelton.observability import tracing
from strelton.observability.transport import Transport, TransportConfig


def test_import_hook_uses_meta_path_not_builtins(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(tmp_path))
    (tmp_path / "strelton_import_probe.py").write_text("VALUE = 1\n")

    seen: list[str] = []
    register_import_callback(seen.append)
    module = importlib.import_module("strelton_import_probe")

    assert module.VALUE == 1
    assert "strelton_import_probe" in seen
    assert getattr(builtins.__import__, "__module__", "") == "builtins"


def test_unknown_init_option_warns_with_hint(caplog):
    key = "dedupe_windw_probe"
    with caplog.at_level(logging.WARNING, logger="strelton"):
        strelton.init("https://bra_pub_example@localhost/1", dry_run=True, **{key: 1})
    try:
        messages = [record.getMessage() for record in caplog.records]
        assert any(key in message for message in messages)
        assert any("did you mean" in message for message in messages)
    finally:
        strelton.close(timeout=0.1)


def test_unknown_init_option_raises_in_strict_mode():
    try:
        with pytest.raises(TypeError, match="did you mean"):
            strelton.init(
                "https://bra_pub_example@localhost/1",
                dry_run=True,
                strict=True,
                dedupe_windw_strict_probe=1,
            )
    finally:
        strelton.close(timeout=0.1)


def test_configure_tracing_accepts_sink():
    events: list[dict] = []
    tracing.configure_tracing(True, 1.0, sink=events.append)
    span = tracing.start_span("sink-probe")
    span.finish()
    assert events and events[0]["name"] == "sink-probe"
    assert strelton.active_span_count() == 0


def test_active_spans_are_counted_and_released():
    tracing.configure_tracing(True, 1.0)
    tracing.set_span_sink(lambda event: None)
    before = tracing.active_span_count()
    span = tracing.start_span("probe")
    assert tracing.active_span_count() == before + 1
    span.finish()
    assert tracing.active_span_count() == before


def test_flush_waits_for_in_flight_spans():
    strelton.init("https://bra_pub_example@localhost/1", dry_run=True)
    try:
        tracing.configure_tracing(True, 1.0)
        tracing.set_span_sink(lambda event: None)
        span = tracing.start_span("slow")
        thread = threading.Thread(target=lambda: (time.sleep(0.05), span.finish()))
        thread.start()
        assert strelton.flush(timeout=2.0) is True
        thread.join(timeout=1.0)
        assert not thread.is_alive()
        assert tracing.active_span_count() == 0
    finally:
        strelton.close(timeout=0.1)


def test_transport_stats_account_for_every_event():
    transport = Transport(TransportConfig(endpoint="http://example.invalid/e", mode="dry_run"))
    try:
        for _ in range(3):
            assert transport.send({"event_id": "x"}) is True
        stats = transport.stats()
        assert stats["generated"] == 3
        assert stats["sent"] == 3
        assert stats["balanced"] is True
        assert stats["generated"] == (
            stats["delivered"]
            + stats["dropped"]
            + stats["rejected"]
            + stats["queued"]
            + stats["in_flight"]
        )
    finally:
        transport.close(timeout=0.1)


def test_transport_stats_account_for_failed_delivery():
    transport = Transport(
        TransportConfig(
            endpoint="http://127.0.0.1:1/e",
            mode="inline",
            timeout=0.2,
            max_retries=0,
            breaker_threshold=100,
        )
    )
    try:
        assert transport.send({"event_id": "x"}) is False
        stats = transport.stats()
        assert stats["generated"] == 1
        assert stats["dropped"] >= 1
        assert stats["balanced"] is True
    finally:
        transport.close(timeout=0.1)


def test_enriched_event_does_not_duplicate_frames():
    event = _facade._enrich(
        {"type": "ValueError", "message": "boom", "frames": [{"file": "a.py"}]}
    )
    assert "frames" not in event
    assert event["exception"]["values"][0]["stacktrace"]["frames"] == [{"file": "a.py"}]


def test_integration_health_reports_instrumented_state():
    Flask = pytest.importorskip("flask").Flask
    from strelton.integrations.frameworks import install_flask

    app = Flask(__name__)
    install_flask(app)
    status = registry.integration_status("flask")
    assert status["state"] in {"INSTRUMENTED", "VERIFIED"}
    health = registry.integration_health()
    assert "flask" in health["instrumented"] + health["verified"]

from __future__ import annotations

from strelton.observability.transport import Transport, TransportConfig
from tests.test_transport_reliability import _EnvelopeServer


def test_time_window_reaches_50_events_per_request():
    with _EnvelopeServer() as server:
        transport = Transport(
            TransportConfig(
                endpoint=server.endpoint,
                mode="thread",
                workers=2,
                batch_size=64,
                batch_window=0.02,
                max_retries=0,
            )
        )
        try:
            for index in range(1000):
                assert transport.send({"event_id": f"evt-{index}"})
            assert transport.flush(10.0) is True
            stats = transport.stats()
        finally:
            transport.close()
        assert stats["balanced"] is True, stats
        assert stats["accounted"] == stats["generated"] == 1000
        delivered = sum(len(request["items"]) for request in server.requests)
        assert delivered == 1000
        assert len(server.requests) <= 20


def test_overflow_spools_instead_of_dropping_errors():
    with _EnvelopeServer() as server:
        transport = Transport(
            TransportConfig(
                endpoint=server.endpoint,
                mode="thread",
                workers=2,
                batch_size=32,
                batch_window=0.01,
                max_queue=50,
                max_retries=0,
                spool_on_overflow=True,
            )
        )
        try:
            for index in range(2000):
                assert transport.send({"event_id": f"evt-{index}"})
            assert transport.flush(20.0) is True
            stats = transport.stats()
        finally:
            transport.close()
        assert stats["dropped"] == 0, stats
        assert stats["delivered"] == 2000, stats
        assert stats["balanced"] is True


def test_retry_budget_stops_a_failing_storm():
    with _EnvelopeServer(mode="reject_all") as server:
        transport = Transport(
            TransportConfig(
                endpoint=server.endpoint,
                mode="thread",
                workers=1,
                batch_size=10,
                max_queue=100,
                max_retries=20,
                retry_budget=0.0,
                retry_budget_min=2,
                base_backoff=0.001,
                max_backoff=0.002,
            )
        )
        try:
            for index in range(100):
                transport.send({"event_id": f"evt-{index}"})
            transport.flush(5.0)
            stats = transport.stats()
        finally:
            transport.close()
        assert stats["retries"] <= 2, stats
        assert len(server.requests) <= 110


def test_adaptive_concurrency_backs_off_on_failures():
    with _EnvelopeServer(mode="reject_all") as server:
        transport = Transport(
            TransportConfig(
                endpoint=server.endpoint,
                mode="thread",
                workers=4,
                batch_size=1,
                max_queue=200,
                max_retries=0,
                retry_budget=0.0,
                retry_budget_min=0,
            )
        )
        try:
            for index in range(100):
                transport.send({"event_id": f"evt-{index}"})
            transport.flush(5.0)
            stats = transport.stats()
        finally:
            transport.close()
        assert stats["concurrency_limit"] == 1, stats


def test_20k_instant_burst_loses_no_events():
    with _EnvelopeServer() as server:
        transport = Transport(
            TransportConfig(
                endpoint=server.endpoint,
                mode="thread",
                workers=4,
                batch_size=64,
                batch_window=0.02,
                max_queue=1000,
                max_retries=0,
                spool_on_overflow=True,
            )
        )
        try:
            for index in range(20000):
                assert transport.send({"event_id": f"evt-{index}", "level": "error"})
            report = transport.flush_report(60.0)
            stats = transport.stats()
        finally:
            transport.close()
        assert report["flushed"] is True
        assert report["ok"] is True
        assert report["lossless"] is True
        assert report["delivered"] == 20000
        assert stats["dropped"] == 0
        assert stats["balanced"] is True


def test_adaptive_batching_sends_sparse_events_immediately():
    with _EnvelopeServer() as server:
        transport = Transport(
            TransportConfig(
                endpoint=server.endpoint,
                mode="thread",
                workers=1,
                batch_size=64,
                batch_window=0.5,
                adaptive_batching=True,
                adaptive_hysteresis=1,
                max_retries=0,
            )
        )
        try:
            for index in range(4):
                assert transport.send({"event_id": f"sparse-{index}"})
                assert transport.flush(2.0) is True
            stats = transport.stats()
        finally:
            transport.close()
        assert stats["batch_mode"] == "immediate", stats
        assert len(server.requests) == 4
        assert [len(request["items"]) for request in server.requests] == [1, 1, 1, 1]


def test_adaptive_batching_keeps_batches_under_load():
    with _EnvelopeServer() as server:
        transport = Transport(
            TransportConfig(
                endpoint=server.endpoint,
                mode="thread",
                workers=2,
                batch_size=64,
                batch_window=0.02,
                adaptive_batching=True,
                adaptive_hysteresis=3,
                max_retries=0,
            )
        )
        try:
            for index in range(1000):
                assert transport.send({"event_id": f"load-{index}"})
            assert transport.flush(10.0) is True
            stats = transport.stats()
        finally:
            transport.close()
        assert stats["batch_mode"] == "batch", stats
        assert stats["adaptive_switches"] == 0, stats
        assert len(server.requests) <= 20
        assert max(len(request["items"]) for request in server.requests) > 1

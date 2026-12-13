import asyncio
import json
from types import SimpleNamespace

from ingest.simulator import IngestServer

import strelton
from strelton.queues import (
    consume_span,
    extract_headers,
    inject_headers,
    instrument_aio_pika,
    instrument_arq,
    instrument_dramatiq,
    instrument_huey,
    instrument_kafka_producer,
    instrument_pika,
    instrument_rq,
    publish_span,
)

KEY = "bra_test_" + "q" * 24


def main() -> int:
    server = IngestServer().start()
    dsn = f"http://{KEY}@127.0.0.1:{server.port}/demo"
    checks: dict[str, bool] = {}
    try:
        checks["init"] = strelton.init(
            dsn=dsn,
            mode="inline",
            tracing=True,
            traces_sample_rate=1.0,
        )

        with publish_span("orders", message_id="m-1") as published:
            injected = inject_headers()
            extracted = extract_headers(published.headers)
            checks["headers"] = (
                "traceparent" in published.headers
                and injected == published.headers
                and extracted is not None
                and extracted.trace_id == published.span.trace_id
            )
            with consume_span(
                "orders",
                headers=published.headers,
                message_id="m-1",
                attempt=2,
            ) as consumed:
                checks["continuation"] = (
                    consumed.span.trace_id == published.span.trace_id
                    and consumed.span.parent_span_id == published.span.span_id
                )
        strelton.flush(2.0)
        spans = _spans(server)
        publish_event = _find(spans, "queue.publish")
        consume_event = _find(spans, "queue.consume")
        checks["publish_span"] = (
            publish_event.get("attributes", {}).get("messaging.destination")
            == "orders"
            and publish_event.get("attributes", {}).get("messaging.message_id")
            == "m-1"
        )
        checks["consume_span"] = (
            consume_event.get("trace_id") == publish_event.get("trace_id")
            and consume_event.get("parent_span_id") == publish_event.get("span_id")
            and consume_event.get("attributes", {}).get("messaging.attempt") == 2
        )

        class FakeKafka:
            def __init__(self) -> None:
                self.headers: list[tuple[bytes, bytes]] = []

            def send(self, topic: str, **kwargs: object) -> str:
                sent = kwargs.get("headers")
                self.headers = sent if isinstance(sent, list) else []
                return topic

        kafka = FakeKafka()
        checks["kafka"] = (
            instrument_kafka_producer(kafka).send(
                "events",
                b"value",
                headers=[(b"existing", b"1")],
            )
            == "events"
        )
        kafka_headers = {key.decode(): value.decode() for key, value in kafka.headers}
        checks["kafka_headers"] = (
            kafka_headers.get("existing") == "1"
            and "traceparent" in kafka_headers
        )

        class FakePika:
            def __init__(self) -> None:
                self.properties = None

            def basic_publish(
                self,
                exchange: str,
                routing_key: str,
                body: object,
                properties: object = None,
            ) -> str:
                self.properties = properties
                return routing_key

        pika = FakePika()
        checks["pika"] = (
            instrument_pika(pika).basic_publish(
                "exchange",
                "route",
                b"body",
                properties=SimpleNamespace(headers={"existing": "1"}),
            )
            == "route"
        )
        pika_headers = getattr(pika.properties, "headers", {})
        checks["pika_headers"] = (
            pika_headers.get("existing") == "1"
            and "traceparent" in pika_headers
        )

        class FakeRQ:
            name = "rq"

            def __init__(self) -> None:
                self.meta = {}

            def enqueue(self, function: object, *args: object, **kwargs: object) -> str:
                meta = kwargs.get("meta")
                self.meta = meta if isinstance(meta, dict) else {}
                return "job"

        rq = FakeRQ()
        checks["rq"] = (
            instrument_rq(rq).enqueue(lambda: None, meta={"existing": "1"})
            == "job"
        )
        checks["rq_headers"] = (
            rq.meta.get("existing") == "1"
            and "traceparent" in rq.meta.get("strelton", {})
        )

        class FakeDramatiq:
            def __init__(self) -> None:
                self.message = SimpleNamespace(message_id="d-1", options={})

            def enqueue(self, message: object, **kwargs: object) -> str:
                return "queued"

        dramatiq = FakeDramatiq()
        checks["dramatiq"] = (
            instrument_dramatiq(dramatiq).enqueue(dramatiq.message) == "queued"
        )
        checks["dramatiq_headers"] = (
            "traceparent" in dramatiq.message.options.get("strelton", {})
        )

        class FakeHuey:
            def enqueue(self, task: object, *args: object, **kwargs: object) -> str:
                return "queued"

        checks["huey"] = (
            instrument_huey(FakeHuey()).enqueue(lambda: None) == "queued"
        )

        class FakeArq:
            async def enqueue_job(self, function: object, **kwargs: object) -> str:
                return "job"

        checks["arq"] = (
            asyncio.run(
                instrument_arq(FakeArq()).enqueue_job(
                    lambda: None,
                    _job_id="a-1",
                )
            )
            == "job"
        )

        class FakeAioPika:
            async def publish(
                self,
                message: object,
                routing_key: str = "",
                **kwargs: object,
            ) -> str:
                return routing_key

        message = SimpleNamespace(headers={"existing": "1"})
        checks["aio_pika"] = (
            asyncio.run(
                instrument_aio_pika(FakeAioPika()).publish(message, "route")
            )
            == "route"
        )
        checks["aio_pika_headers"] = (
            message.headers.get("existing") == "1"
            and "traceparent" in message.headers
        )

        try:
            with consume_span("orders", message_id="bad"):
                raise ValueError("consumer failed")
        except ValueError:
            pass
        strelton.flush(2.0)
        checks["consume_error"] = _find(
            _spans(server),
            "queue.consume",
            status="error",
        ) != {}
    finally:
        strelton.close()
        server.stop()
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


def _spans(server: IngestServer) -> list[dict[str, object]]:
    return [
        payload
        for request in server.requests()
        if isinstance(payload := request.get("payload"), dict)
        and payload.get("type") == "span"
    ]


def _find(
    spans: list[dict[str, object]],
    op: str,
    *,
    status: str = "",
) -> dict[str, object]:
    for event in reversed(spans):
        if event.get("op") != op:
            continue
        if status and event.get("status") != status:
            continue
        return event
    return {}


if __name__ == "__main__":
    raise SystemExit(main())

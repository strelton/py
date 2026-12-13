from __future__ import annotations

import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any, Optional

from strelton.observability.tracing import (
    TraceContext,
    continue_trace,
    current_span,
    propagation_headers,
    start_span,
    start_transaction,
)


@dataclass
class QueueEnvelope:
    queue: str
    message_id: str
    headers: dict[str, str]
    span: Any


@dataclass
class ConsumeContext:
    queue: str
    message_id: str
    headers: dict[str, str]
    span: Any


class _PublishContext:
    def __init__(
        self,
        queue: str,
        message_id: Optional[str],
        headers: Optional[Mapping[str, Any]],
        attributes: Optional[Mapping[str, Any]],
    ) -> None:
        self.queue = str(queue)
        self.message_id = str(message_id or uuid.uuid4().hex)
        self._provided_headers = {
            str(key): str(value) for key, value in (headers or {}).items()
        }
        self._attributes = dict(attributes or {})
        self.span: Any = None
        self.envelope = QueueEnvelope(self.queue, self.message_id, {}, None)

    def __enter__(self) -> QueueEnvelope:
        values: dict[str, Any] = {
            "messaging.system": "queue",
            "messaging.destination": self.queue,
            "messaging.message_id": self.message_id,
            "messaging.operation": "publish",
        }
        values.update(self._attributes)
        self.span = start_span(
            f"publish {self.queue}",
            op="queue.publish",
            attributes=values,
        )
        self.span.__enter__()
        self.envelope.headers = {
            **self._provided_headers,
            **propagation_headers(self.span),
        }
        self.envelope.span = self.span
        return self.envelope

    def __exit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        if self.span is not None:
            self.span.set_status(
                "error" if exc is not None else "ok",
                type(exc).__name__ if exc is not None else "",
            )
            self.span.finish()


class _ConsumeContext:
    def __init__(
        self,
        queue: str,
        headers: Optional[Mapping[str, Any]],
        message_id: Optional[str],
        attempt: int,
        attributes: Optional[Mapping[str, Any]],
    ) -> None:
        self.queue = str(queue)
        self.message_id = str(message_id or uuid.uuid4().hex)
        self.headers = {
            str(key): str(value) for key, value in (headers or {}).items()
        }
        self.attempt = max(0, int(attempt))
        self._attributes = dict(attributes or {})
        self.span: Any = None
        self.context = ConsumeContext(self.queue, self.message_id, self.headers, None)

    def __enter__(self) -> ConsumeContext:
        values: dict[str, Any] = {
            "messaging.system": "queue",
            "messaging.destination": self.queue,
            "messaging.message_id": self.message_id,
            "messaging.operation": "consume",
            "messaging.attempt": self.attempt,
        }
        values.update(self._attributes)
        self.span = start_transaction(
            f"consume {self.queue}",
            op="queue.consume",
            attributes=values,
            trace_context=continue_trace(self.headers),
        )
        self.span.__enter__()
        self.context.span = self.span
        return self.context

    def __exit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        if self.span is not None:
            self.span.set_status(
                "error" if exc is not None else "ok",
                type(exc).__name__ if exc is not None else "",
            )
            self.span.finish()


def publish_span(
    queue: str,
    *,
    message_id: Optional[str] = None,
    headers: Optional[Mapping[str, Any]] = None,
    attributes: Optional[Mapping[str, Any]] = None,
) -> _PublishContext:
    return _PublishContext(queue, message_id, headers, attributes)


def consume_span(
    queue: str,
    *,
    headers: Optional[Mapping[str, Any]] = None,
    message_id: Optional[str] = None,
    attempt: int = 0,
    attributes: Optional[Mapping[str, Any]] = None,
) -> _ConsumeContext:
    return _ConsumeContext(queue, headers, message_id, attempt, attributes)


def inject_headers(headers: Optional[Mapping[str, Any]] = None) -> dict[str, str]:
    result = {str(key): str(value) for key, value in (headers or {}).items()}
    span = current_span()
    if span is not None:
        result.update(propagation_headers(span))
    return result


def extract_headers(headers: Mapping[str, Any]) -> Optional[TraceContext]:
    return continue_trace(headers)


class _RQQueueProxy:
    def __init__(self, queue: Any, target: Optional[str]) -> None:
        self._queue = queue
        self._target = str(target or getattr(queue, "name", "rq"))

    def enqueue(self, function: Any, *args: Any, **kwargs: Any) -> Any:
        with publish_span(
            self._target,
            message_id=kwargs.get("job_id"),
            attributes={"messaging.system": "rq"},
        ) as envelope:
            meta = kwargs.get("meta")
            kwargs["meta"] = {
                **(meta if isinstance(meta, dict) else {}),
                "strelton": envelope.headers,
            }
            return self._queue.enqueue(function, *args, **kwargs)

    def enqueue_call(self, function: Any, *args: Any, **kwargs: Any) -> Any:
        return self.enqueue(function, *args, **kwargs)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._queue, name)


def instrument_rq(queue: Any, target: Optional[str] = None) -> Any:
    return _RQQueueProxy(queue, target)


class _DramatiqBrokerProxy:
    def __init__(self, broker: Any, target: Optional[str]) -> None:
        self._broker = broker
        self._target = target or "dramatiq"

    def enqueue(self, message: Any, *, queue_name: Optional[str] = None) -> Any:
        target = queue_name or self._target
        with publish_span(
            target,
            message_id=getattr(message, "message_id", None),
            attributes={"messaging.system": "dramatiq"},
        ) as envelope:
            options = getattr(message, "options", None)
            if isinstance(options, dict):
                options["strelton"] = envelope.headers
            return self._broker.enqueue(message, queue_name=queue_name)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._broker, name)


def instrument_dramatiq(broker: Any, target: Optional[str] = None) -> Any:
    return _DramatiqBrokerProxy(broker, target)


class _HueyProxy:
    def __init__(self, huey: Any, target: Optional[str]) -> None:
        self._huey = huey
        self._target = target or "huey"

    def enqueue(self, task: Any, *args: Any, **kwargs: Any) -> Any:
        with publish_span(
            self._target,
            attributes={"messaging.system": "huey"},
        ):
            return self._huey.enqueue(task, *args, **kwargs)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._huey, name)


def instrument_huey(huey: Any, target: Optional[str] = None) -> Any:
    return _HueyProxy(huey, target)


class _ArqProxy:
    def __init__(self, pool: Any, target: Optional[str]) -> None:
        self._pool = pool
        self._target = target or "arq"

    async def enqueue_job(
        self,
        function: Any,
        *args: Any,
        _job_id: Optional[str] = None,
        **kwargs: Any,
    ) -> Any:
        with publish_span(
            self._target,
            message_id=_job_id,
            attributes={"messaging.system": "arq"},
        ):
            return await self._pool.enqueue_job(
                function,
                *args,
                _job_id=_job_id,
                **kwargs,
            )

    def __getattr__(self, name: str) -> Any:
        return getattr(self._pool, name)


def instrument_arq(pool: Any, target: Optional[str] = None) -> Any:
    return _ArqProxy(pool, target)


class _KafkaProducerProxy:
    def __init__(self, producer: Any, target: Optional[str]) -> None:
        self._producer = producer
        self._target = target or "kafka"

    def send(
        self,
        topic: str,
        value: Any = None,
        key: Any = None,
        headers: Any = None,
        **kwargs: Any,
    ) -> Any:
        with publish_span(
            topic or self._target,
            attributes={"messaging.system": "kafka"},
        ) as envelope:
            merged = _merge_kafka_headers(headers, envelope.headers)
            return self._producer.send(
                topic,
                value=value,
                key=key,
                headers=merged,
                **kwargs,
            )

    def __getattr__(self, name: str) -> Any:
        return getattr(self._producer, name)


def instrument_kafka_producer(producer: Any, target: Optional[str] = None) -> Any:
    return _KafkaProducerProxy(producer, target)


class _PikaChannelProxy:
    def __init__(self, channel: Any, target: Optional[str]) -> None:
        self._channel = channel
        self._target = target or "rabbitmq"

    def basic_publish(
        self,
        exchange: str,
        routing_key: str,
        body: Any,
        properties: Any = None,
        **kwargs: Any,
    ) -> Any:
        with publish_span(
            routing_key or exchange or self._target,
            attributes={"messaging.system": "rabbitmq"},
        ) as envelope:
            props = properties
            if props is None:
                props = SimpleNamespace(headers=dict(envelope.headers))
            else:
                current = getattr(props, "headers", None)
                props.headers = {
                    **(current if isinstance(current, dict) else {}),
                    **envelope.headers,
                }
            return self._channel.basic_publish(
                exchange,
                routing_key,
                body,
                properties=props,
                **kwargs,
            )

    def __getattr__(self, name: str) -> Any:
        return getattr(self._channel, name)


def instrument_pika(channel: Any, target: Optional[str] = None) -> Any:
    return _PikaChannelProxy(channel, target)


class _AioPikaExchangeProxy:
    def __init__(self, exchange: Any, target: Optional[str]) -> None:
        self._exchange = exchange
        self._target = target or "rabbitmq"

    async def publish(
        self,
        message: Any,
        routing_key: str = "",
        **kwargs: Any,
    ) -> Any:
        with publish_span(
            routing_key or self._target,
            attributes={"messaging.system": "rabbitmq"},
        ) as envelope:
            current = getattr(message, "headers", None)
            message.headers = {
                **(current if isinstance(current, dict) else {}),
                **envelope.headers,
            }
            return await self._exchange.publish(message, routing_key, **kwargs)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._exchange, name)


def instrument_aio_pika(exchange: Any, target: Optional[str] = None) -> Any:
    return _AioPikaExchangeProxy(exchange, target)


def _merge_kafka_headers(headers: Any, propagation: Mapping[str, str]) -> Any:
    if isinstance(headers, Mapping):
        result = [
            (str(key).encode(), str(value).encode())
            for key, value in headers.items()
        ]
    elif headers is None:
        result = []
    else:
        result = [
            (
                key.encode() if isinstance(key, str) else key,
                value.encode() if isinstance(value, str) else value,
            )
            for key, value in headers
        ]
    result.extend(
        (str(key).encode(), str(value).encode())
        for key, value in propagation.items()
    )
    return result


__all__ = [
    "ConsumeContext",
    "QueueEnvelope",
    "consume_span",
    "extract_headers",
    "inject_headers",
    "instrument_aio_pika",
    "instrument_arq",
    "instrument_dramatiq",
    "instrument_huey",
    "instrument_kafka_producer",
    "instrument_pika",
    "instrument_rq",
    "publish_span",
]

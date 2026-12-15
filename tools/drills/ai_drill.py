import asyncio
import contextlib
import json
from dataclasses import dataclass

from strelton.ai import ContentPolicy, Price, PriceTable, instrument_ai_client
from strelton.tracing import configure_tracing, set_span_sink


@dataclass
class Usage:
    input_tokens: int
    output_tokens: int
    cached_tokens: int = 0


@dataclass
class Choice:
    message: dict
    finish_reason: str = "stop"


@dataclass
class Response:
    model: str
    usage: Usage
    choices: list
    output_text: str = "hello"


class Completions:
    def create(self, **kwargs):
        return Response("gpt-test", Usage(12, 5, 2), [Choice({"content": "hello"})])


class Chat:
    completions = Completions()


class Client:
    chat = Chat()


class Messages:
    def create(self, **kwargs):
        raise RuntimeError("upstream")


class Anthropic:
    messages = Messages()


class Stream:
    def __init__(self):
        self.items = iter([{"delta": "a"}, {"delta": "b"}])

    def __iter__(self):
        return self

    def __next__(self):
        return next(self.items)


class Streaming:
    def create(self, **kwargs):
        return Stream()


class FailingStream:
    def __init__(self):
        self.count = 0

    def __iter__(self):
        return self

    def __next__(self):
        self.count += 1
        if self.count == 1:
            return {"delta": "a"}
        raise RuntimeError("stream boom")


class FailingStreaming:
    def create(self, **kwargs):
        return FailingStream()


class AsyncStream:
    def __init__(self):
        self.items = iter([{"delta": "a"}, {"delta": "b"}])

    def __aiter__(self):
        return self

    async def __anext__(self):
        try:
            return next(self.items)
        except StopIteration:
            raise StopAsyncIteration from None


class AsyncStreaming:
    async def create(self, **kwargs):
        return AsyncStream()


class AsyncFailingStream:
    def __init__(self):
        self.count = 0

    def __aiter__(self):
        return self

    async def __anext__(self):
        self.count += 1
        if self.count == 1:
            return {"delta": "a"}
        raise RuntimeError("stream boom")


class AsyncFailingStreaming:
    async def create(self, **kwargs):
        return AsyncFailingStream()


class ClosingStream:
    def __init__(self):
        self.items = iter([{"delta": "a"}, {"delta": "b"}])
        self.closed = False

    def __iter__(self):
        return self

    def __next__(self):
        return next(self.items)

    def close(self):
        self.closed = True


class ClosingStreaming:
    def __init__(self):
        self.last = None

    def create(self, **kwargs):
        self.last = ClosingStream()
        return self.last


class AsyncClosingStream:
    def __init__(self):
        self.items = iter([{"delta": "a"}, {"delta": "b"}])
        self.closed = False

    def __aiter__(self):
        return self

    async def __anext__(self):
        try:
            return next(self.items)
        except StopIteration:
            raise StopAsyncIteration from None

    async def aclose(self):
        self.closed = True


class AsyncClosingStreaming:
    def __init__(self):
        self.last = None

    async def create(self, **kwargs):
        self.last = AsyncClosingStream()
        return self.last


class HostileResponse:
    @property
    def model(self):
        raise RuntimeError("model unavailable")

    @property
    def usage(self):
        raise RuntimeError("usage unavailable")

    @property
    def choices(self):
        raise RuntimeError("choices unavailable")

    @property
    def content(self):
        raise RuntimeError("content unavailable")


class HostileCompletions:
    def create(self, **kwargs):
        return HostileResponse()


class OptCompletions:
    def create(self, **kwargs):
        return Response("gpt-test", Usage(12, 5, 2), [Choice({"content": "hello"})])


class OptChat:
    completions = OptCompletions()


class OptClient:
    chat = OptChat()


def main() -> int:
    spans: list[dict] = []
    events: list[dict] = []
    configure_tracing(True, 1.0)
    set_span_sink(spans.append)
    prices = PriceTable()
    prices.set("openai", "gpt-test", Price(2.0, 4.0))
    client = Client()
    wrapped = instrument_ai_client(
        client, "openai", price_table=prices, handler=events.append
    )
    response = client.chat.completions.create(
        model="gpt-test", messages=[{"content": "secret"}]
    )
    checks = {
        "wrapped": wrapped == ["chat.completions.create"],
        "response": response.output_text == "hello",
        "event": events[-1]["type"] == "ai" and events[-1]["status"] == "ok",
        "tokens": events[-1]["input_tokens"] == 12
        and events[-1]["output_tokens"] == 5,
        "cached": events[-1]["cached_tokens"] == 2,
        "cost": events[-1]["estimated_cost"] == 0.000044,
        "finish": events[-1]["finish_reason"] == "stop",
        "span": spans[-1]["op"] == "ai"
        and spans[-1]["attributes"]["gen_ai.system"] == "openai",
        "content_off": "secret" not in json.dumps(spans[-1])
        and "prompt" not in events[-1],
        "idempotent": instrument_ai_client(client, "openai") == [],
    }

    events.clear()
    content = ContentPolicy(enabled=True, fields=("prompt", "completion"), max_chars=8)
    opt_client = OptClient()
    instrument_ai_client(
        opt_client,
        "openai",
        paths=("chat.completions.create",),
        handler=events.append,
        content_policy=content,
    )
    opt_client.chat.completions.create(model="gpt-test", messages=[{"content": "secret"}])
    checks["content_opt_in"] = "prompt" in events[-1] and "completion" in events[-1]

    failing = Anthropic()
    instrument_ai_client(failing, "anthropic", handler=events.append)
    with contextlib.suppress(RuntimeError):
        failing.messages.create(model="claude-test")
    checks["error"] = (
        events[-1]["status"] == "error" and events[-1]["error_type"] == "RuntimeError"
    )
    checks["error_span"] = spans[-1]["status"] == "error"

    stream_client = Streaming()
    instrument_ai_client(stream_client, "openai", paths=("create",), handler=events.append)
    stream = stream_client.create(model="gpt-stream")
    checks["stream_type"] = hasattr(stream, "__iter__")
    list(stream)
    checks["stream"] = (
        events[-1]["chunks"] == 2
        and events[-1]["time_to_first_token_ms"] is not None
    )

    failing_stream_client = FailingStreaming()
    instrument_ai_client(
        failing_stream_client, "openai", paths=("create",), handler=events.append
    )
    with contextlib.suppress(RuntimeError):
        list(failing_stream_client.create(model="gpt-stream"))
    checks["stream_error"] = (
        events[-1]["status"] == "error"
        and events[-1]["error_type"] == "RuntimeError"
        and spans[-1]["status"] == "error"
    )

    async def consume_async_stream() -> list:
        async_client = AsyncStreaming()
        instrument_ai_client(
            async_client, "openai", paths=("create",), handler=events.append
        )
        stream = await async_client.create(model="gpt-stream")
        return [chunk async for chunk in stream]

    checks["async_stream"] = len(asyncio.run(consume_async_stream())) == 2 and (
        events[-1]["chunks"] == 2
    )

    async def consume_async_stream_error() -> None:
        async_client = AsyncFailingStreaming()
        instrument_ai_client(
            async_client, "openai", paths=("create",), handler=events.append
        )
        stream = await async_client.create(model="gpt-stream")
        async for _ in stream:
            pass

    with contextlib.suppress(RuntimeError):
        asyncio.run(consume_async_stream_error())
    checks["async_stream_error"] = (
        events[-1]["status"] == "error"
        and events[-1]["error_type"] == "RuntimeError"
        and spans[-1]["status"] == "error"
    )

    hostile_client = HostileCompletions()

    def broken_handler(event):
        raise RuntimeError("handler failed")

    instrument_ai_client(
        hostile_client,
        "openai",
        paths=("create",),
        handler=broken_handler,
        content_policy=ContentPolicy(enabled=True),
    )
    span_count = len(spans)
    hostile_result = hostile_client.create(messages=["hello"])
    checks["hostile_response"] = (
        isinstance(hostile_result, HostileResponse)
        and len(spans) == span_count + 1
        and spans[-1]["attributes"]["gen_ai.request.model"] == "unknown"
    )

    closing_client = ClosingStreaming()
    instrument_ai_client(
        closing_client, "openai", paths=("create",), handler=events.append
    )
    closing_stream = closing_client.create(model="gpt-stream")
    next(closing_stream)
    closing_stream.close()
    checks["stream_close"] = (
        closing_client.last.closed
        and events[-1]["chunks"] == 1
        and spans[-1]["op"] == "ai"
    )

    async def consume_async_close() -> AsyncClosingStreaming:
        async_client = AsyncClosingStreaming()
        instrument_ai_client(
            async_client, "openai", paths=("create",), handler=events.append
        )
        stream = await async_client.create(model="gpt-stream")
        await stream.__anext__()
        await stream.aclose()
        return async_client

    async_client = asyncio.run(consume_async_close())
    checks["async_stream_close"] = (
        async_client.last.closed
        and events[-1]["chunks"] == 1
        and spans[-1]["op"] == "ai"
    )
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())

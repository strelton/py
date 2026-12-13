import asyncio
import contextlib
import json

from strelton.streaming import WebSocketSession, instrument_async_stream, instrument_stream
from strelton.tracing import configure_tracing, set_span_sink


def main() -> int:
    spans: list[dict] = []
    events: list[dict] = []
    configure_tracing(True, 1.0)
    set_span_sink(spans.append)

    def chunks():
        yield b"a"
        yield b"bc"

    checks = {
        "sync": list(instrument_stream(chunks(), name="body", handler=events.append))
        == [b"a", b"bc"],
        "sync_event": events[-1]["chunks"] == 2
        and events[-1]["bytes"] == 3
        and spans[-1]["op"] == "stream.stream",
    }

    async def async_chunks():
        yield "x"
        yield "yz"

    async def run() -> list[str]:
        return [
            item
            async for item in instrument_async_stream(
                async_chunks(), name="events", kind="sse", handler=events.append
            )
        ]

    checks["async"] = asyncio.run(run()) == ["x", "yz"]
    checks["async_event"] = events[-1]["kind"] == "sse" and events[-1]["bytes"] == 3

    def failing():
        yield b"a"
        raise RuntimeError("stream broke")

    with contextlib.suppress(RuntimeError):
        list(instrument_stream(failing(), name="broken", handler=events.append))
    checks["stream_error"] = events[-1]["status"] == "error" and spans[-1]["status"] == "error"

    with WebSocketSession("chat", handler=events.append) as socket:
        socket.record_sent(5)
        socket.record_received(7)
        socket.record_received(3)
    checks["websocket"] = (
        events[-1]["sent"] == 1
        and events[-1]["received"] == 2
        and events[-1]["bytes_received"] == 10
        and spans[-1]["op"] == "websocket"
    )
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())

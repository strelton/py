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
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())

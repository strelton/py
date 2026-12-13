import asyncio
import contextlib
import json

from strelton.data_apps import (
    gradio_app,
    nicegui_app,
    panel_app,
    reflex_app,
    shiny_app,
    streamlit_app,
)
from strelton.scrapy_integration import ScrapyMiddleware, instrument_scrapy_callback
from strelton.tracing import configure_tracing, set_span_sink


class Spider:
    name = "shop"


def main() -> int:
    spans: list[dict] = []
    events: list[dict] = []
    configure_tracing(True, 1.0)
    set_span_sink(spans.append)

    @instrument_scrapy_callback
    def parse(response):
        return [{"title": "a"}, {"title": "b"}]

    checks = {
        "callback": len(parse(None)) == 2,
        "callback_event": events == [],
    }
    instrumented = instrument_scrapy_callback(
        lambda response: [{"title": "a"}], spider_name="shop", handler=events.append
    )
    instrumented(None)
    checks["scrapy"] = (
        events[-1]["type"] == "scrapy"
        and events[-1]["spider"] == "shop"
        and events[-1]["items"] == 1
        and spans[-1]["op"] == "scrapy"
    )

    def failing(response):
        raise RuntimeError("blocked")

    with contextlib.suppress(RuntimeError):
        instrument_scrapy_callback(failing, spider_name="shop", handler=events.append)(None)
    checks["scrapy_error"] = events[-1]["status"] == "error"

    middleware = ScrapyMiddleware(handler=events.append)
    items = list(middleware.process_spider_output(None, [1, 2], Spider()))
    checks["middleware"] = items == [1, 2] and events[-1]["spider"] == "shop"

    @streamlit_app("dashboard", handler=events.append)
    def render(value):
        return value * 2

    checks["streamlit"] = render(2) == 4 and events[-1]["kind"] == "streamlit"
    checks["data_span"] = spans[-1]["op"] == "data_app"

    @gradio_app(handler=events.append)
    async def render_async(value):
        return value + 1

    checks["gradio"] = asyncio.run(render_async(2)) == 3 and events[-1]["kind"] == "gradio"

    for kind, decorator in (
        ("panel", panel_app),
        ("nicegui", nicegui_app),
        ("reflex", reflex_app),
        ("shiny", shiny_app),
    ):
        @decorator(handler=events.append)
        def render_more(value, _kind=kind):
            return value

        checks[kind] = render_more(1) == 1 and events[-1]["kind"] == kind

    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())

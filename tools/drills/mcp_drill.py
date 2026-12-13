import asyncio
import contextlib
import json

from strelton.mcp import MCPServerInstrumentation, instrument_mcp_client
from strelton.tracing import configure_tracing, set_span_sink


class Session:
    def __init__(self):
        self.calls = []

    def call_tool(self, name, arguments=None):
        self.calls.append(arguments)
        return {"content": "ok"}

    def read_resource(self, uri):
        return "data"

    def get_prompt(self, name):
        raise RuntimeError("missing")

    async def list_tools(self):
        return ["search"]


def main() -> int:
    spans: list[dict] = []
    events: list[dict] = []
    configure_tracing(True, 1.0)
    set_span_sink(spans.append)
    session = Session()
    wrapped = instrument_mcp_client(session, handler=events.append, session_id="s-1")
    checks = {
        "wrapped": wrapped == [
            "call_tool",
            "read_resource",
            "get_prompt",
            "list_tools",
        ],
        "tool": session.call_tool("search", {"secret": "hidden"})["content"] == "ok",
        "event": events[-1]["type"] == "mcp"
        and events[-1]["target"] == "search"
        and events[-1]["session_id"] == "s-1",
        "no_args": "hidden" not in json.dumps(events[-1])
        and "hidden" not in json.dumps(spans[-1]),
        "span": spans[-1]["op"] == "mcp.client"
        and spans[-1]["attributes"]["mcp.method"] == "call_tool",
        "idempotent": instrument_mcp_client(session) == [],
    }
    with contextlib.suppress(RuntimeError):
        session.get_prompt("missing")
    checks["error"] = events[-1]["status"] == "error" and spans[-1]["status"] == "error"

    async def run() -> bool:
        return await session.list_tools() == ["search"]

    checks["async"] = asyncio.run(run())

    server_events: list[dict] = []
    server = MCPServerInstrumentation(handler=server_events.append)

    @server.tool("lookup")
    def lookup(value: str) -> str:
        return value.upper()

    checks["server_tool"] = lookup("x") == "X"
    checks["server_event"] = (
        server_events[-1]["direction"] == "server"
        and server_events[-1]["target"] == "lookup"
        and spans[-1]["op"] == "mcp.server"
    )
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())

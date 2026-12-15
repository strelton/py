import asyncio
import contextlib
import json

from strelton.ai_agents import agent_run, agent_step
from strelton.tracing import configure_tracing, set_span_sink


def main() -> int:
    spans: list[dict] = []
    events: list[dict] = []
    configure_tracing(True, 1.0)
    set_span_sink(spans.append)
    checks: dict[str, bool] = {}

    @agent_step(kind="tool", handler=events.append)
    def search(query):
        return ["doc"]

    @agent_step(kind="retriever", handler=events.append)
    def fetch(doc_id):
        return {"id": doc_id}

    @agent_step(kind="chain", handler=events.append)
    def answer(question):
        return search(question)[0] + str(fetch(1))

    with agent_run("assistant", run_id="run-1", handler=events.append) as run:
        checks["result"] = answer("q") == "doc{'id': 1}"
        checks["steps"] = [step["kind"] for step in run.steps] == [
            "tool",
            "retriever",
            "chain",
        ]

    checks["run_event"] = events[-1]["kind"] == "run" and events[-1]["run_id"] == "run-1"
    checks["step_events"] = [event["kind"] for event in events[:-1]] == [
        "tool",
        "retriever",
        "chain",
    ]
    checks["spans"] = spans[0]["op"] == "ai.tool" and spans[-1]["op"] == "ai.agent"

    @agent_step(kind="tool")
    async def async_tool(value):
        return value * 2

    checks["async"] = asyncio.run(async_tool(3)) == 6

    @agent_step(kind="tool", handler=events.append)
    def failing():
        raise RuntimeError("tool down")

    with contextlib.suppress(RuntimeError):
        failing()
    checks["error"] = events[-1]["status"] == "error" and any(
        span["status"] == "error" for span in spans
    )

    events.clear()
    with contextlib.suppress(RuntimeError), agent_run(
        "failing", run_id="run-err", handler=events.append
    ):
        raise RuntimeError("run down")
    checks["run_error"] = (
        events[-1]["kind"] == "run"
        and events[-1]["status"] == "error"
        and events[-1]["error_type"] == "RuntimeError"
        and spans[-1]["status"] == "error"
    )

    def broken_handler(event):
        raise RuntimeError("handler failed")

    with agent_run("guarded", handler=broken_handler) as guarded:
        guarded.record("tool", "noop", 1.0)
    checks["handler_error"] = True
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())

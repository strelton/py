import asyncio
import json

from strelton.ai_budgets import (
    AIBudgetManager,
    AIStreamTracker,
    track_ai_async_stream,
    track_ai_stream,
)


def main() -> int:
    alerts: list[dict] = []
    budgets = AIBudgetManager(
        token_limit=100, cost_limit=1.0, alert_ratio=0.8, handler=alerts.append
    )
    first = budgets.record(tokens=80, cost=0.8, user_hash="user-a")
    checks = {
        "attribution": first.key == "user:user-a" and first.tokens == 80,
        "alert": first.alert is True and alerts[-1]["type"] == "ai_budget_alert",
    }
    second = budgets.record(tokens=30, cost=0.3, user_hash="user-a")
    checks["exceeded"] = second.exceeded is True and second.snapshot()["tokens"] == 110
    other = budgets.record(tokens=10, user_hash="user-b")
    checks["isolated"] = other.exceeded is False and other.tokens == 10
    tenant = budgets.record(tokens=10, tenant_hash="tenant-a")
    checks["tenant"] = tenant.key == "tenant:tenant-a"
    checks["snapshot"] = len(budgets.snapshot()) == 3
    checks["alert_once"] = len(alerts) == 1

    stream_events: list[dict] = []

    def chunks():
        yield "a"
        yield "b"

    checks["stream"] = list(
        track_ai_stream(chunks(), name="chat", handler=stream_events.append)
    ) == ["a", "b"]
    checks["stream_ok"] = (
        stream_events[-1]["chunks"] == 2
        and stream_events[-1]["status"] == "ok"
        and stream_events[-1]["first_token_ms"] is not None
    )
    generator = track_ai_stream(chunks(), name="aborted", handler=stream_events.append)
    next(generator)
    generator.close()
    checks["abort"] = (
        stream_events[-1]["status"] == "aborted"
        and stream_events[-1]["chunks"] == 1
    )

    async def async_chunks():
        yield "x"
        yield "y"

    async def run() -> list[str]:
        return [
            item
            async for item in track_ai_async_stream(
                async_chunks(), name="async", handler=stream_events.append
            )
        ]

    checks["async"] = asyncio.run(run()) == ["x", "y"]
    checks["async_ok"] = stream_events[-1]["chunks"] == 2
    tracker = AIStreamTracker("manual", handler=stream_events.append)
    tracker.chunk()
    checks["manual_abort"] = tracker.abort()["status"] == "aborted"
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())

import asyncio
import json

from strelton.ai.vector_stores import (
    VectorStoreTelemetry,
    detect_vector_store,
    instrument_vector_call,
    vector_store_span,
)


def main() -> int:
    events: list[dict] = []
    telemetry = VectorStoreTelemetry(max_calls=3, handler=events.append)

    @instrument_vector_call(
        store="qdrant",
        operation="search",
        telemetry=telemetry,
    )
    def search(query: str) -> list[dict]:
        return [{"id": "secret-1"}, {"id": "secret-2"}, {"id": "secret-3"}]

    @instrument_vector_call(
        store="pinecone",
        operation="query",
        telemetry=telemetry,
    )
    async def async_query(query: str) -> list[int]:
        return [1, 2]

    found = search("secret query")
    async_found = asyncio.run(async_query("secret query"))
    with vector_store_span("pgvector", "lookup", telemetry=telemetry) as state:
        state.result_count = 2
    try:
        with vector_store_span("chroma", "add", telemetry=telemetry):
            raise RuntimeError("secret failure")
    except RuntimeError:
        pass

    invalid = 0
    for call in (
        lambda: telemetry.record("", "search", duration_ms=1),
        lambda: telemetry.record("qdrant", "", duration_ms=1),
        lambda: telemetry.record("qdrant", "search", duration_ms=1, status="unknown"),
        lambda: telemetry.record("qdrant", "search", duration_ms=1, result_count=1.5),
        lambda: telemetry.record("qdrant", "search", duration_ms=-1),
    ):
        try:
            call()
        except ValueError:
            invalid += 1

    summary = telemetry.summary()
    event = telemetry.event()
    checks = {
        "decorator": len(found) == 3 and async_found == [1, 2],
        "detect": detect_vector_store("qdrant_client.http") == "qdrant"
        and detect_vector_store("chromadb.api") == "chroma"
        and detect_vector_store("faiss.swigfaiss") == "faiss"
        and detect_vector_store("pgvector.psycopg") == "pgvector"
        and detect_vector_store("unknown") is None,
        "bounded": summary["calls"] == 3
        and summary["stores"] == {"pgvector": 1, "chroma": 1, "pinecone": 1}
        and summary["operations"] == {"lookup": 1, "add": 1, "query": 1},
        "counts": summary["result_count"] == 4
        and summary["errors"] == 1
        and summary["max_duration_ms"] >= 0,
        "privacy": "secret" not in json.dumps(event).lower()
        and "secret" not in json.dumps(events).lower()
        and event["type"] == "vector_store_summary",
        "invalid": invalid == 5,
    }
    telemetry.reset()
    checks["reset"] = telemetry.summary()["calls"] == 0
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())

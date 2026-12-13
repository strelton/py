import asyncio
import json
from dataclasses import dataclass

from strelton.graphql import (
    current_operation,
    instrument_graphql_execute,
    instrument_resolver,
    operation_name,
    operation_type,
)
from strelton.tracing import configure_tracing, set_span_sink


@dataclass
class Result:
    data: object
    errors: object = None


def main() -> int:
    spans: list[dict] = []
    configure_tracing(True, 1.0)
    set_span_sink(spans.append)
    checks = {
        "name": operation_name("query Hero { name }") == "Hero",
        "anonymous": operation_name("{ name }") == "anonymous",
        "type": operation_type("mutation Save { save }") == "mutation",
    }

    def resolve_name(root, info):
        return "Ada"

    wrapped = instrument_resolver(resolve_name, parent_type="Hero")
    result = wrapped({}, None)
    checks["outside_operation"] = result == "Ada" and current_operation() is None

    def execute(query, variables=None):
        assert current_operation() is not None
        wrapped({}, None)
        return Result({"name": "Ada"})

    instrumented = instrument_graphql_execute(execute)
    output = instrumented("query Hero { name }", variables={"secret": "no"})
    checks["result"] = output.data == {"name": "Ada"}
    span = spans[-1]
    checks["span"] = (
        span["name"] == "graphql Hero"
        and span["op"] == "graphql"
        and span["attributes"].get("graphql.fields") == 1
    )
    checks["no_variables"] = "no" not in json.dumps(span)

    async def aexecute(query):
        wrapped({}, None)
        return Result({"name": "Ada"})

    async def run() -> bool:
        result = await instrument_graphql_execute(aexecute)("query Hero { name }")
        return result.data == {"name": "Ada"}

    checks["async"] = asyncio.run(run())

    def failing(query):
        wrapped({}, None)
        return Result(None, [{"message": "bad"}])

    instrument_graphql_execute(failing)("query Hero { name }")
    checks["errors"] = spans[-1]["status"] == "error"
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())

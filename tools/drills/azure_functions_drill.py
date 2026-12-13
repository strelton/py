import asyncio
import json

import strelton
from strelton import serverless


class Context:
    invocation_id = "inv-1"
    function_name = "orders"
    function_directory = "/home/site/wwwroot"


def main() -> int:
    checks = {
        "detect": serverless.is_azure_function({"FUNCTIONS_WORKER_RUNTIME": "python"}),
        "not_lambda": not serverless.is_lambda({"FUNCTIONS_WORKER_RUNTIME": "python"}),
    }

    @strelton.azure_function_handler(flush_timeout=0.01)
    def handler(payload, context):
        return payload["value"] * 2

    checks["sync"] = handler({"value": 3}, Context()) == 6

    @strelton.azure_function_handler(flush_timeout=0.01)
    async def async_handler(payload, context):
        return payload["value"] + 1

    checks["async"] = asyncio.run(async_handler({"value": 3}, Context())) == 4

    @strelton.azure_function_handler(flush_timeout=0.01)
    def failing(payload, context):
        raise RuntimeError("bad")

    try:
        failing({}, Context())
    except RuntimeError:
        checks["errors"] = True
    else:
        checks["errors"] = False
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())

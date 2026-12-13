import json

from strelton.runtime.deployment import (
    Deployment,
    deployment_event,
    detect_deployment,
    is_frozen,
    is_serverless,
)


def main() -> int:
    cases = {
        "aws-lambda": {"AWS_LAMBDA_FUNCTION_NAME": "fn", "AWS_REGION": "eu-west-1"},
        "azure-functions": {"FUNCTIONS_WORKER_RUNTIME": "python"},
        "vercel": {"VERCEL": "1", "VERCEL_ENV": "preview", "VERCEL_URL": "app.vercel.app"},
        "netlify": {"NETLIFY": "true", "NETLIFY_CONTEXT": "deploy-preview"},
        "modal": {"MODAL_TASK_ID": "task"},
        "cloud-run": {"K_SERVICE": "svc", "K_REVISION": "rev"},
        "fly": {"FLY_APP_NAME": "app", "FLY_REGION": "ams"},
        "railway": {"RAILWAY_ENVIRONMENT": "production"},
        "render": {"RENDER": "true", "RENDER_SERVICE_ID": "srv"},
        "heroku": {"DYNO": "web.1", "HEROKU_APP_NAME": "app"},
        "kubernetes": {"KUBERNETES_SERVICE_HOST": "10.0.0.1"},
        "github-actions": {"GITHUB_ACTIONS": "true"},
    }
    checks: dict[str, bool] = {}
    for name, env in cases.items():
        deployment = detect_deployment(env, frozen=False)
        checks[name] = deployment.name == name
    lambda_deployment = detect_deployment(cases["aws-lambda"], frozen=False)
    checks["lambda"] = (
        lambda_deployment.serverless is True
        and lambda_deployment.flush == "invocation"
        and lambda_deployment.runtime == "aws"
        and lambda_deployment.metadata["AWS_REGION"] == "eu-west-1"
    )
    vercel = detect_deployment(cases["vercel"], frozen=False)
    checks["vercel"] = (
        vercel.serverless is True
        and vercel.flush == "request"
        and vercel.environment == "preview"
    )
    fly = detect_deployment(cases["fly"], frozen=False)
    checks["fly"] = fly.serverless is False and fly.flush == "process"
    local = detect_deployment({}, frozen=False)
    checks["local"] = local.name in {"local", "docker"} and local.flush == "atexit"
    checks["precedence"] = (
        detect_deployment(
            {"AWS_LAMBDA_FUNCTION_NAME": "fn", "VERCEL": "1"}, frozen=False
        ).name
        == "aws-lambda"
    )
    checks["frozen_explicit"] = detect_deployment(
        {}, frozen=True
    ).frozen_kind == "explicit"
    checks["is_helpers"] = (
        is_serverless(cases["vercel"]) is True
        and is_serverless({}) is False
        and is_frozen() in {True, False}
    )
    events: list[dict] = []
    event = deployment_event(lambda_deployment, handler=events.append)
    checks["event"] = (
        event["type"] == "deployment"
        and events[0]["name"] == "aws-lambda"
        and "AWS_SECRET_ACCESS_KEY" not in events[0]["metadata"]
    )
    sample = Deployment(
        "x", "python", "production", "", False, "atexit", False, ""
    )
    checks["as_dict"] = isinstance(sample.as_dict(), dict)
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())

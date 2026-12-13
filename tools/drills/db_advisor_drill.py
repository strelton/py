import json

from strelton.db_advisor import DatabaseAdvisor


def main() -> int:
    advisor = DatabaseAdvisor(threshold=3, window=60.0)
    statement = "SELECT * FROM orders WHERE user_id = 42"
    for index in range(3):
        proposal = advisor.observe(
            statement,
            duration=0.01,
            system="postgres",
            frames=["shop.views.order_list"],
            timestamp=index,
        )
    checks = {
        "proposal": proposal is not None and proposal.kind == "eager_load",
        "count": proposal is not None and proposal.count == 3,
        "no_literal": proposal is not None and "42" not in proposal.statement,
        "confidence": proposal is not None and 0.5 <= proposal.confidence <= 0.95,
        "snapshot": len(advisor.proposals()) == 1,
    }
    explained = advisor.explain(
        "SELECT * FROM orders WHERE id = 1",
        lambda sql: {"sql": sql, "plan": "index scan"},
    )
    checks["explain"] = explained["plan"] == "index scan"
    checks["explain_sanitized"] = "1" not in explained["sql"]
    for bad in ("UPDATE orders SET total = 0", "DELETE FROM orders"):
        try:
            advisor.explain(bad, lambda sql: None)
        except ValueError:
            continue
        checks[f"reject_{bad.split()[0].lower()}"] = False
    checks.setdefault("reject_update", True)
    checks.setdefault("reject_delete", True)
    try:
        advisor.explain("SELECT 1", lambda sql: None, read_only=False)
    except PermissionError:
        checks["read_only_required"] = True
    else:
        checks["read_only_required"] = False
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())

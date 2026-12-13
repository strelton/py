import json

from strelton.ops.playbooks import (
    CanaryPlan,
    PlaybookDeniedError,
    PlaybookError,
    TuningAction,
    TuningPlaybook,
)
from strelton.runtime.hostagent import HostAgentLink, HostIdentity


def main() -> int:
    link = HostAgentLink(HostIdentity("host", 123, "boot", "deploy"))
    book = TuningPlaybook(min_samples=3)
    action = TuningAction("workers", 8, 1, 32)
    proposal = book.propose(
        "scale",
        action,
        before={"workers": 4},
        after={"workers": 8},
        headroom={"workers": 5},
        canary=CanaryPlan(10, 30),
        host_agent=link,
    )
    initial_status = proposal.status
    unapproved = False
    try:
        book.apply(proposal)
    except PlaybookDeniedError:
        unapproved = True
    book.approve(proposal, "alice")
    book.apply(proposal, host_agent=link)
    improved = book.verify(
        proposal,
        {"latency_p99": 100, "error_rate": 0.01, "throughput": 100},
        {"latency_p99": 80, "error_rate": 0.01, "throughput": 120},
        samples=5,
        host_agent=link,
    )
    improved_status = proposal.status
    baseline = book.undo(proposal, reason="manual", host_agent=link)
    headroom_denied = False
    try:
        book.propose(
            "too-big",
            TuningAction("workers", 16, 1, 32),
            before={"workers": 4},
            after={"workers": 16},
            headroom={"workers": 2},
        )
    except PlaybookDeniedError:
        headroom_denied = True
    regressed = book.propose(
        "regress",
        TuningAction("pool_size", 10, 1, 20),
        before={"pool_size": 5},
        after={"pool_size": 10},
    )
    book.approve(regressed, "bob")
    book.apply(regressed)
    regressed_result = book.verify(
        regressed,
        {"latency_p99": 100, "error_rate": 0.01},
        {"latency_p99": 130, "error_rate": 0.01},
        samples=5,
    )
    inconclusive = book.propose(
        "slow",
        TuningAction("cache_ttl_s", 60, 1, 3600),
        before={"cache_ttl_s": 30},
        after={"cache_ttl_s": 60},
    )
    book.approve(inconclusive, "carol")
    book.apply(inconclusive)
    inconclusive_result = book.verify(
        inconclusive,
        {"latency_p99": 100},
        {"latency_p99": 90},
        samples=1,
    )
    inconclusive_status = inconclusive.status
    baseline_after_undo = book.undo(inconclusive)
    invalid_action = False
    try:
        TuningAction("unknown", 1, 0, 2)
    except PlaybookError:
        invalid_action = True
    invalid_canary = False
    try:
        CanaryPlan(60)
    except PlaybookError:
        invalid_canary = True
    checks = {
        "proposal": proposal.name == "scale"
        and initial_status == "proposed"
        and proposal.action.kind == "workers"
        and proposal.canary.percent == 10.0,
        "unapproved": unapproved,
        "approved": proposal.approved_by == "alice",
        "improved": improved.verdict == "improved"
        and improved_status == "verified"
        and proposal.verdict == "improved",
        "receipts": [item.kind for item in book.receipts(proposal)]
        == ["proposal", "approval", "apply", "verification", "undo"],
        "undo": baseline == {"workers": 4} and proposal.status == "undone",
        "headroom": headroom_denied,
        "regressed": regressed_result.verdict == "regressed"
        and regressed.status == "undone"
        and [item.kind for item in book.receipts(regressed)][-2:]
        == ["verification", "undo"],
        "inconclusive": inconclusive_result.verdict == "inconclusive"
        and inconclusive_status == "inconclusive"
        and baseline_after_undo == {"cache_ttl_s": 30},
        "invalid": invalid_action and invalid_canary,
        "host_agent": link.stats()["queued"] == 4,
    }
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())

import base64
import json

from strelton.attachments import AttachmentPolicy, attach, capture_attachment


def main() -> int:
    policy = AttachmentPolicy(max_bytes=32, max_count=2)
    attachment = capture_attachment(
        "notes.txt", b"hello", content_type="text/plain", policy=policy
    )
    checks = {
        "metadata": attachment["name"] == "notes.txt"
        and attachment["size"] == 5
        and len(attachment["sha256"]) == 64,
        "content_off": "data" not in attachment,
        "content_on": base64.b64decode(
            capture_attachment(
                "notes.txt",
                b"hello",
                content_type="text/plain",
                policy=policy,
                include_content=True,
            )["data"]
        )
        == b"hello",
    }
    event: dict = {"message": "ok"}
    for index in range(3):
        attach(
            event,
            capture_attachment(
                f"part{index}.txt", b"x", content_type="text/plain", policy=policy
            ),
            policy=policy,
        )
    checks["bounded"] = len(event["attachments"]) == 2 and event["attachments_dropped"] == 1
    for name, data, content_type in (
        ("../secret.txt", b"x", "text/plain"),
        ("big.txt", b"x" * 64, "text/plain"),
        ("script.sh", b"x", "application/x-sh"),
    ):
        try:
            capture_attachment(name, data, content_type=content_type, policy=policy)
        except (TypeError, ValueError):
            checks[f"reject_{content_type}"] = True
        else:
            checks[f"reject_{content_type}"] = False
    checks["no_payload"] = "hello" not in json.dumps(attachment)
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())

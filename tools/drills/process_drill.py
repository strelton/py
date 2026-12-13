import json
import os

from strelton.process import (
    detect_process_model,
    install_fork_handler,
    next_sequence,
    process_identity,
    refresh_identity,
)


def main() -> int:
    identity = process_identity()
    first = next_sequence()
    second = next_sequence()
    refreshed = refresh_identity()
    callback_state = []
    install_fork_handler(lambda child: callback_state.append(child.pid))
    read_fd, write_fd = os.pipe()
    pid = os.fork()
    if pid == 0:
        os.close(read_fd)
        child = process_identity()
        child_sequence = next_sequence()
        payload = {
            "pid": child.pid,
            "process_id": child.process_id,
            "sequence": child_sequence,
            "callback": bool(callback_state),
        }
        os.write(write_fd, json.dumps(payload).encode("utf-8"))
        os.close(write_fd)
        os._exit(0)
    os.close(write_fd)
    with os.fdopen(read_fd, "rb") as handle:
        child_payload = json.loads(handle.read().decode("utf-8"))
    os.waitpid(pid, 0)
    checks = {
        "pid": identity.pid == os.getpid(),
        "model": detect_process_model()
        in {"single", "prefork", "container", "serverless"},
        "process_id": len(identity.process_id) == 32,
        "sequence": second == first + 1,
        "refreshed": refreshed.process_id != identity.process_id,
        "fork_pid": child_payload["pid"] != identity.pid,
        "fork_process_id": child_payload["process_id"] != identity.process_id,
        "fork_sequence": child_payload["sequence"] == 1,
        "fork_callback": bool(child_payload["callback"]),
    }
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())

import argparse
import sys
from collections.abc import Sequence
from typing import Optional

from strelton.cli import _CLIError, _run


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="strelton-run")
    parser.add_argument("-m", "--module")
    parser.add_argument("target", nargs="?")
    parser.add_argument("args", nargs=argparse.REMAINDER)
    parser.add_argument("--dsn")
    parser.add_argument("--name")
    parser.add_argument("--schedule")
    parser.add_argument("--environment")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--mode",
        default="thread",
        choices=("inline", "thread", "at_exit", "dry_run"),
    )
    args = parser.parse_args(sys.argv[1:] if argv is None else list(argv))
    try:
        result = _run(args)
    except _CLIError as exc:
        print(f"error: {exc.message}", file=sys.stderr)
        print(f"next: {exc.next_step}", file=sys.stderr)
        return 2
    return int(result.get("exit_code", 0))


__all__ = ["main"]


if __name__ == "__main__":
    raise SystemExit(main())

import sys
from collections.abc import Sequence
from typing import Optional

from strelton.cli import main as cli_main


def main(argv: Optional[Sequence[str]] = None) -> int:
    arguments = sys.argv[1:] if argv is None else list(argv)
    return cli_main(["run", *arguments])


__all__ = ["main"]


if __name__ == "__main__":
    raise SystemExit(main())

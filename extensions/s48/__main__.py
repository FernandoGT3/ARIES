"""Read-only S48 queries; never loads weights or invokes a graph."""

import argparse
import json
from pathlib import Path

from .workflow import audit, reopen


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("inspect", "audit"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("--revoked", action="store_true")
    args = parser.parse_args()
    print(
        json.dumps(
            (audit if args.command == "audit" else reopen)(args.directory, revoked=args.revoked),
            ensure_ascii=True,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()

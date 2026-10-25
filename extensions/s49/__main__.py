"""Read-only bundle query. This command cannot open a LIVE session."""

import argparse
import json
from pathlib import Path

from .verification import bundle_summary, inspect


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--session", action="store_true", help="Verify the supervisor receipt")
    args = parser.parse_args()
    value = inspect(args.bundle) if args.session else bundle_summary(args.bundle)
    print(json.dumps(value, sort_keys=True))


if __name__ == "__main__":
    main()

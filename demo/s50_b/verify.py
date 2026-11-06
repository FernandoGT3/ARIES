"""Read-only feedback integrity verification; prints hashes/counts, never rationale."""

import argparse
from pathlib import Path

from demo.s50_b.core import Store, require


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--expected-head")
    args = parser.parse_args()
    events = Store.read(args.directory)
    head = events[-1]["event_sha256"] if events else None
    require(args.expected_head is None or head == args.expected_head, "S50B_HEAD_MISMATCH")
    print({"status": "INTEGRITY_VERIFIED", "events": len(events), "head": head})


if __name__ == "__main__":
    main()

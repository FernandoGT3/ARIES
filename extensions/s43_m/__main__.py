"""Offline authored contextual demonstration; no model or cloud execution."""

import argparse
import json
from pathlib import Path
from typing import Any

from s37_p import synthetic
from s37_p.selection import SelectionParameters, plan
from s37_p.storage import new_directory
from s42_m.workflow import private

from aries.contracts import ContractError

from .workflow import prepare, reopen, run


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("demo", "inspect"):
        commands.add_parser(name).add_argument("directory", type=Path)
    args = parser.parse_args(argv)
    result: dict[str, Any]
    try:
        if args.command == "demo":
            root = new_directory(private(args.directory))
            workspace, history = synthetic.create(root / "inputs")
            plan(workspace, history, root / "plan", SelectionParameters())
            prepare(root / "plan", root / "snapshots")
            result = {
                "A_baseline": run(root / "snapshots", root / "baseline", mode="RULE_BASELINE"),
                "B_context": run(root / "snapshots", root / "context"),
                "C_no_context": run(root / "snapshots", root / "no-context", enabled=False),
                "D_invalid": run(root / "snapshots", root / "failure", failure="invalid"),
                "repeat": run(root / "snapshots", root / "repeat"),
            }
        else:
            value = reopen(args.directory)
            result = {"status": "VERIFIED_OFFLINE", "logical_sha256": value["logical_sha256"]}
    except (ContractError, OSError, ValueError, KeyError, TypeError):
        print(json.dumps({"status": "FAILED", "error": "INPUT_OR_CONTRACT_INVALID"}))
        return 2
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

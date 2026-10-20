"""Offline authored demonstration and private read-only inspection."""

import argparse
import json
from pathlib import Path

from s37_p import synthetic
from s37_p.selection import SelectionParameters, plan
from s37_p.storage import new_directory

from aries.contracts import ContractError
from aries.preprocessing import PreparedDocument

from .retrieval import Retriever
from .workflow import private, reopen, run


class UnavailableContext(Retriever):
    """Explicit negative control: context store unavailable, never invented hits."""

    def retrieve(self, prepared: PreparedDocument) -> dict[str, object]:
        raise OSError("CONTROLLED_CONTEXT_UNAVAILABLE")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    demo = commands.add_parser("demo")
    demo.add_argument("directory", type=Path)
    inspect = commands.add_parser("inspect")
    inspect.add_argument("directory", type=Path)
    execute = commands.add_parser("run")
    execute.add_argument("--plan", type=Path, required=True)
    execute.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "demo":
            root = new_directory(private(args.directory))
            workspace, history = synthetic.create(root / "inputs")
            plan(workspace, history, root / "plan", SelectionParameters())
            result = {
                "normal": run(root / "plan", root / "normal"),
                "replay": run(root / "plan", root / "replay"),
                "controlled_failure": run(
                    root / "plan", root / "failure", retriever=UnavailableContext()
                ),
            }
        elif args.command == "run":
            result = run(args.plan, args.output)
        else:
            result = reopen(args.directory)["report"]
    except (ContractError, OSError, ValueError, KeyError, TypeError):
        print(json.dumps({"status": "FAILED", "error": "INPUT_OR_CONTRACT_INVALID"}))
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

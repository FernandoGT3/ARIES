"""PYTHONPATH=src:extensions python -m s37_p; CLI estritamente offline."""

import argparse
import json
import re
import sqlite3
from pathlib import Path

from aries.contracts import ContractError

from .query import inspect, reopen, show
from .selection import SelectionParameters, plan
from .workflow import run


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    select = commands.add_parser("plan")
    select.add_argument("--workspace", type=Path, required=True)
    select.add_argument("--history", type=Path, required=True)
    select.add_argument("--output", type=Path, required=True)
    select.add_argument("--limit", type=int, default=20)
    select.add_argument("--document-id", action="append", default=[])
    select.add_argument("--source-id", action="append", default=[])
    execute = commands.add_parser("run")
    execute.add_argument("--plan", type=Path, required=True)
    execute.add_argument("--output", type=Path, required=True)
    for name in ("inspect", "show", "queue"):
        command = commands.add_parser(name)
        command.add_argument("directory", type=Path)
        if name == "show":
            command.add_argument("selection_key")
            command.add_argument(
                "--evidence-stage",
                choices=("classification", "mentions", "events", "summarization"),
            )
            command.add_argument("--evidence-index", type=int, default=0)
    args = parser.parse_args(argv)
    try:
        if args.command == "plan":
            result = plan(
                args.workspace,
                args.history,
                args.output,
                SelectionParameters(args.limit, tuple(args.document_id), tuple(args.source_id)),
            )
        elif args.command == "run":
            result = run(args.plan, args.output)
        elif args.command == "show":
            result = show(
                args.directory,
                args.selection_key,
                evidence_stage=args.evidence_stage,
                evidence_index=args.evidence_index,
            )
        elif args.command == "queue":
            result = reopen(args.directory)[1]["queue"]
        else:
            result = inspect(args.directory)
    except (ContractError, OSError, sqlite3.Error) as error:
        # Não imprimir paths, conteúdos ou mensagens de exceção que possam conter dados.
        reason = str(error) if re.fullmatch(r"[A-Z_]+", str(error)) else "INPUT_OR_CONTRACT_FAILURE"
        print(json.dumps({"status": "FAILED", "reason": reason}))
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

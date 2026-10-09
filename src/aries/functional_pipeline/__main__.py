"""Execução integrada e consulta privada offline do ARIES."""

import argparse
import json
import sqlite3
from pathlib import Path

from aries.contracts import ContractError
from aries.functional_pipeline.query import inspect, show
from aries.functional_pipeline.workflow import run


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("run-offline", "consolidate"):
        command = commands.add_parser(name)
        command.add_argument("--workspace", type=Path, required=True)
        command.add_argument("--classification-run", required=True)
        command.add_argument("--history-root", type=Path, required=True)
        command.add_argument("--output", type=Path, required=True)
        if name == "consolidate":
            for option in ("extraction-directory", "summary-directory", "priority-directory"):
                command.add_argument("--" + option, type=Path, required=True)
    inspection = commands.add_parser("inspect")
    inspection.add_argument("directory", type=Path)
    detail = commands.add_parser("show")
    detail.add_argument("directory", type=Path)
    detail.add_argument("--document-id", required=True)
    detail.add_argument(
        "--evidence-stage", choices=("classification", "mentions", "events", "summarization")
    )
    detail.add_argument("--evidence-index", type=int, default=0)
    args = parser.parse_args()
    try:
        if args.command == "inspect":
            value = inspect(args.directory)
        elif args.command == "show":
            value = show(
                args.directory,
                args.document_id,
                evidence_stage=args.evidence_stage,
                evidence_index=args.evidence_index,
            )
        else:
            previous = (
                (args.extraction_directory, args.summary_directory, args.priority_directory)
                if args.command == "consolidate"
                else None
            )
            value = run(
                args.workspace,
                args.classification_run,
                args.history_root,
                args.output,
                previous=previous,
            )
        print(json.dumps(value, ensure_ascii=False))
        return int(value.get("error_count", value.get("summary", {}).get("error_count", 0)) > 0)
    except (ContractError, OSError, ValueError, KeyError, TypeError, sqlite3.Error) as error:
        print(json.dumps({"state": "PROCESSING_ERROR", "error_type": type(error).__name__}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

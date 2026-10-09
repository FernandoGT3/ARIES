"""Execução e inspeção offline da fila experimental S34-P."""

import argparse
import json
import sqlite3
from pathlib import Path

from aries.contracts import ContractError
from aries.prioritization.workflow import inspect_run, run
from aries.repository import PersistenceError


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    execution = commands.add_parser("run", help="Priorizar resultados S31–S33 existentes")
    execution.add_argument("--workspace", type=Path, required=True)
    execution.add_argument("--classification-run", required=True)
    execution.add_argument("--extraction-directory", type=Path, required=True)
    execution.add_argument("--summary-directory", type=Path, required=True)
    execution.add_argument("--history-root", type=Path, default=Path("data"))
    execution.add_argument("--output", type=Path, required=True)
    inspection = commands.add_parser("inspect", help="Inspecionar integridade local e fila privada")
    inspection.add_argument("directory", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "inspect":
            result = inspect_run(args.directory)
            exit_code = int(result["summary"]["error_count"] > 0)
        else:
            result = run(
                args.workspace,
                args.classification_run,
                args.extraction_directory,
                args.summary_directory,
                args.history_root,
                args.output,
            )
            exit_code = int(result["error_count"] > 0)
    except (
        ContractError,
        PersistenceError,
        OSError,
        ValueError,
        KeyError,
        TypeError,
        sqlite3.Error,
    ) as error:
        print(json.dumps({"state": "PROCESSING_ERROR", "error_type": type(error).__name__}))
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())

"""Sumarização offline de resultados existentes; sem aquisição ou inferência externa."""

import argparse
import json
import sqlite3
from pathlib import Path

from aries.contracts import ContractError
from aries.repository import PersistenceError
from aries.summarization.workflow import run


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--classification-run", required=True)
    parser.add_argument("--extraction-directory", type=Path, required=True)
    parser.add_argument("--history-root", type=Path, default=Path("data"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = run(
            args.workspace,
            args.classification_run,
            args.extraction_directory,
            args.history_root,
            args.output,
        )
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
    print(json.dumps(result))
    return int(result["error_count"] > 0)


if __name__ == "__main__":
    raise SystemExit(main())

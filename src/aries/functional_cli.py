"""S31-P: python -m aries.functional_cli {acquire,offline}, sem LLM/evaluator."""

import argparse
import json
import os
import sqlite3
import sys
from pathlib import Path

from aries.collection.pubmed_http import PubMedConfig
from aries.contracts import ContractError
from aries.functional_acquisition import acquire
from aries.functional_classification import open_workspace, run_offline
from aries.repository import PersistenceError


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("acquire", "offline"))
    parser.add_argument(
        "--workspace",
        type=Path,
        required=True,
        help="Diretório privado exclusivo para dados e resultados S31-P",
    )
    parser.add_argument("--history-root", type=Path, default=Path("data"))
    parser.add_argument("--limit", type=int, default=12)
    parser.add_argument("--query")
    parser.add_argument("--per-source", type=int, default=6)
    parser.add_argument("--allow-network", action="store_true")
    parser.add_argument("--source", choices=("both", "pubmed", "ecdc_news"), default="both")
    parser.add_argument(
        "--append-acquisition",
        action="store_true",
        help="Adiciona aquisição a workspace S31-P existente, preservando recibos",
    )
    args = parser.parse_args(argv)
    if not 1 <= args.limit <= 100 or not 1 <= args.per_source <= 20:
        parser.error("limit: 1–100; per-source: 1–20")
    if args.mode == "acquire" and (not args.allow_network or not args.query):
        parser.error("acquire exige --allow-network e --query explícita")
    if args.mode == "offline" and args.allow_network:
        parser.error("offline não aceita --allow-network")
    try:
        acquisition = None
        if args.mode == "acquire":
            config = PubMedConfig(
                email=os.environ.get("NCBI_EMAIL", ""), max_attempts=1, requests_per_second=1.0
            )
            open_workspace(args.workspace, create=not args.append_acquisition)
            acquisition = acquire(
                args.workspace,
                args.history_root,
                query=args.query,
                per_source=args.per_source,
                config=config,
                source_filter=args.source,
            )
            print(json.dumps({"acquisition": acquisition}), file=sys.stderr)
            if not any((args.workspace / "items").glob("*.json")):
                print(
                    json.dumps(
                        {"error_code": "NO_PERMITTED_DOCUMENTS", "acquisition": acquisition}
                    ),
                    file=sys.stderr,
                )
                return 1
        summary = run_offline(args.workspace, args.history_root, limit=args.limit)
        print(json.dumps(summary))
        return int(summary["error_count"] > 0 or bool(acquisition and acquisition["failures"]))
    except (ContractError, PersistenceError, OSError, ValueError, sqlite3.Error) as error:
        print(
            json.dumps(
                {
                    "error_code": error.code
                    if isinstance(error, PersistenceError)
                    else "INVALID_FUNCTIONAL_RUN",
                    "error_type": type(error).__name__,
                }
            ),
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

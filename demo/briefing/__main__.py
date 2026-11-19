"""CLI do Briefing (offline; sem rede, LLM ou alteração de registros selados).

    python -m demo.briefing generate --config CONFIG.json --output data/DIR
    python -m demo.briefing reopen --output data/DIR

A saída impressa traz recibo e contagens, nunca o texto dos reportes.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from aries.contracts import ContractError

from .record import adapters, generate, load_config, reopen


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="demo.briefing")
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("generate")
    run.add_argument("--config", type=Path, required=True)
    run.add_argument("--output", type=Path, required=True)
    sub.add_parser("reopen").add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "generate":
            from datetime import datetime, timezone

            config = load_config(args.config)
            clock = lambda: datetime.now(timezone.utc)  # noqa: E731
            receipt = generate(Path(config["catalog"]), adapters(config, clock), args.output)
            result = {"receipt": receipt, "stats": reopen(args.output)["overview"]["stats"]}
        else:
            opened = reopen(args.output)
            result = {"receipt": opened["receipt"], "stats": opened["overview"]["stats"]}
    except (ContractError, OSError, json.JSONDecodeError, KeyError) as error:
        print(json.dumps({"error": type(error).__name__, "detail": str(error)}))
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

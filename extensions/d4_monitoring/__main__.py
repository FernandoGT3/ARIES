"""CLI supervisionada da D4 (comando local; sem cron, systemd ou serviço permanente).

    python -m d4_monitoring run --config CONFIG.json --state data/d4-state \\
        --output data/d4-run-1 [--cycles N] [--interval S]
    python -m d4_monitoring reopen --state data/d4-state --output data/d4-run-1

A saída impressa traz só identidades, contagens, estados e rastros dos grafos.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from aries.contracts import ContractError

from .cycle import reopen, run


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="d4_monitoring")
    sub = parser.add_subparsers(dest="command", required=True)
    execute = sub.add_parser("run")
    execute.add_argument("--config", type=Path, required=True)
    execute.add_argument("--state", type=Path, required=True)
    execute.add_argument("--output", type=Path, required=True)
    execute.add_argument("--cycles", type=int)
    execute.add_argument("--interval", type=int)
    inspect = sub.add_parser("reopen")
    inspect.add_argument("--state", type=Path, required=True)
    inspect.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "run":
            config = json.loads(args.config.read_text(encoding="utf-8"))
            if args.cycles is not None:
                config["max_cycles"] = args.cycles
            if args.interval is not None:
                config["interval_seconds"] = args.interval
            report = run(config, args.state, args.output)
        else:
            report = reopen(args.output, args.state)
    except (ContractError, OSError, json.JSONDecodeError) as error:
        print(json.dumps({"error": type(error).__name__, "detail": str(error)}))
        return 1
    print(json.dumps(report, ensure_ascii=False, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

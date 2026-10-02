"""S19: aquisição opt-in e relatório offline; não oferece seleção de amostra."""

import argparse
import json
import sys
from pathlib import Path

from aries.annotation.workflow import write_artifact
from aries.classification.corpus import read_json
from aries.collection import CollectionError
from aries.contracts import ContractError
from aries.ecdc_capacity.workflow import acquire, report
from aries.repository import PersistenceError


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["acquire", "report"])
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--audits", type=Path, nargs="+", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--run", type=Path)
    parser.add_argument("--config", type=Path, default=Path("config/ecdc-capacity-v1.json"))
    parser.add_argument(
        "--selection-plan", type=Path, default=Path("config/calibration-selection-v1.json")
    )
    parser.add_argument("--allow-network", action="store_true")
    args = parser.parse_args(argv)
    if args.command == "acquire" and not args.allow_network:
        parser.error("acquire exige --allow-network")
    if args.command == "report" and args.run is None:
        parser.error("report exige --run")
    plan = read_json(args.selection_plan)
    if args.command == "acquire":
        acquire(args.base, args.audits, args.output, plan, read_json(args.config))
        result = report(args.base, args.audits, args.output, plan)
        write_artifact(args.output / "capacity.json", result)
    else:
        result = report(args.base, args.audits, args.run, plan)
        write_artifact(args.output, result)
    print(
        json.dumps(
            {
                k: result[k]
                for k in (
                    "verdict",
                    "pool_materialized",
                    "pool_eligible",
                    "capacity_by_ecdc_stratum",
                    "ready_to_select",
                    "selected_count",
                )
            }
        )
    )


if __name__ == "__main__":
    try:
        main()
    except (
        ContractError,
        CollectionError,
        PersistenceError,
        OSError,
        ValueError,
        KeyError,
        TypeError,
    ) as error:
        print(
            json.dumps(
                {
                    "component": "aries.ecdc_capacity",
                    "status": "failed",
                    "error_code": error.code
                    if isinstance(error, (CollectionError, PersistenceError))
                    else "INVALID_CAPACITY_ARTIFACT",
                }
            ),
            file=sys.stderr,
        )
        sys.exit(1)

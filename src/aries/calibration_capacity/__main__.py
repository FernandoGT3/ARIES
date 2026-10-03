"""Prova S20 offline: apenas diagnóstico agregado; sem seleção, export ou rede."""

import argparse
import json
import sys
from pathlib import Path

from aries.annotation.workflow import write_artifact
from aries.calibration_capacity import report
from aries.classification.corpus import read_json
from aries.collection import CollectionError
from aries.contracts import ContractError
from aries.repository import PersistenceError


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--audits", type=Path, nargs="+", required=True)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--design", type=Path, default=Path("config/calibration-design-v2.json"))
    parser.add_argument(
        "--historical-plan", type=Path, default=Path("config/calibration-selection-v1.json")
    )
    args = parser.parse_args(argv)
    try:
        result = report(
            args.base,
            args.audits,
            args.run,
            read_json(args.design),
            read_json(args.historical_plan),
        )
        write_artifact(args.output, result)
    except (
        ContractError,
        CollectionError,
        PersistenceError,
        OSError,
        ValueError,
        KeyError,
        TypeError,
        RecursionError,
        MemoryError,
    ):
        # Never relabel invalid/missing evidence or failed execution as infeasibility.
        print(
            json.dumps(
                {
                    "component": "aries.calibration_capacity",
                    "status": "incomplete",
                    "error_code": "FEASIBILITY_INPUT_OR_EXECUTION_ERROR",
                    "feasible": None,
                    "ready_to_select_n60": "UNKNOWN",
                    "calibration_sample": "NOT_CREATED",
                    "selected_count": 0,
                }
            ),
            file=sys.stderr,
        )
        return 1
    print(
        json.dumps(
            {
                k: result[k]
                for k in (
                    "status",
                    "verdict",
                    "pool_materialized",
                    "pool_eligible",
                    "ready_to_select_n60",
                    "calibration_sample",
                    "selected_count",
                )
            }
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

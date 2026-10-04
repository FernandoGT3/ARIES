"""S24: prepare privado opt-in, verify e verify-predecessor offline; nenhuma entrega."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

from aries.annotation.checkpoint import IntegrationError
from aries.annotation_packages.workflow import Inputs
from aries.collection import CollectionError
from aries.contracts import ContractError
from aries.repository import PersistenceError
from aries.reviewer_presentation.workflow import (
    create_bundle,
    load_s23,
    verify_bundle,
    verify_rejection,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("prepare", "verify", "verify-predecessor"))
    for name in ("base", "run", "capacity-proof", "selection", "packages", "s23", "rejection"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--audits", type=Path, nargs="+", required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--confirm-private-preparation", action="store_true")
    args = parser.parse_args(argv)
    if args.operation == "prepare" and not args.confirm_private_preparation:
        parser.error("prepare exige --confirm-private-preparation; não autoriza entrega/anotação")
    if args.operation != "verify-predecessor" and args.output is None:
        parser.error("prepare/verify exigem --output")
    try:
        context = load_s23(
            args.packages,
            Inputs(args.base, tuple(args.audits), args.run, args.capacity_proof, args.selection),
            args.s23,
        )
        rejected = verify_rejection(args.rejection, context)
        if args.operation == "verify-predecessor":
            result = {
                "s23_decision": "REJECTED",
                "original_pending_preserved": True,
                "ready_for_human_annotation": "NO",
            }
        elif args.operation == "prepare":
            result = create_bundle(args.output, context, rejected, confirm_preparation=True)
        else:
            result = verify_bundle(args.output, context, rejected)
    except (
        ContractError,
        CollectionError,
        PersistenceError,
        OSError,
        ValueError,
        TypeError,
        KeyError,
        subprocess.SubprocessError,
        RecursionError,
        MemoryError,
    ) as error:
        print(
            json.dumps(
                {
                    "status": "PRESENTATION_INCOMPLETE",
                    "error_code": str(error)
                    if isinstance(error, IntegrationError)
                    else "INVALID_OR_INCOMPLETE_EVIDENCE",
                    "ready_for_human_annotation": "NO",
                }
            ),
            file=sys.stderr,
        )
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""S23: inspect é PENDING; decisão/import futuros exigem registros e opt-in próprios."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

from aries.annotation.checkpoint import IntegrationError, decide, validate_checkpoint
from aries.annotation.response_io import (
    import_batch,
    inspect,
    load_context,
    load_history,
    read_private,
    verify_import,
    verify_inspection,
)
from aries.annotation.responses import validate_batch
from aries.annotation.workflow import write_artifact
from aries.annotation_packages.workflow import Inputs, no_symlinks
from aries.collection import CollectionError
from aries.contracts import ContractError
from aries.repository import PersistenceError


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "operation",
        choices=(
            "inspect",
            "verify-inspection",
            "decide",
            "verify-response",
            "import-response-batch",
            "verify-import",
        ),
    )
    for name in ("base", "run", "capacity-proof", "selection", "packages", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--audits", type=Path, nargs="+", required=True)
    for name in ("checkpoint", "decision", "batch"):
        parser.add_argument("--" + name, type=Path)
    parser.add_argument("--history", type=Path, nargs="*")
    parser.add_argument("--confirm-record-decision", action="store_true")
    parser.add_argument("--confirm-import", action="store_true")
    args = parser.parse_args(argv)
    if args.operation == "decide" and not (
        args.checkpoint and args.decision and args.confirm_record_decision
    ):
        parser.error("decide exige checkpoint, registro humano e --confirm-record-decision")
    if args.operation in {"verify-response", "import-response-batch"} and not (
        args.checkpoint and args.batch
    ):
        parser.error("respostas exigem --checkpoint e --batch")
    if args.operation == "import-response-batch" and not args.confirm_import:
        parser.error("import exige --confirm-import; não substitui checkpoint APPROVED")
    if (
        args.operation in {"verify-response", "import-response-batch", "verify-import"}
        and args.history is None
    ):
        parser.error(
            "forneça --history com todos os imports anteriores; vazio declara primeiro import"
        )
    try:
        context = load_context(
            args.packages,
            Inputs(args.base, tuple(args.audits), args.run, args.capacity_proof, args.selection),
        )
        if args.operation == "inspect":
            result = inspect(args.output, context)
        elif args.operation == "verify-inspection":
            result = verify_inspection(args.output, context)
        elif args.operation == "decide":
            checkpoint = decide(read_private(args.checkpoint), read_private(args.decision), context)
            no_symlinks(args.output)
            if args.output.parent.stat().st_mode & 0o777 != 0o700:
                raise IntegrationError("PRIVATE_DIRECTORY_REQUIRED")
            write_artifact(args.output, checkpoint)
            result = {
                "human_checkpoint": validate_checkpoint(read_private(args.output), context)[
                    "status"
                ]
            }
        else:
            history = load_history(args.history, context)
            if args.operation == "verify-import":
                result = verify_import(args.output, context, history=history)
            elif args.operation == "verify-response":
                _, result = validate_batch(
                    read_private(args.batch),
                    read_private(args.checkpoint),
                    context,
                    history=history,
                    require_complete=False,
                )
            else:
                result = import_batch(
                    args.output,
                    read_private(args.batch),
                    read_private(args.checkpoint),
                    context,
                    history=history,
                    confirm_import=True,
                )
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
                    "status": "INCOMPLETE",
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
    return 1 if result.get("status") == "INCOMPLETE" else 0


if __name__ == "__main__":
    sys.exit(main())

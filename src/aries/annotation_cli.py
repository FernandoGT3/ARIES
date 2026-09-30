"""Pacotes cegos e importação offline; nenhum rótulo é gerado pela CLI."""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from aries.annotation.contracts import CandidateManifest, HumanAnnotation
from aries.annotation.workflow import export_package, validate_annotations, write_artifact
from aries.classification.corpus import load_prepared_documents, read_json
from aries.contracts import ContractError


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="aries annotations", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("export", "validate", "import"):
        command = commands.add_parser(name)
        command.add_argument("--manifest", type=Path, required=True)
        command.add_argument("--prepared-documents", type=Path, required=True)
        command.add_argument("--round", type=int, required=True, dest="annotation_round")
        if name == "export":
            command.add_argument("--annotator-id", required=True)
        else:
            command.add_argument("--annotations", type=Path, required=True)
            command.add_argument("--reviewer", action="append", required=True, dest="reviewers")
        if name != "validate":
            command.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        manifest = CandidateManifest.from_mapping(read_json(args.manifest))
        documents = load_prepared_documents(args.prepared_documents)
        if args.command == "export":
            package = export_package(
                manifest,
                documents,
                annotator_id=args.annotator_id,
                annotation_round=args.annotation_round,
            )
            write_artifact(args.output, package)
        else:
            data = read_json(args.annotations)
            if not isinstance(data, list):
                raise ContractError("annotation: lista obrigatória")
            annotations = [HumanAnnotation.from_mapping(row) for row in data]
            validate_annotations(
                manifest,
                documents,
                annotations,
                reviewers=args.reviewers,
                annotation_round=args.annotation_round,
            )
            if args.command == "import":
                write_artifact(args.output, [row.to_mapping() for row in annotations])
        print(
            json.dumps(
                {
                    "component": "aries.annotation",
                    "operation": args.command,
                    "status": "succeeded",
                    "manifest_sha256": manifest.manifest_sha256,
                    "example_count": len(manifest.examples),
                    "created_at": datetime.now(timezone.utc).isoformat(),
                }
            )
        )
        return 0
    except ContractError:
        print(
            json.dumps(
                {
                    "component": "aries.annotation",
                    "operation": args.command,
                    "status": "failed",
                    "error_code": "INVALID_ANNOTATION_ARTIFACT",
                    "created_at": datetime.now(timezone.utc).isoformat(),
                }
            ),
            file=sys.stderr,
        )
        return 1

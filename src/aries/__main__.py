"""Valida uma fixture JSON local e emite um registro de execução sem o texto."""

import argparse
import json
import sys
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from aries import __version__
from aries.contracts import ContractError, ExecutionRecord, ExecutionStatus, RawDocument
from aries.persistence.sqlite import SQLiteDocumentRepository
from aries.repository import DocumentRepository, PersistenceError, SaveOutcome

MAX_INPUT_BYTES = 1_048_576


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """Não permite que uma chave JSON sobrescreva silenciosamente outra."""
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ContractError("document: campos duplicados")
        result[key] = value
    return result


def main(argv: list[str] | None = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    if arguments[:2] == ["ingest", "pubmed"]:
        from aries.pubmed_cli import main as pubmed_main

        return pubmed_main(arguments[2:])
    if arguments[:2] == ["ingest", "rss"]:
        from aries.rss_cli import main as rss_main

        return rss_main(arguments[2:])
    if arguments[:1] == ["historical"]:
        from aries.historical_cli import main as historical_main

        return historical_main(arguments[1:])
    if arguments[:1] == ["prepare"]:
        from aries.prepare_cli import main as prepare_main

        return prepare_main(arguments[1:])
    if arguments[:1] == ["classify"]:
        from aries.classification_cli import main as classify_main

        return classify_main(arguments[1:])
    if arguments[:1] == ["annotations"]:
        from aries.annotation_cli import main as annotation_main

        return annotation_main(arguments[1:])
    if arguments[:1] == ["evaluate"]:
        from aries.classification_cli import evaluate_main

        return evaluate_main(arguments[1:])
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog=(
            "Comandos: python -m aries ingest {pubmed,rss} --help; "
            "python -m aries {prepare,classify,evaluate,annotations} --help"
        ),
    )
    parser.add_argument(
        "document", type=Path, help="Arquivo JSON local no contrato RawDocument v1/v2"
    )
    parser.add_argument(
        "--database",
        type=Path,
        help="Persiste localmente em SQLite; o diretório pai deve existir",
    )
    args = parser.parse_args(argv)
    started_at = datetime.now(timezone.utc)
    document = None
    error_code = None
    retryable = False
    outcome = None
    try:
        with args.document.open("rb") as handle:
            payload = handle.read(MAX_INPUT_BYTES + 1)
        if len(payload) > MAX_INPUT_BYTES:
            error_code = "INPUT_TOO_LARGE"
        else:
            document = RawDocument.from_mapping(
                json.loads(payload.decode("utf-8"), object_pairs_hook=_unique_object)
            )
    except OSError:
        error_code = "INPUT_UNREADABLE"
    except ContractError:
        error_code = "INVALID_DOCUMENT"
    except (ValueError, RecursionError):
        # Inclui UTF-8/JSON inválido e limite de conversão de inteiros do Python.
        error_code = "INVALID_JSON"

    if document is not None and args.database is not None:
        try:
            with SQLiteDocumentRepository(args.database) as adapter:
                repository: DocumentRepository = adapter
                result = repository.save(document)
                document, outcome = result.document, result.outcome
        except PersistenceError as error:
            error_code, retryable = error.code, error.retryable

    record = ExecutionRecord(
        execution_id=str(uuid4()),
        stage="store_document" if args.database is not None else "validate_document",
        component="aries.local",
        component_version=__version__,
        configuration_version=(
            "local-storage-v1" if args.database is not None else "local-validation-v1"
        ),
        started_at=started_at,
        finished_at=datetime.now(timezone.utc),
        status=(
            ExecutionStatus.SUCCEEDED
            if error_code is None
            else (
                ExecutionStatus.FAILED_RETRYABLE if retryable else ExecutionStatus.FAILED_TERMINAL
            )
        ),
        document_id=document.document_id if document else None,
        document_version=document.document_version if document else None,
        source_id=document.source_id if document else None,
        error_code=error_code,
        processed_count=1 if document else 0,
        created_count=int(outcome == SaveOutcome.CREATED) if args.database is not None else None,
        duplicate_count=int(outcome == SaveOutcome.UNCHANGED)
        if args.database is not None
        else None,
        error_count=int(error_code is not None),
    )
    output = asdict(record)
    output["started_at"] = record.started_at.isoformat()
    output["finished_at"] = record.finished_at.isoformat()
    output["duration_seconds"] = (record.finished_at - record.started_at).total_seconds()
    output["content_sha256"] = document.content_sha256 if document else None
    if args.database is not None:
        output["persistence_outcome"] = outcome
    print(json.dumps(output, ensure_ascii=True), file=sys.stderr if error_code else sys.stdout)
    return 1 if error_code else 0


if __name__ == "__main__":
    raise SystemExit(main())

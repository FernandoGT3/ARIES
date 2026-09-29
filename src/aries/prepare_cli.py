"""Preparação offline de snapshots explicitamente selecionados, sem varredura do corpus."""

import argparse
import json
import sys
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from aries.contracts import ExecutionRecord, ExecutionStatus
from aries.persistence.prepared_sqlite import SQLitePreparedDocumentRepository
from aries.persistence.sqlite import SQLiteDocumentRepository
from aries.preprocessing.pipeline import Preprocessor
from aries.preprocessing.service import MAX_BATCH_SIZE, PreparationService
from aries.repository import PersistenceError


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="aries prepare", description=__doc__)
    parser.add_argument("--database", type=Path, required=True, help="Banco bruto existente")
    parser.add_argument(
        "--prepared-database", type=Path, required=True, help="Banco derivado separado"
    )
    parser.add_argument(
        "--document",
        nargs=2,
        action="append",
        metavar=("ID", "VERSION"),
        required=True,
        help="Snapshot exato; repetir até 100 vezes",
    )
    args = parser.parse_args(argv)
    if len(args.document) > MAX_BATCH_SIZE or any(
        not value.strip() for pair in args.document for value in pair
    ):
        parser.error("selecione de 1 a 100 pares ID/VERSION não vazios")
    try:
        if not args.database.is_file():
            parser.error("banco bruto deve existir")
        if args.database.resolve() == args.prepared_database.resolve() or (
            args.prepared_database.exists() and args.database.samefile(args.prepared_database)
        ):
            parser.error("bancos bruto e preparado devem ser arquivos diferentes")
    except OSError:
        parser.error("não foi possível validar os caminhos dos bancos")
    started = datetime.now(timezone.utc)
    try:
        with (
            SQLiteDocumentRepository(args.database) as raw,
            SQLitePreparedDocumentRepository(args.prepared_database) as prepared,
        ):
            results = PreparationService(raw, prepared).prepare_batch(args.document)
    except PersistenceError as error:
        record = ExecutionRecord(
            execution_id=str(uuid4()),
            stage="open_storage",
            component="aries.preprocessing",
            component_version=Preprocessor.version,
            configuration_version=Preprocessor.configuration_version,
            started_at=started,
            finished_at=datetime.now(timezone.utc),
            status=ExecutionStatus.FAILED_RETRYABLE
            if error.retryable
            else ExecutionStatus.FAILED_TERMINAL,
            processed_count=0,
            created_count=0,
            duplicate_count=0,
            error_count=1,
            error_code=error.code,
        )
        output = asdict(record)
        output["started_at"] = record.started_at.isoformat()
        output["finished_at"] = record.finished_at.isoformat()
        output["duration_seconds"] = (record.finished_at - record.started_at).total_seconds()
        print(json.dumps(output), file=sys.stderr)
        return 1
    failed = any(result.execution.status != ExecutionStatus.SUCCEEDED for result in results)
    print(
        json.dumps(
            {
                "batch_status": "failed" if failed else "succeeded",
                "failure_policy": "continue_on_expected_item_error",
                "results": [result.to_mapping() for result in results],
            },
            ensure_ascii=True,
        ),
        file=sys.stderr if failed else sys.stdout,
    )
    return int(failed)

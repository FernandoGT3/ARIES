"""Entradas offline: classificação de snapshot e avaliação de predições explícitas."""

import argparse
import json
import sys
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from aries.classification import RuleBaselineClassifier
from aries.classification.contracts import ClassificationResult
from aries.classification.corpus import Split, load_corpus, load_prepared_documents, read_json
from aries.classification.evaluation import evaluate
from aries.classification.service import ClassificationService
from aries.contracts import ContractError, ExecutionRecord, ExecutionStatus
from aries.persistence.prepared_sqlite import SQLitePreparedDocumentRepository
from aries.persistence.sqlite import SQLiteDocumentRepository
from aries.repository import PersistenceError


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="aries classify",
        description="ENGINEERING BASELINE experimental; sem validação científica.",
    )
    parser.add_argument("--database", required=True, type=Path)
    parser.add_argument("--prepared-database", required=True, type=Path)
    parser.add_argument("--prepared-id", required=True)
    args = parser.parse_args(argv)
    if not args.database.is_file() or not args.prepared_database.is_file():
        parser.error("os dois bancos devem existir")
    started = datetime.now(timezone.utc)
    try:
        with (
            SQLiteDocumentRepository(args.database) as raw,
            SQLitePreparedDocumentRepository(args.prepared_database) as prepared,
        ):
            attempt = ClassificationService(raw, prepared, RuleBaselineClassifier()).classify(
                args.prepared_id
            )
        failed = attempt.execution.status != ExecutionStatus.SUCCEEDED
        print(
            json.dumps(attempt.to_mapping(), ensure_ascii=True),
            file=sys.stderr if failed else sys.stdout,
        )
        return int(failed)
    except PersistenceError as error:
        record = ExecutionRecord(
            execution_id=str(uuid4()),
            component="aries.classification",
            stage="open_storage",
            component_version=RuleBaselineClassifier.version,
            configuration_version=RuleBaselineClassifier.configuration_version,
            started_at=started,
            finished_at=datetime.now(timezone.utc),
            status=ExecutionStatus.FAILED_RETRYABLE
            if error.retryable
            else ExecutionStatus.FAILED_TERMINAL,
            processed_count=0,
            error_count=1,
            error_code=error.code,
        )
        output = asdict(record)
        output["started_at"] = record.started_at.isoformat()
        output["finished_at"] = record.finished_at.isoformat()
        output["duration_seconds"] = (record.finished_at - record.started_at).total_seconds()
        print(
            json.dumps(
                {"execution": output, "result": None, "classified_count": 0, "abstained_count": 0}
            ),
            file=sys.stderr,
        )
        return 1


def evaluate_main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="aries evaluate",
        description="Comparar referência e predições locais; não executa classifier.",
    )
    parser.add_argument("--corpus", required=True, type=Path)
    parser.add_argument("--prepared-documents", required=True, type=Path)
    parser.add_argument("--predictions", required=True, type=Path)
    parser.add_argument(
        "--operational-errors",
        type=Path,
        help="JSON opcional prepared_id -> código de falha; emite diagnóstico sem métricas",
    )
    parser.add_argument("--split", choices=[split.value for split in Split])
    parser.add_argument("--split-version", help="Identificador da atribuição versionada de splits")
    args = parser.parse_args(argv)
    try:
        documents = load_prepared_documents(args.prepared_documents)
        corpus = load_corpus(args.corpus, documents)
        data = read_json(args.predictions)
        if not isinstance(data, list):
            raise ContractError("predictions: lista obrigatória")
        results = [ClassificationResult.from_mapping(item) for item in data]
        errors = read_json(args.operational_errors) if args.operational_errors else None
        if args.operational_errors and not isinstance(errors, dict):
            raise ContractError("operational_errors: objeto obrigatório")
        report = evaluate(
            corpus,
            results,
            documents,
            split=Split(args.split) if args.split else None,
            operational_errors=errors,
            split_version=args.split_version,
        )
    except ContractError:
        print(
            json.dumps({"component": "aries.evaluation", "error_code": "INVALID_EVALUATION_INPUT"}),
            file=sys.stderr,
        )
        return 1
    incomplete = report["evaluation_status"] != "complete"
    print(json.dumps(report, ensure_ascii=True), file=sys.stderr if incomplete else sys.stdout)
    return int(incomplete)

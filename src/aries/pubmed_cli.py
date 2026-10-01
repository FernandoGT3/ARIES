"""Entrada manual e explícita para ingestão; nunca executada pela CLI genérica."""

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from aries import __version__
from aries.collection import CollectionRequest
from aries.collection.pubmed import PubMedCollector
from aries.collection.pubmed_http import PubMedConfig, PubMedHttpClient
from aries.contracts import ContractError, ExecutionStatus
from aries.ingestion import IngestionResult, ingest, source_record
from aries.persistence.sqlite import SQLiteDocumentRepository
from aries.repository import PersistenceError

NOTICE = "NCBI: https://www.ncbi.nlm.nih.gov/home/about/policies/ — abstracts podem ter copyright; indexação não confirma conclusões científicas."


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="aries ingest pubmed", description=__doc__, epilog=NOTICE)
    parser.add_argument(
        "--query",
        required=True,
        help="Consulta técnica explícita; aquisição do estudo em historical acquire",
    )
    parser.add_argument("--database", required=True, type=Path)
    parser.add_argument("--max-records", type=int, default=100)
    parser.add_argument("--batch-size", type=int, default=20)
    parser.add_argument("--timeout", type=float, default=20.0)
    parser.add_argument("--max-attempts", type=int, default=3)
    parser.add_argument("--requests-per-second", type=float, default=2.0)
    parser.add_argument("--backoff-seconds", type=float, default=1.0)
    args = parser.parse_args(argv)
    try:
        request = CollectionRequest(args.query, args.max_records, args.batch_size)
        config = PubMedConfig(
            email=os.environ.get("NCBI_EMAIL", ""),
            tool=os.environ.get("NCBI_TOOL", "aries-prototype"),
            api_key=os.environ.get("NCBI_API_KEY") or None,
            timeout=args.timeout,
            max_attempts=args.max_attempts,
            requests_per_second=args.requests_per_second,
            backoff_seconds=args.backoff_seconds,
        )
    except ContractError as error:
        parser.error(str(error))
    execution_id = str(uuid4())
    started = datetime.now(timezone.utc)

    def observe(event: dict[str, object]) -> None:
        print(
            json.dumps(
                {
                    "event": "http_attempt",
                    "execution_id": execution_id,
                    "source_id": "pubmed",
                    "component": "aries.collection.pubmed",
                    "component_version": __version__,
                    "at": datetime.now(timezone.utc).isoformat(),
                    **event,
                }
            ),
            file=sys.stderr,
        )

    collector = PubMedCollector(PubMedHttpClient(config, observer=observe))
    print(
        json.dumps({"event": "source_notice", "notice": NOTICE, "execution_id": execution_id}),
        file=sys.stderr,
    )
    try:
        with SQLiteDocumentRepository(args.database) as repository:
            result = ingest(collector, request, repository, execution_id=execution_id)
    except PersistenceError as error:
        result = IngestionResult(
            source_record(
                execution_id=execution_id,
                collector=collector,
                request=request,
                started_at=started,
                finished_at=datetime.now(timezone.utc),
                error_code=error.code,
                retryable=error.retryable,
            ),
            (),
            0,
        )
    output = result.to_mapping()
    if collector.search_result is not None:
        search = collector.search_result
        output["search"] = {
            "total_hits": search.total,
            "selected_ids": search.ids,
            "query_translation": search.query_translation,
            "warnings": search.warnings,
            "limited": search.total > len(search.ids),
        }
    # Configuração pública permite reprodução; contato/chave nunca entram no resultado.
    output["http_policy"] = {
        "timeout": config.timeout,
        "max_attempts": config.max_attempts,
        "requests_per_second": config.requests_per_second,
        "backoff_seconds": config.backoff_seconds,
    }
    failed = result.execution.status != ExecutionStatus.SUCCEEDED
    print(json.dumps(output, ensure_ascii=True), file=sys.stderr if failed else sys.stdout)
    return int(failed)

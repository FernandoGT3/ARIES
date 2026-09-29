"""Ingestão RSS manual: fonte e endpoint públicos explícitos, sem descoberta/polling."""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from aries import __version__
from aries.collection.rss import FeedRequest, RSSCollector, RSSSource
from aries.collection.rss_http import RSSHttpClient, RSSHttpConfig
from aries.contracts import ContractError, ExecutionStatus
from aries.ingestion import IngestionResult, ingest, source_record
from aries.persistence.sqlite import SQLiteDocumentRepository
from aries.repository import PersistenceError


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="aries ingest rss",
        description=__doc__,
        epilog="RSS 2.0 UTF-8; verificar termos no catálogo. Summary não é full text.",
    )
    parser.add_argument("--source-id", required=True)
    parser.add_argument("--source-name")
    parser.add_argument("--feed-url", required=True)
    parser.add_argument("--database", required=True, type=Path)
    parser.add_argument("--max-records", type=int, default=100)
    parser.add_argument("--timeout", type=float, default=20.0)
    parser.add_argument("--max-attempts", type=int, default=3)
    parser.add_argument("--backoff-seconds", type=float, default=1.0)
    args = parser.parse_args(argv)
    try:
        source = RSSSource(args.source_id, args.feed_url, args.source_name)
        request = FeedRequest(args.max_records)
        config = RSSHttpConfig(args.timeout, args.max_attempts, args.backoff_seconds)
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
                    "source_id": source.source_id,
                    "component": RSSCollector.component,
                    "component_version": __version__,
                    "at": datetime.now(timezone.utc).isoformat(),
                    **event,
                }
            ),
            file=sys.stderr,
        )

    collector = RSSCollector(source, RSSHttpClient(config, observer=observe))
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
    output["http_policy"] = {
        "timeout": config.timeout,
        "max_attempts": config.max_attempts,
        "backoff_seconds": config.backoff_seconds,
    }
    failed = result.execution.status != ExecutionStatus.SUCCEEDED
    print(json.dumps(output, ensure_ascii=True), file=sys.stderr if failed else sys.stdout)
    return int(failed)

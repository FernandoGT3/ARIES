"""CLI S17 opt-in; saídas novas e privadas, sem seleção N=60."""

import argparse
import json
import os
import sys
from pathlib import Path

from aries.annotation.workflow import write_artifact
from aries.classification.corpus import read_json
from aries.collection import CollectionError
from aries.collection.pubmed_http import PubMedConfig, PubMedHttpClient, urllib_transport
from aries.contracts import ContractError
from aries.reaudit.artifacts import AuditStore
from aries.reaudit.ecdc import audit_ecdc
from aries.reaudit.http import OfficialClient
from aries.reaudit.pubmed import audit_pubmed
from aries.reaudit.report import build_report
from aries.repository import PersistenceError


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["pubmed", "ecdc", "report"])
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--allow-network", action="store_true")
    parser.add_argument("--audits", nargs="+", type=Path)
    parser.add_argument("--plan", type=Path, default=Path("config/calibration-selection-v1.json"))
    args = parser.parse_args()
    if args.command == "report":
        if not args.audits:
            parser.error("report exige --audits")
        report = build_report(args.base, args.audits, read_json(args.plan))
        write_artifact(args.output, report)
        print(json.dumps({k: v for k, v in report.items() if k != "items"}))
        return
    if not args.allow_network:
        parser.error("aquisição exige --allow-network")
    store = AuditStore(args.output)
    if args.command == "pubmed":
        config = PubMedConfig(
            email=os.environ.get("NCBI_EMAIL", ""), max_attempts=1, requests_per_second=1.0
        )
        client = PubMedHttpClient(config)
        # PMC é outro banco Entrez; preserva timeout, identificação e rate limit.
        pmc = PubMedHttpClient(
            config,
            transport=lambda op, params, timeout: urllib_transport(
                op, {**params, "db": "pmc"}, timeout
            ),
        )
        audit_pubmed(args.base, store, client, pmc)
    else:
        audit_ecdc(args.base, store, OfficialClient(save_receipt=store.receipt))
    print(
        json.dumps(
            {
                "component": "aries.reaudit",
                "status": "RECORDED",
                "calibration_sample": "NOT_CREATED",
            }
        )
    )


if __name__ == "__main__":
    try:
        main()
    except (CollectionError, ContractError, PersistenceError, OSError) as error:
        print(
            json.dumps(
                {
                    "component": "aries.reaudit",
                    "status": "failed",
                    "error_code": error.code
                    if isinstance(error, (CollectionError, PersistenceError))
                    else "INVALID_AUDIT_ARTIFACT",
                }
            ),
            file=sys.stderr,
        )
        sys.exit(1)

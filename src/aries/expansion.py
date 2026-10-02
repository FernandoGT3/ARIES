"""S18: planejar, materializar com opt-in e diagnosticar; nenhum comando de seleção."""

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

from aries.annotation.audited import audited_report, load_audited_input
from aries.annotation.workflow import write_artifact
from aries.classification.corpus import read_json
from aries.collection import CollectionError
from aries.collection.pubmed_http import PubMedConfig, PubMedHttpClient, urllib_transport
from aries.contracts import ContractError
from aries.expansion_plan import expanded_origins, expansion_config
from aries.historical_cli import load_pool
from aries.preprocessing.contracts import fingerprint
from aries.reaudit.artifacts import AuditStore
from aries.reaudit.policy import resolve_rights
from aries.reaudit.pubmed import audit_pubmed
from aries.repository import PersistenceError


def make_plan(base: Path, audits: list[Path], selection: object, config: object) -> dict[str, Any]:
    config = expansion_config(config)
    view = load_audited_input(base, audits, selection)
    acquisition = load_pool(base)[3]
    diagnostic = view.diagnose(selection)
    ids = sorted(r["external_id"] for r in view.rows if r["source_id"] == "pubmed")
    result = {
        "schema_version": "materialization-expansion-plan-v1",
        "config": config,
        "base_pool_sha256": view.base_pool_sha256,
        "acquisition_sha256": fingerprint(acquisition),
        "baseline_source_artifacts": list(view.source_artifacts),
        "baseline_view_sha256": view.view_sha256,
        "baseline_diagnostic": diagnostic,
        "materialized_pubmed_ids": ids,
        "origins": expanded_origins(acquisition, config, diagnostic["quota_deficits"], ids),
        "calibration_sample": "NOT_CREATED",
    }
    return {**result, "plan_sha256": fingerprint(result)}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["plan", "pubmed", "report"])
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--audits", nargs="+", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--selection-plan", type=Path, default=Path("config/calibration-selection-v1.json")
    )
    parser.add_argument("--config", type=Path, default=Path("config/historical-expansion-v1.json"))
    parser.add_argument("--expansion-plan", type=Path)
    parser.add_argument("--allow-network", action="store_true")
    args = parser.parse_args(argv)
    selection = read_json(args.selection_plan)
    if args.command == "report":
        report, view = audited_report(args.base, args.audits, selection)
        args.output.mkdir(mode=0o700, exist_ok=False)
        write_artifact(args.output / "sampler-input.json", view.to_mapping())
        write_artifact(args.output / "diagnostic.json", view.diagnose(selection))
        write_artifact(args.output / "funnel.json", report)
        print(
            json.dumps(
                {
                    k: report[k]
                    for k in (
                        "population",
                        "quota_deficits",
                        "ready_to_select",
                        "calibration_sample",
                    )
                }
            )
        )
        return
    expected = make_plan(args.base, args.audits, selection, read_json(args.config))
    if args.command == "plan":
        write_artifact(args.output, expected)
        print(
            json.dumps(
                {
                    "planned_new_pubmed": len(expected["origins"]),
                    "plan_sha256": expected["plan_sha256"],
                    "calibration_sample": "NOT_CREATED",
                }
            )
        )
        return
    if not args.allow_network or args.expansion_plan is None:
        parser.error("pubmed exige --allow-network e --expansion-plan")
    if read_json(args.expansion_plan) != expected:
        raise ContractError("expansion: plano não corresponde ao baseline atual")
    config = PubMedConfig(
        email=os.environ.get("NCBI_EMAIL", ""), max_attempts=1, requests_per_second=1.0
    )
    count, last = 0, 0.0

    def transport(operation: str, params: Any, timeout: float) -> Any:
        nonlocal count, last
        if count >= expected["config"]["request_budget"]:
            raise CollectionError("REQUEST_BUDGET_EXHAUSTED")
        time.sleep(max(0.0, 1.0 - (time.monotonic() - last)))
        count += 1
        last = time.monotonic()
        return urllib_transport(operation, params, timeout)

    store = AuditStore(args.output, rights_resolver=resolve_rights)
    client = PubMedHttpClient(config, transport=transport)
    pmc = PubMedHttpClient(
        config,
        transport=lambda op, params, timeout: transport(op, {**params, "db": "pmc"}, timeout),
    )
    audit_pubmed(args.base, store, client, pmc, expansion=expected)
    print(
        json.dumps(
            {
                "component": "aries.expansion",
                "status": "RECORDED",
                "http_requests": count,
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
                    "component": "aries.expansion",
                    "status": "failed",
                    "error_code": error.code
                    if isinstance(error, (CollectionError, PersistenceError))
                    else "INVALID_EXPANSION_ARTIFACT",
                }
            ),
            file=sys.stderr,
        )
        sys.exit(1)

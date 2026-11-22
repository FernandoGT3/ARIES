"""CLI do catálogo E1 (offline; nenhuma coleta, LLM ou rede).

    python -m briefing_catalog audit --export DIR
    python -m briefing_catalog import --export DIR --state data/DIR --e23 E23_DIR [--zip ZIP]
    python -m briefing_catalog reopen --state data/DIR
    python -m briefing_catalog show --state data/DIR --id ENTITY_ID
    python -m briefing_catalog e23 --state data/DIR
    python -m briefing_catalog coverage --state data/DIR
    python -m briefing_catalog pilot-build --run data/RUN --run-state data/STATE \
        --catalog data/DIR --output data/POP [--replay data/REPLAY --replay-state data/RSTATE]
    python -m briefing_catalog pilot-reopen --output data/POP
    python -m briefing_catalog pilot-rights-init --population data/POP --output data/RIGHTS.json

A saída traz identidades, contagens, classes de proveniência e títulos; nunca o texto
integral de reportes ou documentos.
"""

from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from typing import Any

from s39_p.storage import private

from aries.contracts import ContractError

from . import pilot, pilot_rights
from .catalog import Catalog, e23_documents, import_package, reopen, view
from .metrics import report_coverage
from .package import load


def _e23_table(catalog: Catalog) -> list[dict[str, Any]]:
    entities, links = catalog.entities(), catalog.links()
    rows = []
    for entity_id, e in sorted(entities.items()):
        if e["kind"] != "E23_DOCUMENT":
            continue
        sources = [
            link
            for link in links
            if link["to_id"] == entity_id and link["relation"] == "SAME_DOCUMENT"
        ]
        source_ids = {link["from_id"] for link in sources}
        findings = {
            link["from_id"] for link in links
            if link["relation"] == "CITES" and link["to_id"] in source_ids
            and link["from_id"].startswith("chatgpt-finding:")
        }  # fmt: skip
        briefings = {
            entities[link["from_id"]]["report_date"] for link in links
            if link["relation"] == "CITES" and link["to_id"] in source_ids
            and link["from_id"].startswith("chatgpt-briefing:")
        }  # fmt: skip
        rows.append(
            {
                "e23": entity_id,
                "category": e["content_type"],
                "title": e["record"]["title"],
                "chatgpt_sources": sorted(
                    f"{link['from_id']} ({link['basis']})"
                    for link in sources
                    if link["from_id"].startswith("external-source:")
                ),
                "chatgpt_findings": len(findings),
                "chatgpt_briefings": sorted(briefings),
            }
        )
    return rows


def _pilot_summary(opened: dict[str, Any]) -> dict[str, Any]:
    """Resumo sem título, resumo nem trecho dos documentos do piloto."""
    value = opened["value"]
    return {
        "population_sha256": opened["population_sha256"],
        "run_id": value["run"]["run_id"],
        "documents": [
            {
                "pilot_id": d["pilot_id"],
                "source": d["source"],
                "identity_basis": d["identity_basis"],
            }
            for d in value["documents"]
        ],
        "conflicts": value["conflicts"],
        "diagnostics": value["diagnostics"],
        "replay": value["replay"],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="briefing_catalog")
    sub = parser.add_subparsers(dest="command", required=True)
    audit = sub.add_parser("audit")
    audit.add_argument("--export", type=Path, required=True)
    run = sub.add_parser("import")
    run.add_argument("--export", type=Path, required=True)
    run.add_argument("--state", type=Path, required=True)
    run.add_argument("--e23", type=Path, required=True)
    run.add_argument("--zip", type=Path)
    for name in ("reopen", "e23", "coverage"):
        sub.add_parser(name).add_argument("--state", type=Path, required=True)
    show = sub.add_parser("show")
    show.add_argument("--state", type=Path, required=True)
    show.add_argument("--id", required=True)
    build = sub.add_parser("pilot-build")
    for name in ("--run", "--run-state", "--catalog", "--output"):
        build.add_argument(name, type=Path, required=True)
    build.add_argument("--replay", type=Path)
    build.add_argument("--replay-state", type=Path)
    sub.add_parser("pilot-reopen").add_argument("--output", type=Path, required=True)
    rights = sub.add_parser("pilot-rights-init")
    rights.add_argument("--population", type=Path, required=True)
    rights.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "audit":
            package = load(args.export)
            result: Any = {
                "audit": package["audit"],
                "manifest_sha256": package["manifest_sha256"],
                "files": len(package["files"]),
            }
        elif args.command == "import":
            digest = sha256(args.zip.read_bytes()).hexdigest() if args.zip else None
            result = import_package(
                args.state, args.export, e23_documents(args.e23), package_sha256=digest
            )
        elif args.command == "reopen":
            result = reopen(args.state)
        elif args.command == "show":
            item = view(Catalog(args.state / "catalog.sqlite3"), args.id)
            item["entity"]["record"] = {
                k: v
                for k, v in item["entity"]["record"].items()
                if k not in {"original_text", "text_representation"}
            }
            result = item
        elif args.command == "pilot-build":
            if (args.replay is None) != (args.replay_state is None):
                raise ContractError("PILOT_REPLAY_ARGUMENTS")
            replay = (args.replay, args.replay_state) if args.replay is not None else None
            value = pilot.build(args.run, args.run_state, args.catalog, replay=replay)
            result = _pilot_summary(pilot.save_population(value, args.output))
        elif args.command == "pilot-reopen":
            result = _pilot_summary(pilot.reopen(args.output))
        elif args.command == "pilot-rights-init":
            opened = pilot.reopen(args.population)
            target = private(args.output)
            policy = pilot_rights.initial(
                opened["value"], opened["population_sha256"], datetime.now(timezone.utc)
            )
            # Escrita exclusiva: uma política existente nunca é sobrescrita por este comando.
            fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(policy, handle, ensure_ascii=False, indent=1, sort_keys=True)
            pilot_rights.load(target)
            result = {
                "decisions": len(policy["decisions"]),
                "population_sha256": policy["population_sha256"],
            }
        elif args.command == "coverage":
            catalog = Catalog(args.state / "catalog.sqlite3")
            result = report_coverage(catalog.entities(), catalog.links())
        else:
            result = _e23_table(Catalog(args.state / "catalog.sqlite3"))
    except (ContractError, OSError, json.JSONDecodeError, KeyError) as error:
        print(json.dumps({"error": type(error).__name__, "detail": str(error)}))
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

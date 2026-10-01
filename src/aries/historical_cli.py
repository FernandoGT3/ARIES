"""Aquisição real opt-in e inspeção/seleção offline; nunca produz respostas humanas."""

import argparse
import json
import os
import subprocess
import sys
from dataclasses import asdict
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from typing import Any

from aries.annotation.selection import analyze_pool, select_calibration
from aries.annotation.workflow import export_package, write_artifact
from aries.classification.corpus import load_prepared_documents, read_json
from aries.collection.pubmed_http import PubMedConfig, PubMedHttpClient
from aries.collection.rss_http import RSSHttpClient, RSSHttpConfig
from aries.contracts import ContractError, RawDocument
from aries.historical_acquisition import acquire
from aries.historical_pool import ContentPermission, HistoricalCandidatePool, coverage
from aries.persistence.prepared_sqlite import SQLitePreparedDocumentRepository
from aries.persistence.sqlite import SQLiteDocumentRepository
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint
from aries.repository import PersistenceError


def software_snapshot() -> dict[str, Any]:
    root = Path(__file__).resolve().parents[2]
    files = {
        str(path.relative_to(root)): sha256(path.read_bytes()).hexdigest()
        for directory in (root / "src", root / "config")
        for path in sorted(directory.rglob("*"))
        if path.is_file() and path.suffix in {".py", ".json"}
    }
    try:
        commit = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=root, stderr=subprocess.DEVNULL, text=True
        ).strip()
        dirty = bool(
            subprocess.check_output(
                ["git", "status", "--porcelain", "--", "src", "config"],
                cwd=root,
                stderr=subprocess.DEVNULL,
            )
        )
    except (OSError, subprocess.CalledProcessError):
        commit, dirty = None, True
    return {"commit": commit, "dirty": dirty, "files": files, "tree_sha256": fingerprint(files)}


def load_pool(
    directory: Path,
) -> tuple[
    HistoricalCandidatePool,
    dict[tuple[str, str], RawDocument],
    dict[str, PreparedDocument],
    dict[str, Any],
]:
    pool = HistoricalCandidatePool.from_mapping(read_json(directory / "pool.json"))
    raw_data, acquisition = (
        read_json(directory / "raw.json"),
        read_json(directory / "acquisition.json"),
    )
    if not isinstance(raw_data, list) or not isinstance(acquisition, dict):
        raise ContractError("pool: arquivos inválidos")
    raws = {}
    for data in raw_data:
        raw = RawDocument.from_mapping(data)
        key = (raw.document_id, raw.document_version)
        if key in raws:
            raise ContractError("pool: raw duplicado")
        raws[key] = raw
    documents = load_prepared_documents(directory / "prepared.json")
    pool.validate(raws, documents, acquisition)
    return pool, raws, documents, acquisition


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="aries historical",
        description=__doc__,
        epilog="NCBI policies: https://www.ncbi.nlm.nih.gov/home/about/policies/; unknown rights do not authorize text storage/export.",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    acquire_parser = commands.add_parser("acquire")
    acquire_parser.add_argument("--strategy", type=Path, required=True)
    acquire_parser.add_argument("--sampling-plan", type=Path, required=True)
    acquire_parser.add_argument("--permissions", type=Path)
    acquire_parser.add_argument("--database", type=Path, required=True)
    acquire_parser.add_argument("--prepared-database", type=Path, required=True)
    acquire_parser.add_argument("--output-directory", type=Path, required=True)
    acquire_parser.add_argument("--pool-version", required=True)
    acquire_parser.add_argument("--provenance", choices=["human", "synthetic"], required=True)
    acquire_parser.add_argument("--allow-network", action="store_true", required=True)
    inspect_parser = commands.add_parser("inspect")
    inspect_parser.add_argument("--directory", type=Path, required=True)
    select_parser = commands.add_parser("select")
    select_parser.add_argument("--directory", type=Path, required=True)
    select_parser.add_argument("--plan", type=Path, required=True)
    select_parser.add_argument("--output-directory", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "acquire":
            config = PubMedConfig(
                email=os.environ.get("NCBI_EMAIL", ""),
                tool=os.environ.get("NCBI_TOOL", "aries-prototype"),
                api_key=os.environ.get("NCBI_API_KEY") or None,
            )
            strategy, selection = read_json(args.strategy), read_json(args.sampling_plan)
            permission_data = read_json(args.permissions) if args.permissions else []
            if not isinstance(permission_data, list):
                raise ContractError("permissions: lista obrigatória")
            permissions = tuple(ContentPermission.from_mapping(row) for row in permission_data)
            if args.database.resolve() == args.prepared_database.resolve() or (
                args.prepared_database.exists()
                and args.database.exists()
                and args.database.samefile(args.prepared_database)
            ):
                raise ContractError("acquisition: bancos devem ser diferentes")
            software = software_snapshot()
            args.output_directory.mkdir(mode=0o700, exist_ok=False)
            # Captura configuração/software antes da rede; saída nova nunca sobrescreve execução.
            write_artifact(args.output_directory / "software.json", software)
            write_artifact(args.output_directory / "strategy.json", strategy)
            with (
                SQLiteDocumentRepository(args.database) as raw_repo,
                SQLitePreparedDocumentRepository(args.prepared_database) as prepared_repo,
            ):
                result = acquire(
                    strategy,
                    selection,
                    PubMedHttpClient(config),
                    RSSHttpClient(RSSHttpConfig()),
                    raw_repo,
                    prepared_repo,
                    permissions=permissions,
                    pool_version=args.pool_version,
                    provenance=args.provenance,
                    software_commit=software["commit"],
                    software_tree_sha256=software["tree_sha256"],
                )
            pool, raws, documents, acquisition = (
                result.pool,
                result.raws,
                result.prepared,
                result.acquisition,
            )
            write_artifact(args.output_directory / "acquisition.json", acquisition)
            write_artifact(
                args.output_directory / "raw.json",
                [
                    {**asdict(row), "collected_at": row.collected_at.isoformat()}
                    for row in raws.values()
                ],
            )
            write_artifact(
                args.output_directory / "prepared.json",
                [row.to_mapping() for row in documents.values()],
            )
            write_artifact(args.output_directory / "pool.json", pool.to_mapping())
            report = coverage(pool, raws, documents, acquisition)
            write_artifact(args.output_directory / "coverage.json", report)
            candidates = [row.candidate for row in pool.entries]
            _, _, components, _ = analyze_pool(candidates, documents, raws)
            groups: dict[int, list[str]] = {}
            for index, component in enumerate(components):
                groups.setdefault(component, []).append(candidates[index].prepared.prepared_id)
            write_artifact(
                args.output_directory / "known-groups.json",
                {
                    "pool_sha256": pool.pool_sha256,
                    "method": "S15 identity/external/body/explicit-group; no semantic matching",
                    "groups": [sorted(group) for group in groups.values()],
                },
            )
            print(
                json.dumps(
                    {"component": "aries.historical", "status": acquisition["status"], **report}
                )
            )
            return int(acquisition["technical_errors"] > 0)
        pool, raws, documents, acquisition = load_pool(args.directory)
        if args.command == "inspect":
            print(json.dumps(coverage(pool, raws, documents, acquisition)))
            return 0
        plan = read_json(args.plan)
        selected, diagnostic = select_calibration(
            [row.candidate for row in pool.entries],
            documents,
            plan,
            created_at=datetime.now(timezone.utc),
            provenance=pool.provenance,
            raw_documents=raws,
        )
        if selected is not None:
            selected_ids = {row.prepared.prepared_id for row in selected.examples}
            if any(
                row.exclusion_reasons
                for row in pool.entries
                if row.candidate.prepared.prepared_id in selected_ids
            ):
                raise ContractError("selection: item histórico inelegível")
        args.output_directory.mkdir(mode=0o700, exist_ok=False)
        receipt = {
            **diagnostic,
            "historical_pool_sha256": pool.pool_sha256,
            "sampler_version": "calibration-sampler-v1.1",
            "requested_count": 60,
            "effective_count": len(selected.examples) if selected else 0,
        }
        write_artifact(args.output_directory / "selection.json", receipt)
        if selected is not None:
            write_artifact(args.output_directory / "candidate-manifest.json", selected.to_mapping())
            for reviewer in ("reviewer-A", "reviewer-B"):
                write_artifact(
                    args.output_directory / f"{reviewer}.json",
                    export_package(selected, documents, annotator_id=reviewer, annotation_round=1),
                )
        print(json.dumps({"component": "aries.historical.selection", **receipt}))
        return 0 if selected else 1
    except (ContractError, PersistenceError, OSError):
        print(
            json.dumps(
                {
                    "component": "aries.historical",
                    "status": "failed",
                    "error_code": "INVALID_HISTORICAL_ARTIFACT",
                }
            ),
            file=sys.stderr,
        )
        return 1

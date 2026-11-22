"""Execução e reabertura do piloto E3-B (contrato ``e3-pilot-run-v1``).

Por alvo, em ordem: direitos do perfil → exclusão declarada → coleta pelo ``PubMedCollector``
(uma ESearch e uma EFetch) → identidade PMID/DOI → exclusão pela identidade obtida →
duplicata no piloto → escopo do conteúdo → ingestão ARIE/1 → análise S42-M. Reservas só
entram no lugar de um primário não admitido, com o motivo registrado. Falha transitória
de rede ou de integridade encerra a execução sem resultados nem recibo; nada é reenviado.
"""

from __future__ import annotations

import json
import os
from collections import Counter
from collections.abc import Callable, Iterator, Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, cast
from uuid import uuid4

from briefing_catalog.identity import identity_keys, normalize_doi
from d4_monitoring.cycle import a05_state, topology
from d4_monitoring.ledger import AnalysisLedger
from langsmith import tracing_context
from s37_p.workflow import validate_row
from s39_p.storage import create, hashes, private, save, unseal
from s42_m.graph import build as build_analysis
from s42_m.graph import initial
from s42_m.workflow import configuration as analysis_configuration

from aries.collection import CollectionError, CollectionRequest
from aries.collection.pubmed import PubMedCollector, parse_records
from aries.collection.pubmed_http import PubMedConfig, Transport
from aries.contracts import ContractError, RawDocument
from aries.extraction.workflow import file_hash
from aries.ingestion import ingest
from aries.persistence.sqlite import SQLiteDocumentRepository
from aries.preprocessing.contracts import fingerprint

from . import RUN_SCHEMA, VERSION
from .acquisition import (
    RecordingPubMedClient,
    ReplayPubMedClient,
    check_authorization,
    consume_authorization,
    live_config,
    load_manifest,
    read_response,
)
from .profile import (
    excluded_by,
    load_exclusions,
    load_profile,
    max_requests,
    profile_sha256,
    rights_gap,
    target_keys,
)

MODES = ("REPLAY", "LIVE")
ADMITTED = ("ADMITTED", "ALREADY_ANALYZED")
NOT_REJECTED = (*ADMITTED, "NOT_ACTIVATED")
SOURCE = {"source_id": "pubmed", "source_name": "PubMed"}


def implementation() -> dict[str, str]:
    root = Path(__file__).resolve().parents[2]
    paths = [
        *Path(__file__).parent.glob("*.py"),
        root / "src/aries/collection/pubmed.py",
        root / "src/aries/collection/pubmed_http.py",
        root / "src/aries/ingestion.py",
        root / "src/aries/persistence/sqlite.py",
        root / "extensions/briefing_catalog/identity.py",
        root / "extensions/d4_monitoring/ledger.py",
    ]
    return {str(p.relative_to(root)): file_hash(p) for p in sorted(paths)}


def analysis_configuration_sha256() -> str:
    return str(fingerprint({"e3": VERSION, "s42_m": analysis_configuration()}))


class StaticCollector:
    """Entrega à ingestão existente só o documento já verificado; mesma identidade do coletor."""

    source_id = PubMedCollector.source_id
    component = PubMedCollector.component
    version = PubMedCollector.version

    def __init__(self, documents: list[RawDocument]) -> None:
        self.documents = documents

    def collect(self, request: CollectionRequest) -> Iterator[RawDocument]:
        return iter(self.documents)


def record_identity(document: RawDocument) -> tuple[str, set[str]]:
    metadata = json.loads(document.metadata_json or "{}")
    dois = {
        doi
        for item in metadata.get("identifiers", [])
        if str(item.get("type") or "").lower() == "doi"
        and (doi := normalize_doi(item.get("value")))
    }
    return str(document.external_id), dois


def query(target: Mapping[str, Any]) -> CollectionRequest:
    term = f"{target['pmid']}[uid]" if target["pmid"] else f"{target['doi']}[doi]"
    return CollectionRequest(term, max_records=1, batch_size=1)


def reference(
    profile: Mapping[str, Any], target_id: str, item: Mapping[str, Any]
) -> dict[str, Any]:
    return {
        "selection_key": fingerprint(
            ["e3", profile["profile_id"], target_id, item["document_id"], item["document_version"]]
        ),
        "source": dict(SOURCE),
        "admission_file": profile["rights_decision"]["reference"],
        "document_id": item["document_id"],
        "document_version": item["document_version"],
    }


def counts(targets: list[dict[str, Any]], processed: list[dict[str, Any]]) -> dict[str, Any]:
    a05: Counter[str] = Counter()
    scores: Counter[str] = Counter()
    for item in processed:
        stages = item["row"]["analysis"]["stages"]
        a05[a05_state(stages["classification"])] += 1
        priority = stages["prioritization"]["result"]
        if priority is not None:
            scores[str(priority["decision"]["review_priority"])] += 1
    return {
        "targets": len(targets),
        "decisions": dict(sorted(Counter(t["decision"] for t in targets).items())),
        "requests": sum(len(t["responses"]) for t in targets),
        "admitted": sum(t["decision"] in ADMITTED for t in targets),
        "processed": len(processed),
        "stage_failures": sum(item["failed"] for item in processed),
        "a05": dict(sorted(a05.items())),
        "s34_scores": dict(sorted(scores.items())),
    }


def status(summary: Mapping[str, Any]) -> str:
    """Estado operacional da execução; ``COMPLETED`` só quando nenhum alvo tentado foi recusado.

    Recusa de um primário continua visível mesmo quando uma reserva o substitui: um resultado
    parcial nunca aparece como execução integral. Nenhum estado é avaliação científica.
    """
    if summary["admitted"] == 0:
        return "NO_DOCUMENT_ADMITTED"
    if summary["stage_failures"]:
        return "COMPLETED_WITH_STAGE_FAILURES"
    rejected = sum(
        n for decision, n in summary["decisions"].items() if decision not in NOT_REJECTED
    )
    return "COMPLETED_WITH_REJECTIONS" if rejected else "COMPLETED"


class _Pilot:
    def __init__(
        self,
        profile: dict[str, Any],
        exclusions: dict[str, Any],
        client: ReplayPubMedClient | RecordingPubMedClient,
        repository: SQLiteDocumentRepository,
        ledger: AnalysisLedger,
        run_id: str,
        clock: Callable[[], datetime],
        overrides: Mapping[str, Callable[..., dict[str, Any]]],
        before_document: Callable[[dict[str, Any]], None] | None,
    ) -> None:
        self.profile = profile
        self.exclusions = exclusions
        self.client = client
        self.repository = repository
        self.ledger = ledger
        self.run_id = run_id
        self.clock = clock
        self.before_document = before_document
        self.analysis = build_analysis(overrides=dict(overrides))
        self.configuration = analysis_configuration_sha256()
        self.admitted_keys: set[str] = set()
        self.targets: list[dict[str, Any]] = []
        self.processed: list[dict[str, Any]] = []

    def execute(self) -> None:
        targets = self.profile["targets"]
        failed: list[dict[str, str]] = []
        for target in (t for t in targets if t["role"] == "PRIMARY"):
            decision = self.target(target, None)
            if decision["decision"] not in ADMITTED:
                failed.append({"target_id": target["target_id"], "reason": decision["decision"]})
        for target in (t for t in targets if t["role"] == "RESERVE"):
            admitted = sum(t["decision"] in ADMITTED for t in self.targets)
            if not failed or admitted >= self.profile["max_documents"]:
                reason = "NO_PRIMARY_FAILURE" if not failed else "DOCUMENT_LIMIT_REACHED"
                self.targets.append(self.base(target, None) | self.outcome("NOT_ACTIVATED", reason))
                continue
            # Substituição explícita: a reserva registra qual primário substitui e por quê.
            substituted = failed.pop(0)
            decision = self.target(target, substituted)
            if decision["decision"] not in ADMITTED:
                failed.append({"target_id": target["target_id"], "reason": decision["decision"]})

    @staticmethod
    def base(target: Mapping[str, Any], substitutes: dict[str, str] | None) -> dict[str, Any]:
        return {
            "target_id": target["target_id"],
            "role": target["role"],
            "declared": {"pmid": target["pmid"], "doi": target["doi"]},
            "dimension": target["dimension"],
            "substitutes": substitutes,
            "responses": [],
            "observed": None,
            "document": None,
        }

    @staticmethod
    def outcome(decision: str, reason: str | None, **extra: Any) -> dict[str, Any]:
        return {"decision": decision, "reason": reason, **extra}

    def target(self, target: dict[str, Any], substitutes: dict[str, str] | None) -> dict[str, Any]:
        row = self.base(target, substitutes)
        row.update(self.evaluate(target, row))
        self.targets.append(row)
        return row

    def evaluate(self, target: dict[str, Any], row: dict[str, Any]) -> dict[str, Any]:
        # Direitos antes de qualquer consulta: o registro PubMed inteiro precisa estar coberto.
        gap = rights_gap(target["rights"])
        if gap is not None:
            return self.outcome("REJECTED_RIGHTS", gap)
        declared = excluded_by(target_keys(target), self.exclusions)
        if declared is not None:
            return self.outcome(declared[0], "DECLARED_IDENTIFIER", matched=declared[1])
        if target_keys(target) & self.admitted_keys:
            return self.outcome("DUPLICATE_IN_PILOT", "DECLARED_IDENTIFIER")

        collector = PubMedCollector(cast(Any, self.client), now=self.clock)
        self.client.target_id = target["target_id"]
        mark = len(self.client.served)
        request = query(target)
        try:
            documents = list(collector.collect(request))
        except CollectionError as error:
            row["responses"] = [s["sha256"] for s in self.client.served[mark:]]
            if error.retryable:
                raise  # rede: encerra a execução sem confirmação; nada é reenviado
            return self.outcome("ACQUISITION_FAILED", error.code)
        row["responses"] = [s["sha256"] for s in self.client.served[mark:]]
        search = collector.search_result
        if not documents:
            return self.outcome("NOT_FOUND", "ESEARCH_ZERO_RESULTS")
        if search is not None and search.total > 1:
            return self.outcome("AMBIGUOUS_IDENTIFIER", f"ESEARCH_{search.total}_RESULTS")

        document = documents[0]
        pmid, dois = record_identity(document)
        row["observed"] = {"pmid": pmid, "dois": sorted(dois)}
        if target["pmid"] is not None and pmid != target["pmid"]:
            return self.outcome("IDENTITY_MISMATCH", "PMID_MISMATCH")
        if target["doi"] is not None and target["doi"] not in dois:
            return self.outcome("IDENTITY_MISMATCH", "DOI_MISMATCH" if dois else "DOI_ABSENT")
        keys = identity_keys(dois=dois, pmids=[pmid])
        observed = excluded_by(keys, self.exclusions)
        if observed is not None:
            return self.outcome(observed[0], "OBSERVED_IDENTIFIER", matched=observed[1])
        if keys & self.admitted_keys:
            return self.outcome("DUPLICATE_IN_PILOT", "OBSERVED_IDENTIFIER")
        scope = json.loads(document.metadata_json or "{}").get("content_scope")
        if scope != "abstract":
            return self.outcome("REJECTED_CONTENT_SCOPE", str(scope))

        result = ingest(
            StaticCollector([document]),
            request,
            self.repository,
            execution_id=f"{self.run_id}:{target['target_id']}",
            now=self.clock,
        )
        if result.execution.error_code is not None or len(result.documents) != 1:
            return self.outcome("INGESTION_FAILED", result.execution.error_code)
        receipt = result.documents[0]
        self.admitted_keys |= keys
        row["document"] = {
            "document_id": receipt.document_id,
            "document_version": receipt.document_version,
            "external_id": receipt.external_id,
            "content_sha256": receipt.content_sha256,
            "ingestion_outcome": receipt.outcome.value,
            "content_scope": scope,
            "rights": {
                "reference": self.profile["rights_decision"]["reference"],
                "material": sorted(target["rights"]["fields"]),
                "purposes": target["rights"]["purposes"],
                "full_text": False,
                "redistribute": False,
            },
        }
        if self.ledger.contains(receipt.document_id, receipt.document_version, self.configuration):
            return self.outcome("ALREADY_ANALYZED", None)
        self.analyze(target, row["document"])
        return self.outcome("ADMITTED", None)

    def analyze(self, target: Mapping[str, Any], item: dict[str, Any]) -> None:
        raw = self.repository.get(item["document_id"], item["document_version"])
        if raw is None:
            raise ContractError("E3_DOCUMENT_MISSING")
        ref = reference(self.profile, target["target_id"], item)
        if self.before_document is not None:
            self.before_document(item)
        with tracing_context(enabled=False):
            result = self.analysis.invoke(
                initial(raw, ref, self.run_id, self.configuration), config={"recursion_limit": 16}
            )
        validate_row(result["row"], ref, raw)
        self.processed.append(
            {
                "target_id": target["target_id"],
                "selection_key": ref["selection_key"],
                "document_id": item["document_id"],
                "document_version": item["document_version"],
                "row": result["row"],
                "row_sha256": fingerprint(result["row"]),
                "trace": result["trace"],
                "errors": result["errors"],
                "failed": result["failed"],
            }
        )


def run(
    profile_value: Mapping[str, Any],
    exclusions: Path,
    state_dir: Path,
    output: Path,
    *,
    mode: str = "REPLAY",
    replay: Path | None = None,
    authorization: Path | None = None,
    transport: Transport | None = None,
    clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
    analysis_overrides: Mapping[str, Callable[..., dict[str, Any]]] | None = None,
    before_document: Callable[[dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    """Uma execução supervisionada; diretório de saída sempre novo. REPLAY é o padrão."""
    profile = load_profile(profile_value)
    digest = profile_sha256(profile)
    excluded = load_exclusions(unseal(exclusions))
    if mode not in MODES:
        raise ContractError("E3_MODE")
    approval: tuple[dict[str, Any], str] | None = None
    config: PubMedConfig | None = None
    if mode == "REPLAY":
        if replay is None:
            raise ContractError("E3_REPLAY_REQUIRED")
        if authorization is not None or transport is not None:
            raise ContractError("E3_LIVE_ARGUMENT_IN_REPLAY")
    else:
        if replay is not None:
            raise ContractError("E3_REPLAY_IN_LIVE")
        # Verificação antes de criar qualquer diretório ou abrir qualquer conexão.
        approval = check_authorization(authorization, digest, max_requests(profile), clock())
        config = live_config()  # identificação NCBI antes de criar ou consumir qualquer coisa
    state_dir = private(state_dir)
    state_dir.mkdir(mode=0o700, exist_ok=True)
    output = create(output, (state_dir,))
    client: ReplayPubMedClient | RecordingPubMedClient
    if approval is not None and config is not None:
        client = RecordingPubMedClient(
            output, approval[0]["max_requests"], config, transport=transport, clock=clock
        )
    else:
        assert replay is not None
        client = ReplayPubMedClient(replay)
    repository = SQLiteDocumentRepository(state_dir / "documents.sqlite3")
    ledger = AnalysisLedger(state_dir / "analyses.sqlite3")
    run_id = str(uuid4())
    try:
        pilot = _Pilot(
            profile,
            excluded,
            client,
            repository,
            ledger,
            run_id,
            clock,
            dict(analysis_overrides or {}),
            before_document,
        )
        if approval is not None:
            # Último passo antes da primeira requisição; o registro privado fica no estado.
            consume_authorization(
                state_dir,
                approval[1],
                {
                    "run_id": run_id,
                    "profile_sha256": digest,
                    "output": os.path.relpath(output, Path.cwd()),
                    "max_requests": approval[0]["max_requests"],
                    "consumed_at": clock().isoformat(),
                },
            )
        try:
            save(
                output / "run.json",
                {
                    "schema": RUN_SCHEMA,
                    "run_id": run_id,
                    "started_at": clock().isoformat(),
                    "mode": mode,
                    "profile": profile,
                    "profile_sha256": digest,
                    "exclusions_sha256": fingerprint(excluded),
                    "exclusions_catalog_import_id": excluded["catalog_import_id"],
                    "replay": (
                        {"path": str(replay), "manifest_sha256": client.manifest_sha256}
                        if isinstance(client, ReplayPubMedClient)
                        else None
                    ),
                    "authorization_sha256": approval[1] if approval else None,
                    "software": implementation(),
                    "analysis_configuration_sha256": pilot.configuration,
                    "analysis_topology": topology(pilot.analysis),
                    "state": {"documents": "documents.sqlite3", "analyses": "analyses.sqlite3"},
                    "llm": False,
                    "gcp": False,
                    "alert_authorized": False,
                    "notifications": 0,
                    "scientific_evaluation": "NOT_PERFORMED",
                },
            )
            pilot.execute()
        except BaseException as error:
            # Sem results nem recibo: nada fica confirmado, e o livro não recebe análises.
            # Em LIVE, tentativas e respostas já recebidas ficam auditáveis no acquisition.json.
            if isinstance(client, RecordingPubMedClient):
                save(output / "acquisition.json", client.manifest())
            save(
                output / "interrupted.json",
                {
                    "schema": RUN_SCHEMA,
                    "run_id": run_id,
                    "mode": mode,
                    "authorization_sha256": approval[1] if approval else None,
                    "error_type": type(error).__name__,
                    "error_code": getattr(error, "code", None),
                    "completed_targets": [t["target_id"] for t in pilot.targets],
                    "requests": len(client.served),
                    "at": clock().isoformat(),
                },
            )
            raise
        files = ["run.json", "results.json"]
        if isinstance(client, RecordingPubMedClient):
            save(output / "acquisition.json", client.manifest())
            files.append("acquisition.json")
        summary = counts(pilot.targets, pilot.processed)
        save(
            output / "results.json",
            {
                "schema": RUN_SCHEMA,
                "run_id": run_id,
                "targets": pilot.targets,
                "processed": pilot.processed,
                "counts": summary,
                "status": status(summary),
                "alert_authorized": False,
                "notifications": 0,
                "scientific_evaluation": "NOT_PERFORMED",
            },
        )
        # Ordem da D4: recibo sela a execução antes do livro (ao menos uma vez, nunca exatamente).
        save(
            output / "receipt.json",
            {"schema": RUN_SCHEMA, "complete": True, "files": hashes(output, tuple(files))},
        )
        ledger.record(
            [
                {
                    "document_id": item["document_id"],
                    "document_version": item["document_version"],
                    "configuration_sha256": pilot.configuration,
                    "run_id": run_id,
                    "cycle_id": profile["profile_id"],
                    "selection_key": item["selection_key"],
                    "row_sha256": item["row_sha256"],
                    "outcome": "STAGE_FAILED" if item["failed"] else "ANALYZED",
                    "recorded_at": clock().isoformat(),
                }
                for item in pilot.processed
            ]
        )
    finally:
        repository.close()
    return reopen(output, state_dir)


def reopen(output: Path, state_dir: Path) -> dict[str, Any]:
    """Reabertura independente: hashes, respostas brutas, documentos, linhas, livro e contagens."""
    output, state_dir = private(output), private(state_dir)
    if not (output / "receipt.json").is_file():
        raise ContractError("E3_RUN_INCOMPLETE")
    run_value = unseal(output / "run.json")
    receipt = unseal(output / "receipt.json")
    live = run_value["mode"] == "LIVE"
    files = ("run.json", "results.json", *(("acquisition.json",) if live else ()))
    if (
        run_value["schema"] != RUN_SCHEMA
        or receipt["complete"] is not True
        or receipt["files"] != hashes(output, files)
        or run_value["software"] != implementation()
        or run_value["analysis_configuration_sha256"] != analysis_configuration_sha256()
        or profile_sha256(load_profile(run_value["profile"])) != run_value["profile_sha256"]
        or run_value["alert_authorized"] is not False
        or run_value["llm"] is not False
        or run_value["gcp"] is not False
    ):
        raise ContractError("E3_RUN_INTEGRITY")
    if live:
        manifest, _ = load_manifest(output / "acquisition.json")
        base = output
    else:
        manifest, manifest_sha = load_manifest(Path(run_value["replay"]["path"]))
        if manifest_sha != run_value["replay"]["manifest_sha256"]:
            raise ContractError("E3_REPLAY_MANIFEST_CHANGED")
        base = private(Path(run_value["replay"]["path"])).parent
    by_sha = {e["sha256"]: e for e in manifest["responses"]}
    results = unseal(output / "results.json")
    profile = run_value["profile"]
    rows = {p["target_id"]: p for p in results["processed"]}
    ledger = {
        (e["document_id"], e["document_version"]): e
        for e in AnalysisLedger(state_dir / "analyses.sqlite3").entries()
        if e["configuration_sha256"] == run_value["analysis_configuration_sha256"]
    }
    repository = SQLiteDocumentRepository(state_dir / "documents.sqlite3")
    try:
        for target in results["targets"]:
            payloads = {}
            for digest in target["responses"]:
                entry = by_sha.get(digest)
                if entry is None:
                    raise ContractError("E3_RESPONSE_NOT_IN_MANIFEST")
                payloads[entry["operation"]] = read_response(base, entry)
            item = target["document"]
            if target["decision"] not in ADMITTED:
                if item is not None or target["target_id"] in rows:
                    raise ContractError("E3_REJECTED_TARGET_HAS_DOCUMENT")
                continue
            # O documento guardado tem de ser exatamente o que a resposta bruta reproduz.
            raw = repository.get(item["document_id"], item["document_version"])
            pmid = target["observed"]["pmid"]
            if raw is None or "efetch" not in payloads:
                raise ContractError("E3_DOCUMENT_MISSING")
            (record,) = parse_records(payloads["efetch"], (pmid,))
            if (
                raw.external_id != pmid
                or raw.title != record.title
                or raw.original_text != record.abstract
                or raw.metadata_json != record.metadata_json
                or raw.content_sha256 != item["content_sha256"]
            ):
                raise ContractError("E3_DOCUMENT_MISMATCH")
            processed = rows.get(target["target_id"])
            if target["decision"] == "ALREADY_ANALYZED":
                if processed is not None:
                    raise ContractError("E3_DUPLICATE_ANALYSIS")
                continue
            if processed is None:
                raise ContractError("E3_ANALYSIS_MISSING")
            validate_row(processed["row"], reference(profile, target["target_id"], item), raw)
            entry = ledger.get((item["document_id"], item["document_version"]))
            if (
                processed["row_sha256"] != fingerprint(processed["row"])
                or entry is None
                or entry["run_id"] != run_value["run_id"]
                or entry["row_sha256"] != processed["row_sha256"]
            ):
                raise ContractError("E3_LEDGER_MISMATCH")
            priority = processed["row"]["analysis"]["stages"]["prioritization"]["result"]
            if priority is not None and priority.get("alert_authorized") is not False:
                raise ContractError("E3_ALERT_FORBIDDEN")
    finally:
        repository.close()
    expected = counts(results["targets"], results["processed"])
    if (
        expected != results["counts"]
        or status(expected) != results["status"]
        or results["alert_authorized"] is not False
        or len(results["processed"]) != len(rows)
    ):
        raise ContractError("E3_COUNTS_MISMATCH")
    return {
        "run_id": run_value["run_id"],
        "mode": run_value["mode"],
        "profile_id": profile["profile_id"],
        "profile_sha256": run_value["profile_sha256"],
        "status": results["status"],
        "counts": results["counts"],
        "targets": [
            {
                "target_id": t["target_id"],
                "role": t["role"],
                "decision": t["decision"],
                "reason": t["reason"],
                "substitutes": t["substitutes"],
                "observed": t["observed"],
                "document": (
                    {
                        k: t["document"][k]
                        for k in ("document_id", "document_version", "content_sha256")
                    }
                    if t["document"] is not None
                    else None
                ),
            }
            for t in results["targets"]
        ],
        "alert_authorized": False,
    }

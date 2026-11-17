"""A09-P2 — avaliações consultivas derivadas de C0/C1-v2, persistência e reabertura.

Uma avaliação ``a09-consultative-assessment-v1`` por documento e condição (até 46 no
E23); assessments S34 novos só para C0 elegível. A quantidade de avaliações não é a
quantidade de scores, e C0 e C1-v2 nunca são unidos em uma prioridade única.

A saída é um diretório privado novo sob ``data/`` (``s39_p.storage``: criação
exclusiva, ``0700``/``0600``, envelope selado, sem sobrescrita), fora dos diretórios de
E23, C0, C1-v2 e C1-v3. Os hashes lógicos não dependem do relógio; instantes de
execução ficam só no recibo.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from a09_consultative_compat import software_compatible
from s39_p.storage import create, hashes, private, save, unseal

from aries.classification.contracts import object_fields
from aries.extraction.workflow import file_hash
from aries.preprocessing.contracts import fingerprint
from aries.prioritization.contracts import PriorityAssessment
from aries.prioritization.policy import METHOD as S34_METHOD
from aries.prioritization.policy import VERSION as S34_VERSION

from .contracts import METHOD, ROUTINGS, SCHEMA, VERSION, ConsultativeAssessment, require
from .policy import evaluate
from .sources import C0, C1V2, CONDITIONS, S34_STATUSES, Entry, Sources, entries, reopen_sources

MANIFEST_SCHEMA = "a09-p2-derived-manifest-v1"
S34_SCHEMA = "a09-p2-s34-derived-v1"
RECORDS_SCHEMA = "a09-p2-consultative-records-v1"
INDEX_SCHEMA = "a09-p2-consultative-index-v1"
RECEIPT_SCHEMA = "a09-p2-derived-receipt-v1"
DERIVATION = {"method": "a09-p2-derivation", "version": "a09-p2-v1"}
RECORD_FILES = {C0: "a09-C0.json", C1V2: "a09-C1-v2.json"}
FILES = (
    "s34-assessments.json",
    RECORD_FILES[C0],
    RECORD_FILES[C1V2],
    "index.json",
    "manifest.json",
)
#: Ordem do índice: condição e posição E23; não é ordem de prioridade.
INDEX_ORDER = "CONDITION_THEN_E23_RANK_NOT_PRIORITY"
DISPLAY_STATES = ("DISPLAYABLE", "REDACTED")
_S34_KEYS = {
    "condition",
    "rank",
    "candidate_id",
    "document_id",
    "document_version",
    "prepared_id",
    "upstream",
    "assessment",
    "assessment_sha256",
    "record_id",
}
_RECORD_KEYS = {
    "condition",
    "rank",
    "candidate_id",
    "document_id",
    "document_version",
    "prepared_id",
    "prepared_sha256",
    "content_sha256",
    "query_identity",
    "display_state",
    "display_reason",
    "s34_derivation",
    "s34_record_id",
    "assessment",
    "record_id",
}


def implementation() -> dict[str, str]:
    """Software que define a derivação: pacote A09, S34 e projeções S51 reutilizadas."""
    root = Path(__file__).resolve().parents[2]
    paths = [
        *Path(__file__).parent.glob("*.py"),
        *(root / "src/aries/prioritization").glob("*.py"),
        root / "demo/s51/presentation.py",
        root / "demo/s51/c1v2.py",
        root / "demo/s51/comparison.py",
    ]
    return {str(path.relative_to(root)): file_hash(path) for path in sorted(paths)}


def _sealed_id(value: dict[str, Any]) -> str:
    return str(fingerprint({k: v for k, v in value.items() if k != "record_id"}))


def _s34_record(entry: Entry) -> dict[str, Any]:
    assessment = entry.item.s34_assessment
    assert assessment is not None
    mapping = assessment.to_mapping()
    value: dict[str, Any] = {
        "condition": entry.condition,
        "rank": entry.rank,
        "candidate_id": entry.candidate_id,
        "document_id": entry.document_id,
        "document_version": entry.document_version,
        "prepared_id": entry.prepared_id,
        "upstream": {
            "classification_sha256": assessment.classification_sha256,
            "extraction_sha256": assessment.extraction_sha256,
            "summary_sha256": assessment.summary_sha256,
        },
        "assessment": mapping,
        "assessment_sha256": mapping["result_sha256"],
    }
    value["record_id"] = _sealed_id(value)
    return value


def _record(entry: Entry, result: ConsultativeAssessment, s34_id: str | None) -> dict[str, Any]:
    value: dict[str, Any] = {
        "condition": entry.condition,
        "rank": entry.rank,
        "candidate_id": entry.candidate_id,
        "document_id": entry.document_id,
        "document_version": entry.document_version,
        "prepared_id": entry.prepared_id,
        "prepared_sha256": entry.prepared_sha256,
        "content_sha256": entry.content_sha256,
        # Identidade opaca da consulta S51; liga o registro ao detalhe do portal (P3).
        "query_identity": entry.query_identity,
        "display_state": entry.display_state,
        "display_reason": entry.display_reason,
        "s34_derivation": entry.s34_status,
        "s34_record_id": s34_id,
        "assessment": result.to_mapping(),
    }
    value["record_id"] = _sealed_id(value)
    return value


def _index(records: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Índice mínimo para a futura fila; agrupa sem criar ordem numérica sem score."""
    rows = []
    groups: dict[str, dict[str, list[str]]] = {}
    for condition in CONDITIONS:
        groups[condition] = {routing: [] for routing in ROUTINGS}
        for record in records[condition]["records"]:
            assessment = record["assessment"]
            rows.append(
                {
                    "record_id": record["record_id"],
                    "condition": condition,
                    "rank": record["rank"],
                    "candidate_id": record["candidate_id"],
                    "document_id": record["document_id"],
                    "document_version": record["document_version"],
                    "query_identity": record["query_identity"],
                    "assessment_id": assessment["assessment_id"],
                    "routing": assessment["routing"],
                    "score": assessment["score"],
                    "reason_code": assessment["reason"]["code"],
                    "reason_stage": assessment["reason"]["stage"],
                    "review_indication": assessment["review"]["indication"],
                    "review_performed": assessment["review"]["performed"],
                    "support_status": assessment["support"]["status"],
                    "display_state": record["display_state"],
                    "display_reason": record["display_reason"],
                    "artifact": RECORD_FILES[condition],
                }
            )
            groups[condition][assessment["routing"]].append(record["record_id"])
    return {"schema": INDEX_SCHEMA, "order": INDEX_ORDER, "entries": rows, "groups": groups}


def _counts(s34: dict[str, Any], records: dict[str, dict[str, Any]]) -> dict[str, Any]:
    def tally(rows: list[dict[str, Any]], key: Callable[[dict[str, Any]], Any]) -> dict[str, int]:
        return dict(sorted(Counter(str(key(r)) for r in rows).items()))

    per: dict[str, Any] = {}
    for condition in CONDITIONS:
        rows = records[condition]["records"]
        scored = [r for r in rows if r["assessment"]["score"] is not None]
        per[condition] = {
            "documents": len(rows),
            "routing": tally(rows, lambda r: r["assessment"]["routing"]),
            "reason": tally(rows, lambda r: r["assessment"]["reason"]["code"]),
            "review_indication": tally(rows, lambda r: r["assessment"]["review"]["indication"]),
            "support": tally(rows, lambda r: r["assessment"]["support"]["status"]),
            "display": tally(rows, lambda r: r["display_state"]),
            "s34_derivation": tally(rows, lambda r: r["s34_derivation"]),
            "s34_scores": tally(scored, lambda r: r["assessment"]["score"]),
        }
    return {
        "assessments": sum(per[c]["documents"] for c in CONDITIONS),
        "s34_assessments": len(s34["records"]),
        "conditions": per,
    }


@dataclass(frozen=True)
class Derivation:
    """Resultado lógico em memória; ``now`` é metadado operacional, fora dos hashes."""

    now: datetime
    manifest: dict[str, Any]
    s34: dict[str, Any]
    records: dict[str, dict[str, Any]]
    index: dict[str, Any]

    def artifacts(self) -> dict[str, dict[str, Any]]:
        return {
            "s34-assessments.json": self.s34,
            RECORD_FILES[C0]: self.records[C0],
            RECORD_FILES[C1V2]: self.records[C1V2],
            "index.json": self.index,
            "manifest.json": self.manifest,
        }


def _manifest(
    origins: dict[str, Any],
    s34: dict[str, Any],
    records: dict[str, dict[str, Any]],
    index: dict[str, Any],
) -> dict[str, Any]:
    c0, c1 = origins[C0], origins[C1V2]
    batch = c1["batch"]
    software = implementation()
    logical = {
        "s34-assessments.json": s34,
        RECORD_FILES[C0]: records[C0],
        RECORD_FILES[C1V2]: records[C1V2],
        "index.json": index,
    }
    return {
        "schema": MANIFEST_SCHEMA,
        "derivation": DERIVATION,
        "policies": {
            "a09": {"method": METHOD, "version": VERSION, "schema": SCHEMA},
            "s34": {"method": S34_METHOD, "version": S34_VERSION},
        },
        "sources": {
            "corpus_sha256": c0["corpus_sha256"],
            "corpus_schema": c0["corpus"]["schema"],
            "documents": len(c0["rows"]),
            C0: {
                "results_sha256": fingerprint(c0["results"]),
                "plan_sha256": c0["results"]["plan_sha256"],
                "authorization_sha256": c0["plan"]["authorization_sha256"],
                "producer_sha256": c0["receipt"]["producer_sha256"],
                "provenance": "DETERMINISTIC_RULE_BASELINE",
            },
            C1V2: {
                "manifest_sha256": fingerprint(batch["manifest"]),
                "producer_sha256": batch["manifest"]["producer_sha256"],
                "batch_status": batch["status"],
                "sessions": len(batch["sessions"]),
                "provenance": "GCP_PRIVATE_LLM_SEALED",
            },
        },
        "software": software,
        "software_sha256": fingerprint(software),
        "files": {name: fingerprint(value) for name, value in logical.items()},
        "counts": _counts(s34, records),
        "scientific_evaluation": "NOT_PERFORMED",
        "gold_reference": False,
        "alert_authorized": False,
    }


def derive(sources: Sources, clock: Callable[[], datetime]) -> Derivation:
    """Deriva em memória; nenhum artefato de origem é escrito ou reprocessado."""
    origins = reopen_sources(sources, clock)
    s34_records: list[dict[str, Any]] = []
    rows: dict[str, list[dict[str, Any]]] = {c: [] for c in CONDITIONS}
    for entry in entries(origins):
        result = evaluate(entry.item)
        s34_id = None
        if entry.item.s34_assessment is not None:
            s34_record = _s34_record(entry)
            s34_records.append(s34_record)
            s34_id = s34_record["record_id"]
            require(
                result.routing == "S34_COMPATIBLE"
                and result.s34_assessment_sha256 == s34_record["assessment_sha256"],
                "A09P2_S34_BINDING_INVALID",
            )
        rows[entry.condition].append(_record(entry, result, s34_id))
    s34 = {"schema": S34_SCHEMA, "condition": C0, "records": s34_records}
    records = {
        c: {"schema": RECORDS_SCHEMA, "condition": c, "records": rows[c]} for c in CONDITIONS
    }
    index = _index(records)
    manifest = _manifest(origins, s34, records, index)
    return Derivation(origins["now"], manifest, s34, records, index)


def persist(derivation: Derivation, output: Path, sources: Sources) -> dict[str, Any]:
    """Cria diretório novo, grava os artefatos e o recibo por último, depois reabre."""
    protected = (sources.corpus, sources.c0_results, sources.c1v2_batch, sources.c1v2_ledger)
    create(output, protected)
    for name, value in derivation.artifacts().items():
        save(output / name, value)
    save(
        output / "receipt.json",
        {
            "schema": RECEIPT_SCHEMA,
            "complete": True,
            "manifest_sha256": fingerprint(derivation.manifest),
            "files": hashes(output, FILES),
            # Metadados operacionais: fora da identidade lógica e dos hashes do manifesto.
            "operational": {
                "derived_at": derivation.now.isoformat(),
                "rights_checked_at": derivation.now.isoformat(),
            },
        },
    )
    return reopen_derived(output)


def _check_s34(s34: dict[str, Any]) -> dict[str, dict[str, Any]]:
    object_fields(s34, {"schema", "condition", "records"})
    require(s34["schema"] == S34_SCHEMA and s34["condition"] == C0, "A09P2_S34_INVALID")
    by_id: dict[str, dict[str, Any]] = {}
    candidates: set[str] = set()
    for record in s34["records"]:
        object_fields(record, _S34_KEYS)
        assessment = PriorityAssessment.from_mapping(record["assessment"])
        mapping = assessment.to_mapping()
        prepared = assessment.prepared
        require(
            record["condition"] == C0
            and record["record_id"] == _sealed_id(record)
            and record["assessment_sha256"] == mapping["result_sha256"]
            and (assessment.method, assessment.version) == (S34_METHOD, S34_VERSION)
            and record["upstream"]
            == {
                "classification_sha256": assessment.classification_sha256,
                "extraction_sha256": assessment.extraction_sha256,
                "summary_sha256": assessment.summary_sha256,
            }
            and (record["document_id"], record["document_version"], record["prepared_id"])
            == (
                prepared.source_document_id,
                prepared.source_document_version,
                prepared.prepared_id,
            ),
            "A09P2_S34_INVALID",
        )
        require(
            record["record_id"] not in by_id and record["candidate_id"] not in candidates,
            "A09P2_DUPLICATE_RECORD",
        )
        by_id[record["record_id"]] = record
        candidates.add(record["candidate_id"])
    return by_id


def _check_record(
    condition: str,
    record: dict[str, Any],
    manifest: dict[str, Any],
    s34: dict[str, dict[str, Any]],
) -> None:
    object_fields(record, _RECORD_KEYS)
    a = ConsultativeAssessment.from_mapping(record["assessment"])
    source = manifest["sources"][condition]
    require(
        record["record_id"] == _sealed_id(record)
        and record["condition"] == condition == a.origin.condition
        and (record["document_id"], record["document_version"])
        == (a.document_id, a.document_version)
        and a.prepared_id in (None, record["prepared_id"])
        and record["display_state"] in DISPLAY_STATES
        and record["s34_derivation"] in S34_STATUSES,
        "A09P2_RECORD_INVALID",
    )
    if record["display_state"] == "REDACTED":
        # Documento não exibível nunca carrega vínculo de evidência literal.
        require(
            a.support.status in {"REDACTED", "NOT_APPLICABLE"}
            and all(r.evidence_id is None for r in a.support.references),
            "A09P2_REDACTION_INVALID",
        )
    if condition == C0:
        require(
            a.origin.modality == "RULE_BASELINE"
            and a.origin.source_sha256 == source["results_sha256"],
            "A09P2_ORIGIN_MISMATCH",
        )
        derived = record["s34_derivation"] == "DERIVED"
        require(derived is (a.routing == "S34_COMPATIBLE"), "A09P2_S34_BINDING_INVALID")
        if derived:
            linked = s34.get(record["s34_record_id"])
            require(
                linked is not None
                and linked["candidate_id"] == record["candidate_id"]
                and linked["assessment_sha256"] == a.s34_assessment_sha256,
                "A09P2_S34_BINDING_INVALID",
            )
        else:
            require(record["s34_record_id"] is None, "A09P2_S34_BINDING_INVALID")
    else:
        require(
            a.origin.modality == "GENERATIVE"
            and a.origin.source_sha256 == source["manifest_sha256"]
            and a.score is None
            and a.routing != "S34_COMPATIBLE"
            and record["s34_record_id"] is None
            and record["s34_derivation"] == "NOT_APPLICABLE_GENERATIVE",
            "A09P2_GENERATIVE_SCORE_FORBIDDEN",
        )


def reopen_derived(output: Path) -> dict[str, Any]:
    """Reabre e valida a saída sem fontes, modelos ou GCP; falha fechada."""
    output = private(output)
    receipt = unseal(output / "receipt.json")
    object_fields(receipt, {"schema", "complete", "manifest_sha256", "files", "operational"})
    require(
        receipt["schema"] == RECEIPT_SCHEMA
        and receipt["complete"] is True
        and {p.name for p in output.iterdir()} == {*FILES, "receipt.json"}
        and receipt["files"] == hashes(output, FILES),
        "A09P2_PACKAGE_INTEGRITY",
    )
    values = {name: unseal(output / name) for name in FILES}
    manifest = values["manifest.json"]
    require(fingerprint(manifest) == receipt["manifest_sha256"], "A09P2_PACKAGE_INTEGRITY")
    require(
        manifest["schema"] == MANIFEST_SCHEMA
        and manifest["derivation"] == DERIVATION
        and manifest["policies"]
        == {
            "a09": {"method": METHOD, "version": VERSION, "schema": SCHEMA},
            "s34": {"method": S34_METHOD, "version": S34_VERSION},
        }
        and software_compatible(receipt["manifest_sha256"], manifest["software"], implementation())
        and manifest["software_sha256"] == fingerprint(manifest["software"])
        and manifest["alert_authorized"] is False
        and manifest["scientific_evaluation"] == "NOT_PERFORMED"
        and manifest["files"]
        == {name: fingerprint(values[name]) for name in FILES if name != "manifest.json"},
        "A09P2_MANIFEST_INVALID",
    )
    s34 = _check_s34(values["s34-assessments.json"])
    records = {c: values[RECORD_FILES[c]] for c in CONDITIONS}
    referenced: list[str] = []
    expected = manifest["sources"]["documents"]
    for condition in CONDITIONS:
        bundle = records[condition]
        object_fields(bundle, {"schema", "condition", "records"})
        rows = bundle["records"]
        require(
            bundle["schema"] == RECORDS_SCHEMA
            and bundle["condition"] == condition
            and len(rows) == expected
            and [r["rank"] for r in rows] == list(range(1, expected + 1))
            and len({r["candidate_id"] for r in rows}) == expected
            and len({r["record_id"] for r in rows}) == expected,
            "A09P2_CARDINALITY_INVALID",
        )
        for record in rows:
            _check_record(condition, record, manifest, s34)
            if record["s34_record_id"] is not None:
                referenced.append(record["s34_record_id"])
    require(sorted(referenced) == sorted(s34), "A09P2_S34_BINDING_INVALID")
    # Mesmos candidatos, na mesma ordem, nas duas condições; sem troca de documentos.
    require(
        [
            (r["candidate_id"], r["document_id"], r["document_version"], r["prepared_sha256"])
            for r in records[C0]["records"]
        ]
        == [
            (r["candidate_id"], r["document_id"], r["document_version"], r["prepared_sha256"])
            for r in records[C1V2]["records"]
        ],
        "A09P2_PAIRING_MISMATCH",
    )
    require(values["index.json"] == _index(records), "A09P2_INDEX_MISMATCH")
    require(
        manifest["counts"] == _counts(values["s34-assessments.json"], records),
        "A09P2_COUNTS_MISMATCH",
    )
    return {"receipt": receipt, **values}


def verify(output: Path, sources: Sources, clock: Callable[[], datetime]) -> dict[str, Any]:
    """Reabre a saída e confere que as fontes canônicas reproduzem o mesmo conteúdo lógico."""
    stored = reopen_derived(output)
    fresh = derive(sources, clock)
    for name, value in fresh.artifacts().items():
        # Forma canônica (JSON) dos dois lados: tuplas em memória equivalem a listas.
        require(fingerprint(stored[name]) == fingerprint(value), "A09P2_DERIVATION_MISMATCH")
    return {
        "verified": True,
        "manifest_sha256": stored["receipt"]["manifest_sha256"],
        "checked_at": fresh.now.isoformat(),
    }


def availability(
    output: Path, sources: Sources, clock: Callable[[], datetime]
) -> dict[str, dict[str, Any]]:
    """Exibição permitida agora, por registro; direitos inativos impedem qualquer resposta.

    A persistência registra o estado no momento da derivação; a apresentação (A09-P3)
    deve usar este estado corrente, nunca o persistido.
    """
    stored = reopen_derived(output)
    origins = reopen_sources(sources, clock)
    manifest = stored["manifest.json"]["sources"]
    require(
        manifest["corpus_sha256"] == origins[C0]["corpus_sha256"]
        and manifest[C0]["results_sha256"] == fingerprint(origins[C0]["results"])
        and manifest[C1V2]["manifest_sha256"] == fingerprint(origins[C1V2]["batch"]["manifest"]),
        "A09P2_SOURCE_MISMATCH",
    )
    current = {
        (C0, row["candidate_id"]): (state, reason)
        for _, row, _, state, reason in origins[C0]["rows"]
    }
    current.update(
        {
            (C1V2, row["candidate_id"]): (state, reason)
            for _, row, _, state, reason, _ in origins[C1V2]["rows"]
        }
    )
    result = {}
    for condition in CONDITIONS:
        for record in stored[RECORD_FILES[condition]]["records"]:
            state, reason = current[(condition, record["candidate_id"])]
            result[record["record_id"]] = {"display_state": state, "display_reason": reason}
    return result

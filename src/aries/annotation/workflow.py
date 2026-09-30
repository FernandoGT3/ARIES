"""Export cego e validação offline; humanos decidem, arquivos anteriores permanecem."""

import json
import os
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any, Mapping, Sequence

from aries.annotation.contracts import (
    Adjudication,
    CandidateManifest,
    ConsensusAdjudication,
    HumanAnnotation,
    identifier,
    positive,
)
from aries.classification.contracts import instant_from_json, object_fields
from aries.contracts import ContractError, _instant
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint


def export_package(
    manifest: CandidateManifest,
    documents: Mapping[str, PreparedDocument],
    *,
    annotator_id: str,
    annotation_round: int,
) -> dict[str, Any]:
    """Allowlist: sem query, motivo amostral, grupos, splits, predição ou outro revisor."""
    manifest.validate(documents)
    identifier(annotator_id)
    if manifest.provenance == "human" and annotator_id not in {"reviewer-A", "reviewer-B"}:
        raise ContractError("annotation: revisor não atribuído ao estudo S15")
    positive(annotation_round)
    items = []
    for item in manifest.examples:
        document = documents[item.prepared.prepared_id]
        allowed = item.governance_status == "redistributable" and (
            item.rights.export_allowed
            if item.rights is not None
            else manifest.provenance == "synthetic"
        )
        items.append(
            {
                "example_id": item.example_id,
                "prepared": asdict(item.prepared),
                "language": item.language,
                "display_mode": "text" if allowed else "reference_only",
                "normalized_title": document.normalized_title if allowed else None,
                "prepared_text": document.prepared_text if allowed else None,
                "attribution": item.attribution if allowed else None,
                "governance_reference": item.governance_reference if allowed else None,
            }
        )
    return {
        "schema_version": "blind-annotation-package-v1",
        "corpus_id": manifest.corpus_id,
        "corpus_version": manifest.corpus_version,
        "manifest_sha256": manifest.manifest_sha256,
        "provenance": manifest.provenance,
        "task_version": manifest.task_version,
        "label_guide_version": manifest.label_guide_version,
        "annotation_protocol_version": manifest.annotation_protocol_version,
        "annotator_id": annotator_id,
        "annotation_round": annotation_round,
        "items": items,
    }


def validate_annotations(
    manifest: CandidateManifest,
    documents: Mapping[str, PreparedDocument],
    annotations: Sequence[HumanAnnotation],
    *,
    reviewers: Sequence[str],
    annotation_round: int,
    require_complete: bool = True,
) -> dict[str, str]:
    """Valida uma rodada explícita. Diagnóstico não calcula agreement nem escolhe label."""
    manifest.validate(documents)
    positive(annotation_round)
    if not reviewers:
        raise ContractError("annotation: revisores esperados obrigatórios")
    for reviewer in reviewers:
        identifier(reviewer)
        if manifest.provenance == "human" and reviewer not in {"reviewer-A", "reviewer-B"}:
            raise ContractError("annotation: revisor não atribuído ao estudo S15")
    if len(set(reviewers)) != len(reviewers):
        raise ContractError("annotation: revisor esperado duplicado")
    expected = {item.example_id: item for item in manifest.examples}
    indexed: dict[tuple[str, str], HumanAnnotation] = {}
    ids = set()
    for annotation in annotations:
        if not isinstance(annotation, HumanAnnotation):
            raise ContractError("annotation: registro inválido")
        item = expected.get(annotation.example_id)
        if (
            item is None
            or annotation.prepared != item.prepared
            or annotation.manifest_sha256 != manifest.manifest_sha256
            or annotation.provenance != manifest.provenance
            or annotation.annotator_id not in reviewers
            or annotation.annotation_round != annotation_round
        ):
            raise ContractError("annotation: referência, procedência ou atribuição divergente")
        if (
            item.governance_status not in {"allowed_internal", "redistributable"}
            or (item.rights is not None and not item.rights.internal_allowed)
            or (manifest.provenance == "human" and item.rights is None)
        ):
            raise ContractError("annotation: permissão de leitura não registrada")
        key = (annotation.example_id, annotation.annotator_id)
        if key in indexed or annotation.annotation_id in ids:
            raise ContractError("annotation: registro/decisão duplicada nesta rodada")
        for span in annotation.evidence:
            span.validate(documents[item.prepared.prepared_id])
        indexed[key] = annotation
        ids.add(annotation.annotation_id)
    report = {}
    for example_id in expected:
        rows = [
            indexed[(example_id, reviewer)]
            for reviewer in reviewers
            if (example_id, reviewer) in indexed
        ]
        if len(rows) != len(reviewers) or any(row.status != "submitted" for row in rows):
            state = "missing_annotation"
        elif any(row.decision == "needs_review" for row in rows):
            state = "needs_review"
        elif len(rows) == 1:
            state = "single_annotation"
        else:
            state = "agreement" if len({row.label for row in rows}) == 1 else "disagreement"
        report[example_id] = state
    if require_complete and "missing_annotation" in report.values():
        raise ContractError("annotation: exemplos ausentes ou rascunhos pendentes")
    return report


def validate_adjudications(
    manifest: CandidateManifest,
    documents: Mapping[str, PreparedDocument],
    annotations: Sequence[HumanAnnotation],
    adjudications: Sequence[Adjudication | ConsensusAdjudication],
    *,
    reviewers: Sequence[str],
    annotation_round: int,
) -> None:
    validate_annotations(
        manifest, documents, annotations, reviewers=reviewers, annotation_round=annotation_round
    )
    expected = {item.example_id: item for item in manifest.examples}
    seen, ids = set(), set()
    for record in adjudications:
        decision = record.adjudication if isinstance(record, ConsensusAdjudication) else record
        if manifest.provenance == "human" and not isinstance(record, ConsensusAdjudication):
            raise ContractError("adjudication: estudo S15 exige consenso de dois revisores")
        if not isinstance(decision, Adjudication):
            raise ContractError("adjudication: registro inválido")
        item = expected.get(decision.example_id)
        if (
            item is None
            or decision.example_id in seen
            or decision.adjudication_id in ids
            or decision.prepared != item.prepared
            or decision.manifest_sha256 != manifest.manifest_sha256
            or decision.provenance != manifest.provenance
        ):
            raise ContractError("adjudication: referência/procedência duplicada ou divergente")
        originals = [row for row in annotations if row.example_id == item.example_id]
        if isinstance(record, ConsensusAdjudication):
            if set(reviewers) != set(record.participant_ids):
                raise ContractError("consensus: atribuição de revisores divergente")
            if record.status == "agreed" and any(
                row.label is None or row.label != decision.label for row in originals
            ):
                raise ContractError("consensus: acordo não corresponde às respostas originais")
        if set(decision.annotation_sha256) != {fingerprint(row.to_mapping()) for row in originals}:
            raise ContractError("adjudication: anotações originais divergentes")
        if any(decision.created_at < row.created_at for row in originals):
            raise ContractError("adjudication: instante anterior às anotações")
        for span in decision.evidence:
            span.validate(documents[item.prepared.prepared_id])
        seen.add(decision.example_id)
        ids.add(decision.adjudication_id)
    if seen != set(expected):
        raise ContractError("adjudication: decisões faltantes")


def freeze_corpus(
    manifest: CandidateManifest,
    documents: Mapping[str, PreparedDocument],
    annotations: Sequence[HumanAnnotation],
    adjudications: Sequence[Adjudication | ConsensusAdjudication],
    *,
    reviewers: Sequence[str],
    annotation_round: int,
    corpus_version: str,
    frozen_at: datetime,
) -> dict[str, Any]:
    """Snapshot auditável, sem promoção a experimento; não cria split ou aprovação."""
    identifier(corpus_version)
    _instant("frozen_at", frozen_at)
    if corpus_version == manifest.corpus_version:
        raise ContractError("freeze: nova versão do corpus obrigatória")
    validate_adjudications(
        manifest,
        documents,
        annotations,
        adjudications,
        reviewers=reviewers,
        annotation_round=annotation_round,
    )
    decisions = [
        row.adjudication if isinstance(row, ConsensusAdjudication) else row for row in adjudications
    ]
    if any(row.decision != "labeled" or row.created_at > frozen_at for row in decisions):
        raise ContractError("freeze: decisão não resolvida ou instante inconsistente")
    payload = {
        "schema_version": "frozen-annotation-corpus-v1",
        "corpus_version": corpus_version,
        "frozen_at": frozen_at.isoformat(),
        "manifest": manifest.to_mapping(),
        "reviewers": list(reviewers),
        "annotation_round": annotation_round,
        "annotations": [row.to_mapping() for row in annotations],
        "adjudications": [row.to_mapping() for row in adjudications],
    }
    return {**payload, "corpus_sha256": fingerprint(payload)}


def validate_frozen_corpus(data: object, documents: Mapping[str, PreparedDocument]) -> None:
    values = object_fields(
        data,
        {
            "schema_version",
            "corpus_version",
            "frozen_at",
            "manifest",
            "reviewers",
            "annotation_round",
            "annotations",
            "adjudications",
            "corpus_sha256",
        },
    )
    checksum = values.pop("corpus_sha256")
    if checksum != fingerprint(values) or values["schema_version"] != "frozen-annotation-corpus-v1":
        raise ContractError("freeze: schema/fingerprint divergente")
    for name in ("reviewers", "annotations", "adjudications"):
        if not isinstance(values[name], list):
            raise ContractError("freeze: lista obrigatória")
    frozen = freeze_corpus(
        CandidateManifest.from_mapping(values["manifest"]),
        documents,
        [HumanAnnotation.from_mapping(row) for row in values["annotations"]],
        [
            ConsensusAdjudication.from_mapping(row)
            if isinstance(row, dict) and row.get("schema_version") == "consensus-adjudication-v1"
            else Adjudication.from_mapping(row)
            for row in values["adjudications"]
        ],
        reviewers=values["reviewers"],
        annotation_round=values["annotation_round"],
        corpus_version=values["corpus_version"],
        frozen_at=instant_from_json(values["frozen_at"]),
    )
    if frozen["corpus_sha256"] != checksum:
        raise ContractError("freeze: conteúdo divergente")


def write_artifact(path: Path, data: object) -> None:
    """Criação exclusiva: nunca sobrescreve versões/anotações, nem segue symlink existente."""
    content = (json.dumps(data, ensure_ascii=True, indent=2, allow_nan=False) + "\n").encode(
        "utf-8"
    )
    if len(content) > 1_048_576:
        raise ContractError("artifact: limite de 1 MiB excedido")
    try:
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(content)
    except OSError as error:
        # Arquivo parcial em falha de disco fica preservado para inspeção, nunca reutilizado.
        raise ContractError("artifact: destino existente ou escrita indisponível") from error

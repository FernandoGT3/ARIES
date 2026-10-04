"""S22: consulta interna privada, sem seleção ou produção de respostas humanas."""

import json
from dataclasses import asdict
from typing import Any

from aries.annotation.audited import AuditedSamplerInput
from aries.annotation.contracts import PROTOCOL_VERSION, identifier
from aries.annotation.review import REVIEWERS
from aries.calibration_selection import verify as verify_selection
from aries.calibration_selection.workflow import verify_permissions
from aries.classification.contracts import GUIDE_VERSION, TASK_VERSION, digest, object_fields
from aries.contracts import ContractError
from aries.historical_pool import ContentPermission, observed_fingerprint
from aries.preprocessing.contracts import fingerprint

PACKAGE_SCHEMA = "calibration-annotation-package-v1"
MAPPING_SCHEMA = "calibration-annotation-mapping-v1"
VERSIONS = {
    "task_version": TASK_VERSION,
    "label_guide_version": GUIDE_VERSION,
    "annotation_protocol_version": PROTOCOL_VERSION,
}
READINESS = {
    "schema_version": "preannotation-readiness-report-v1",
    "status": "PACKAGES_READY_FOR_HUMAN_CHECKPOINT",
    "annotation_packages": "CREATED / VERIFIED LOCALLY",
    "pre_annotation_engineering_readiness": "YES",
    "ready_for_human_annotation": "NO — HUMAN CHECKPOINT REQUIRED",
    "calibration_sample": "CREATED / VERIFIED LOCALLY",
    "selected_count": 60,
    "selected_components": 60,
    "membership_equal": True,
    "label_guide": "READY FOR CALIBRATION / NOT FROZEN",
    "human_annotation": "NOT PERFORMED",
    "agreement": "NOT CALCULATED",
    "scientific_evaluation": "NOT PERFORMED",
    "calibration_corpus_human": "NOT CREATED",
    "gold_splits_freeze": "NOT CREATED",
    "relevance_ci_v1": "DECIDED / PRE-SPECIFIED / NOT APPLIED",
    "p4_01": "PARTIALLY IMPLEMENTED",
    "p5_01": "NOT STARTED",
    "scope": "PRIVATE_BUNDLE_ENGINEERING_ONLY_NO_DELIVERY_OR_HUMAN_USE",
}


class PackagePreparationBlocked(ContractError):
    """Selecionado sem autorização atual: exige tratamento próprio, nunca reposição."""


def require_internal_permissions(selection: dict[str, Any], view: AuditedSamplerInput) -> None:
    audits = {r["prepared"]["prepared_id"]: r for r in view.rows}
    for selected in selection["selected"]:
        row = audits.get(selected["prepared"]["prepared_id"])
        if row is not None:
            permission = ContentPermission.from_mapping(row["permission"])
            if any(
                getattr(permission, field) is not True
                for field in (
                    "internal_storage",
                    "internal_display",
                    "annotation_display",
                )
            ):
                raise PackagePreparationBlocked("packages: permissão interna ausente ou revogada")


def checked_records(
    selection: dict[str, Any],
    view: AuditedSamplerInput,
    design: object,
    plan: object,
    lineage: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Deriva projeção exata das fontes revalidadas, nunca dos hashes do pacote."""
    audits = {r["prepared"]["prepared_id"]: r for r in view.rows}
    require_internal_permissions(selection, view)
    verify_selection(selection, view, design, plan, lineage)
    verify_permissions(selection, view)
    candidates = {c.prepared.prepared_id: c for c in view.candidates}
    items, mappings = [], []
    for selected in selection["selected"]:
        key = selected["prepared"]["prepared_id"]
        candidate = candidates[key]
        document = view.documents[key]
        raw = view.raws[(document.source_document_id, document.source_document_version)]
        audit = audits[key]
        permission = ContentPermission.from_mapping(audit["permission"])
        gate = view.publication_gates[key]
        if (
            (permission.source_id, permission.external_id, permission.observed_sha256)
            != (raw.source_id, raw.external_id, observed_fingerprint(raw))
            or permission.attribution != candidate.attribution
            or not candidate.attribution
            or not candidate.governance_reference
            or not gate.validate(raw, document)
        ):
            raise ContractError("packages: permissão/atribuição/temporalidade divergente")
        identifier(candidate.example_id)
        items.append(
            {
                "example_id": candidate.example_id,
                "prepared": asdict(candidate.prepared),
                "language": document.language,
                "display_mode": "internal_text",
                "normalized_title": document.normalized_title,
                "prepared_text": document.prepared_text,
                "attribution": candidate.attribution,
                "governance_reference": candidate.governance_reference,
            }
        )
        mappings.append(
            {
                "example_id": candidate.example_id,
                "s21_selected_record": selected,
                "permission": permission.to_mapping(),
                "temporal_evidence": json.loads(gate.temporal_json),
                "publication_receipt": json.loads(gate.receipt_json),
                "audit_item_sha256": audit["item_sha256"],
                "reviewer_projection_sha256": fingerprint(items[-1]),
            }
        )
    if len({r["example_id"] for r in items}) != 60:
        raise ContractError("packages: example_id duplicado; não é annotation_id de resposta")
    return items, mappings


def mapping_payload(
    selection: dict[str, Any], records: list[dict[str, Any]], protocol_files: dict[str, str]
) -> dict[str, Any]:
    object_fields(protocol_files, {"task_guide", "annotation_protocol"})
    for checksum in protocol_files.values():
        digest(checksum)
    payload = {
        "schema_version": MAPPING_SCHEMA,
        "selection_manifest_sha256": selection["manifest_sha256"],
        "audited_view_sha256": selection["audited_view_sha256"],
        "source_artifacts": selection["source_artifacts"],
        "lineage": selection["lineage"],
        "identity_version": "existing-candidate-example-id-v1",
        "order_version": "preserve-s21-list-v1",
        "selected_count": 60,
        **VERSIONS,
        "protocol_files": protocol_files,
        "items": records,
    }
    return {**payload, "manifest_sha256": fingerprint(payload)}


def package_payload(
    reviewer: str, items: list[dict[str, Any]], mapping_hash: str
) -> dict[str, Any]:
    if reviewer not in REVIEWERS:
        raise ContractError("packages: revisor não atribuído")
    payload = {
        "schema_version": PACKAGE_SCHEMA,
        "scope": "PRIVATE_INTERNAL_ANNOTATION_ONLY",
        "manifest_sha256": mapping_hash,
        **VERSIONS,
        "annotator_id": reviewer,
        "annotation_round": 1,
        "items": items,
    }
    return {**payload, "package_sha256": fingerprint(payload)}


def build(
    selection: dict[str, Any],
    view: AuditedSamplerInput,
    design: object,
    plan: object,
    lineage: dict[str, Any],
    protocol_files: dict[str, str],
) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    items, records = checked_records(selection, view, design, plan, lineage)
    mapping = mapping_payload(selection, records, protocol_files)
    return mapping, {
        reviewer: package_payload(reviewer, items, mapping["manifest_sha256"])
        for reviewer in REVIEWERS
    }


def verify(
    mapping: object,
    packages: dict[str, Any],
    selection: dict[str, Any],
    view: AuditedSamplerInput,
    design: object,
    plan: object,
    lineage: dict[str, Any],
    protocol_files: dict[str, str],
) -> dict[str, Any]:
    """Não chama build: valida a projeção e o mapping contra evidência reaberta."""
    items, records = checked_records(selection, view, design, plan, lineage)
    expected_mapping = mapping_payload(selection, records, protocol_files)
    object_fields(mapping, set(expected_mapping))
    if fingerprint(mapping) != fingerprint(expected_mapping):
        raise ContractError("packages: mapping/lineage incompleto ou divergente")
    object_fields(packages, set(REVIEWERS))
    hashes = {}
    for reviewer in REVIEWERS:
        expected = package_payload(reviewer, items, expected_mapping["manifest_sha256"])
        # Igualdade canônica inclui tipos, unknown fields e ordem em todas as profundidades.
        object_fields(packages[reviewer], set(expected))
        if fingerprint(packages[reviewer]) != fingerprint(expected):
            raise ContractError("packages: projeção/membership/schema divergente")
        hashes[reviewer] = expected["package_sha256"]
    return {
        **READINESS,
        "s19_verdict": lineage["s19_verdict"],
        "selection_manifest_sha256": selection["manifest_sha256"],
        "mapping_sha256": expected_mapping["manifest_sha256"],
        "package_sha256": hashes,
    }

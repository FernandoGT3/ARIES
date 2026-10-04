"""S23: fatos de engenharia não aprovam checkpoint humano."""

from dataclasses import dataclass
from typing import Any

from aries.annotation.audited import AuditedSamplerInput
from aries.annotation.contracts import identifier
from aries.annotation.review import REVIEWERS
from aries.annotation_packages import VERSIONS, verify
from aries.classification.contracts import digest, instant_from_json, object_fields
from aries.contracts import ContractError, _text
from aries.preprocessing.contracts import fingerprint


class IntegrationError(ContractError):
    """Código público sem IDs, textos ou respostas."""


@dataclass(frozen=True)
class Context:
    selection: dict[str, Any]
    view: AuditedSamplerInput
    design: object
    plan: object
    lineage: dict[str, Any]
    mapping: dict[str, Any]
    packages: dict[str, Any]
    protocol_files: dict[str, str]
    execution_sha256: str
    provenance: str = "human"

    def binding(self) -> dict[str, Any]:
        report = verify(
            self.mapping,
            self.packages,
            self.selection,
            self.view,
            self.design,
            self.plan,
            self.lineage,
            self.protocol_files,
        )
        digest(self.execution_sha256)
        if self.provenance not in {"human", "synthetic"}:
            raise IntegrationError("SCHEMA_VIOLATION")
        return {
            "selection_schema": self.selection["schema_version"],
            "selection_sha256": report["selection_manifest_sha256"],
            "mapping_schema": self.mapping["schema_version"],
            "mapping_sha256": report["mapping_sha256"],
            "package_sha256": report["package_sha256"],
            "s22_execution_sha256": self.execution_sha256,
            "protocol_files": self.protocol_files,
            **VERSIONS,
            "scope": "CALIBRATION_FIRST_INDEPENDENT_ROUND",
            "annotation_round": 1,
            "reviewers": list(REVIEWERS),
            "selected_count": 60,
            "provenance": self.provenance,
        }


def seal(payload: dict[str, Any], field: str) -> dict[str, Any]:
    return {**payload, field: fingerprint(payload)}


def pending(context: Context) -> dict[str, Any]:
    return seal(
        {
            "schema_version": "preannotation-human-checkpoint-v1",
            "binding": context.binding(),
            "status": "PENDING",
            "decision": None,
        },
        "checkpoint_sha256",
    )


def validate_checkpoint(payload: object, context: Context) -> dict[str, Any]:
    data = object_fields(
        payload,
        {
            "schema_version",
            "binding",
            "status",
            "decision",
            "checkpoint_sha256",
        },
    )
    expected = pending(context)
    if data["schema_version"] != expected["schema_version"] or data[
        "checkpoint_sha256"
    ] != fingerprint({k: v for k, v in data.items() if k != "checkpoint_sha256"}):
        raise IntegrationError("CHECKPOINT_INTEGRITY_MISMATCH")
    if fingerprint(data["binding"]) != fingerprint(expected["binding"]):
        raise IntegrationError("BUNDLE_MAPPING_SELECTION_OR_PROTOCOL_MISMATCH")
    if data["status"] == "PENDING":
        if data["decision"] is not None:
            raise IntegrationError("SCHEMA_VIOLATION")
    elif data["status"] in {"APPROVED", "REJECTED"}:
        decision = object_fields(
            data["decision"],
            {
                "status",
                "decided_by",
                "decided_at",
                "rationale",
                "pending_checkpoint_sha256",
            },
        )
        identifier(decision["decided_by"])
        instant_from_json(decision["decided_at"])
        _text("checkpoint rationale", decision["rationale"])
        if (
            decision["status"] != data["status"]
            or decision["pending_checkpoint_sha256"] != expected["checkpoint_sha256"]
        ):
            raise IntegrationError("CHECKPOINT_DECISION_MISMATCH")
    else:
        raise IntegrationError("SCHEMA_VIOLATION")
    return data


def decide(payload: object, decision: object, context: Context) -> dict[str, Any]:
    original = validate_checkpoint(payload, context)
    if original["status"] != "PENDING":
        raise IntegrationError("CHECKPOINT_ALREADY_DECIDED")
    supplied = object_fields(
        decision,
        {
            "status",
            "decided_by",
            "decided_at",
            "rationale",
            "pending_checkpoint_sha256",
        },
    )
    if supplied["status"] not in {"APPROVED", "REJECTED"}:
        raise IntegrationError("SCHEMA_VIOLATION")
    result = seal(
        {
            k: supplied["status"] if k == "status" else supplied if k == "decision" else v
            for k, v in original.items()
            if k != "checkpoint_sha256"
        },
        "checkpoint_sha256",
    )
    validate_checkpoint(result, context)
    return result


def dossier(context: Context) -> dict[str, Any]:
    checkpoint = pending(context)
    return {
        "schema_version": "preannotation-checkpoint-dossier-v1",
        "status": "PREANNOTATION_CHECKPOINT_READY_FOR_HUMAN_REVIEW",
        "checkpoint": checkpoint,
        "human_checkpoint": "PENDING",
        "ready_for_human_annotation": "NO",
        "engineering_readiness": "YES",
        "facts": {
            "s22_verified": True,
            "reviewer_A_count": 60,
            "reviewer_B_count": 60,
            "same_membership_and_order": True,
            "rights_and_lineage_verified": True,
            "mapping_private": True,
            "selection_metadata_not_exposed": True,
            "visible_fields": list(context.packages["reviewer-A"]["items"][0]),
        },
        "human_review_required": [
            "ATTRIBUTION_CONTENT_ORDER_REFERENCES_MAY_REVEAL_EDITORIAL_CONTEXT",
            "NO_ABSOLUTE_BLINDING_GUARANTEE",
            "REVIEWER_INDEPENDENCE_DEPENDS_ON_HUMAN_OPERATION",
            "NO_DELIVERY_OR_REVIEWER_ACL_IMPLEMENTED",
            "EXPLICIT_HUMAN_DECISION_REQUIRED",
        ],
        "human_annotation": "NOT PERFORMED",
        "imported_responses": "NONE",
        "agreement": "NOT CALCULATED",
        "scientific_evaluation": "NOT PERFORMED",
        "label_guide": "READY FOR CALIBRATION / NOT FROZEN",
    }

"""Ponte explícita S22 → HumanAnnotation; não cria identidade ou decisão científica."""

from dataclasses import fields
from typing import Any, Sequence

from aries.annotation.checkpoint import Context, IntegrationError, seal, validate_checkpoint
from aries.annotation.contracts import HumanAnnotation
from aries.annotation.review import REVIEWERS
from aries.classification.contracts import PreparedReference, instant_from_json, object_fields
from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint


def validate_batch(
    payload: object,
    checkpoint: object,
    context: Context,
    *,
    history: Sequence[HumanAnnotation] = (),
    require_complete: bool = True,
) -> tuple[tuple[HumanAnnotation, ...], dict[str, Any]]:
    gate = validate_checkpoint(checkpoint, context)
    if gate["status"] != "APPROVED":
        raise IntegrationError("CHECKPOINT_" + gate["status"])
    batch = object_fields(
        payload,
        {
            "schema_version",
            "checkpoint_sha256",
            "package_sha256",
            "annotator_id",
            "annotation_round",
            "responses",
        },
    )
    if batch["schema_version"] != "s22-response-batch-v1":
        raise IntegrationError("SCHEMA_VIOLATION")
    if batch["checkpoint_sha256"] != gate["checkpoint_sha256"]:
        raise IntegrationError("CHECKPOINT_MISMATCH")
    reviewer = batch["annotator_id"]
    if not isinstance(reviewer, str) or reviewer not in REVIEWERS:
        raise IntegrationError("REVIEWER_MISMATCH")
    if type(batch["annotation_round"]) is not int or batch["annotation_round"] != 1:
        raise IntegrationError("ROUND_MISMATCH")
    if batch["package_sha256"] != context.packages[reviewer]["package_sha256"]:
        raise IntegrationError("PACKAGE_MISMATCH")
    if not isinstance(batch["responses"], list):
        raise IntegrationError("SCHEMA_VIOLATION")
    mapping = {r["example_id"]: r for r in context.mapping["items"]}
    seen: set[str] = set()
    ids = set()
    prior_examples = set()
    for old in history:
        if not isinstance(old, HumanAnnotation):
            raise IntegrationError("INVALID_HISTORY")
        if old.annotation_id in ids:
            raise IntegrationError("DUPLICATE_HISTORY")
        ids.add(old.annotation_id)
        if (
            old.manifest_sha256 == context.mapping["manifest_sha256"]
            and old.annotator_id == reviewer
            and old.annotation_round == batch["annotation_round"]
        ):
            prior_examples.add(old.example_id)
    annotations = []
    for item in batch["responses"]:
        values = object_fields(item, {f.name for f in fields(HumanAnnotation)} - {"prepared"})
        example = values["example_id"]
        if not isinstance(example, str) or example not in mapping:
            raise IntegrationError("UNKNOWN_EXAMPLE")
        if example in seen or example in prior_examples:
            raise IntegrationError("DUPLICATE_EXAMPLE")
        if values["annotator_id"] != reviewer:
            raise IntegrationError("REVIEWER_MISMATCH")
        if type(values["annotation_round"]) is not int or values["annotation_round"] != 1:
            raise IntegrationError("ROUND_MISMATCH")
        if values["manifest_sha256"] != context.mapping["manifest_sha256"]:
            raise IntegrationError("MAPPING_MISMATCH")
        if values["provenance"] != context.provenance:
            raise IntegrationError("PROVENANCE_MISMATCH")
        # Somente a referência técnica é resolvida, nunca annotation_id/label/rationale.
        values["prepared"] = mapping[example]["s21_selected_record"]["prepared"]
        try:
            annotation = HumanAnnotation.from_mapping(values)
        except ContractError as error:
            raise IntegrationError("ANNOTATION_SCHEMA_VIOLATION") from error
        if annotation.annotation_id in ids:
            raise IntegrationError("DUPLICATE_RESPONSE_ID")
        if annotation.created_at < instant_from_json(gate["decision"]["decided_at"]):
            raise IntegrationError("RESPONSE_BEFORE_APPROVAL")
        document = context.view.documents[annotation.prepared.prepared_id]
        PreparedReference.from_mapping(values["prepared"]).validate(document)
        for span in annotation.evidence:
            span.validate(document)
        seen.add(example)
        ids.add(annotation.annotation_id)
        annotations.append(annotation)
    missing = len(set(mapping) - seen)
    if require_complete and missing:
        raise IntegrationError("MISSING_RESPONSES")
    # Canonicaliza pela ordem de apresentação, sem reordenar decisões por label.
    order = {key: i for i, key in enumerate(mapping)}
    annotations.sort(key=lambda a: order[a.example_id])
    return tuple(annotations), {
        "status": "COMPLETE" if not missing else "INCOMPLETE",
        "response_count": len(annotations),
        "missing_count": missing,
        "draft_count": sum(a.status == "draft" for a in annotations),
        "needs_review_count": sum(a.decision == "needs_review" for a in annotations),
        "round_closed": False,
        "agreement": "NOT CALCULATED",
    }


def integrate(
    batch: object,
    checkpoint: object,
    context: Context,
    *,
    history: Sequence[HumanAnnotation] = (),
) -> dict[str, Any]:
    annotations, diagnostic = validate_batch(batch, checkpoint, context, history=history)
    human = [a for a in (*history, *annotations) if a.provenance == "human"]
    return seal(
        {
            "schema_version": "s22-integrated-responses-v1",
            "checkpoint_sha256": validate_checkpoint(checkpoint, context)["checkpoint_sha256"],
            "source_batch_sha256": fingerprint(batch),
            "mapping_sha256": context.mapping["manifest_sha256"],
            "history_sha256": sorted(fingerprint(a.to_mapping()) for a in history),
            "annotations": [a.to_mapping() for a in annotations],
            "diagnostic": diagnostic,
            "observed_human_use": {
                "earliest_created_at": min(a.created_at for a in human).isoformat(),
                "annotation_sha256": sorted(fingerprint(a.to_mapping()) for a in human),
                "scope": "PROVIDED_HISTORY_AND_BATCH_ONLY",
                "semantic_immutability_required": True,
            }
            if human
            else None,
        },
        "integration_sha256",
    )

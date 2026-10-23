"""Explicit S24-to-canonical annotation bridge, gated by a new human decision."""

from base64 import b32encode
from collections.abc import Sequence
from copy import deepcopy
from dataclasses import replace
from typing import Any

from aries.annotation.contracts import CandidateManifest, HumanAnnotation, identifier
from aries.annotation.review import REVIEWERS
from aries.annotation.workflow import validate_annotations
from aries.classification.contracts import instant_from_json, object_fields
from aries.contracts import ContractError, _text
from aries.preprocessing.contracts import fingerprint
from aries.provisional_labeling.contracts import Source
from aries.reviewer_presentation import pending_checkpoint

CONFIRMATIONS = {
    "guide_v1_accepted",
    "reviewers_available",
    "independent_first_pass",
    "common_orientation",
    "institutional_release",
    "private_access_separation",
    "rights_rechecked",
}


def prepare(source: Source) -> tuple[CandidateManifest, dict[str, Any]]:
    source.validate()
    context = source.context
    candidates = {c.prepared.prepared_id: c for c in context.view.candidates}
    selected = context.selection["selected"]
    examples = tuple(
        replace(
            candidates[r["prepared"]["prepared_id"]],
            group_id="g" + b32encode(bytes.fromhex(r["component_sha256"])).decode().rstrip("="),
        )
        for r in selected
    )
    # v1 is a contract container, NOT a claim that the legacy v1 sampler was run.
    manifest = CandidateManifest(
        corpus_id="s45-calibration",
        corpus_version="s45-calibration-candidate-v1",
        provenance=context.provenance,
        examples=examples,
        target_sample_size=60,
        sampling_rationale="Exact S21 marginal selection, linked through S24; no resampling",
        class_balance_strategy="No label quotas; development/calibration, not test",
    )
    manifest.validate(context.view.documents)
    old = pending_checkpoint(source.plan, source.packages, context, source.rejected)
    payload = {
        "schema": "s45-human-calibration-preparation-v1",
        "manifest_sha256": manifest.manifest_sha256,
        "s21_sha256": context.selection["manifest_sha256"],
        "s24_checkpoint_sha256": old["checkpoint_sha256"],
        "presentation_plan_sha256": source.plan["plan_sha256"],
        "package_sha256": {r: source.packages[r]["package_sha256"] for r in REVIEWERS},
        "protocol_files": context.protocol_files,
        "human_status": "AWAITING_HUMAN_CHECKPOINT",
        "required_confirmations": sorted(CONFIRMATIONS),
        "scientific_evaluation": "NOT_PERFORMED",
    }
    return manifest, {**payload, "sha256": fingerprint(payload)}


def authorize(source: Source, supplied: object) -> dict[str, Any]:
    """Validate a supplied human decision; never construct an approval automatically."""
    _, plan = prepare(source)
    decision = object_fields(
        supplied,
        {
            "schema",
            "preparation_sha256",
            "status",
            "decided_by",
            "decided_at",
            "rationale",
            "confirmations",
        },
    )
    if (
        decision["schema"] != "s45-calibration-release-v1"
        or decision["preparation_sha256"] != plan["sha256"]
    ):
        raise ContractError("CALIBRATION_DECISION_BINDING_MISMATCH")
    if decision["status"] != "APPROVED":
        raise ContractError("AWAITING_HUMAN_CHECKPOINT")
    identifier(decision["decided_by"])
    instant_from_json(decision["decided_at"])
    _text("rationale", decision["rationale"])
    flags = object_fields(decision["confirmations"], CONFIRMATIONS)
    if any(v is not True for v in flags.values()):
        raise ContractError("HUMAN_CONFIRMATION_INCOMPLETE")
    return decision


def reviewer_package(source: Source, decision: object, reviewer: str) -> dict[str, Any]:
    authorize(source, decision)
    if reviewer not in REVIEWERS:
        raise ContractError("UNKNOWN_REVIEWER")
    manifest, plan = prepare(source)
    return {
        "schema": "s45-reviewer-delivery-v1",
        "preparation_sha256": plan["sha256"],
        "annotation_manifest_sha256": manifest.manifest_sha256,
        "reviewer": reviewer,
        # No mapping, acquisition strata, other responses or predictions.
        "historical_package": deepcopy(source.packages[reviewer]),
    }


def receive(
    source: Source,
    decision: object,
    reviewer: str,
    responses: Sequence[HumanAnnotation],
    *,
    history: Sequence[HumanAnnotation] = (),
) -> dict[str, str]:
    gate = authorize(source, decision)
    if reviewer not in REVIEWERS:
        raise ContractError("UNKNOWN_REVIEWER")
    manifest, _ = prepare(source)
    old_ids = {a.annotation_id for a in history}
    old_pairs = {
        (a.example_id, a.annotator_id, a.annotation_round)
        for a in history
        if a.manifest_sha256 == manifest.manifest_sha256
    }
    if any(
        a.annotation_id in old_ids
        or (a.example_id, a.annotator_id, a.annotation_round) in old_pairs
        for a in responses
    ):
        raise ContractError("DUPLICATE_RESPONSE_HISTORY")
    if any(a.created_at < instant_from_json(gate["decided_at"]) for a in responses):
        raise ContractError("RESPONSE_BEFORE_APPROVAL")
    return validate_annotations(
        manifest,
        source.context.view.documents,
        responses,
        reviewers=(reviewer,),
        annotation_round=1,
        require_complete=False,
    )

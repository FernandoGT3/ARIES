"""Rodada independente fechada e agreement; nunca gera respostas ou consenso humano."""

from collections import Counter
from datetime import datetime
from fractions import Fraction
from typing import Any, Mapping, Sequence

from aries.annotation.contracts import CandidateManifest, HumanAnnotation
from aries.classification.contracts import digest, instant_from_json, object_fields
from aries.contracts import ContractError, _instant, _text
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint

REVIEWERS = ("reviewer-A", "reviewer-B")


def close_round(
    manifest: CandidateManifest,
    documents: Mapping[str, PreparedDocument],
    annotations: Sequence[HumanAnnotation],
    *,
    annotation_round: int,
    closed_at: datetime,
) -> dict[str, Any]:
    from aries.annotation.workflow import validate_annotations

    _instant("closed_at", closed_at)
    validate_annotations(
        manifest, documents, annotations, reviewers=REVIEWERS, annotation_round=annotation_round
    )
    if any(row.created_at > closed_at for row in annotations):
        raise ContractError("round: fechamento anterior à submissão")
    payload = {
        "schema_version": "closed-independent-round-v1",
        "manifest_sha256": manifest.manifest_sha256,
        "annotation_round": annotation_round,
        "reviewers": list(REVIEWERS),
        "closed_at": closed_at.isoformat(),
        "annotation_sha256": sorted(fingerprint(row.to_mapping()) for row in annotations),
    }
    return {**payload, "closure_sha256": fingerprint(payload)}


def agreement(
    manifest: CandidateManifest,
    documents: Mapping[str, PreparedDocument],
    annotations: Sequence[HumanAnnotation],
    *,
    closure: object,
) -> dict[str, Any]:
    data = object_fields(
        closure,
        {
            "schema_version",
            "manifest_sha256",
            "annotation_round",
            "reviewers",
            "closed_at",
            "annotation_sha256",
            "closure_sha256",
        },
    )
    expected = close_round(
        manifest,
        documents,
        annotations,
        annotation_round=data["annotation_round"],
        closed_at=instant_from_json(data["closed_at"]),
    )
    if data != expected:
        raise ContractError("agreement: rodada não fechada ou respostas alteradas")
    indexed = {(row.example_id, row.annotator_id): row for row in annotations}
    pairs = [
        (indexed[(item.example_id, REVIEWERS[0])], indexed[(item.example_id, REVIEWERS[1])])
        for item in manifest.examples
    ]
    resolved = [(a.label, b.label) for a, b in pairs if a.label is not None and b.label is not None]
    matches = sum(a == b for a, b in resolved)
    raw = Fraction(matches, len(pairs))
    # Kappa binário só nas duplas resolvidas; needs_review não é terceiro label.
    n = len(resolved)
    left, right = Counter(a for a, _ in resolved), Counter(b for _, b in resolved)
    expected_agreement = Fraction(sum(left[key] * right[key] for key in left), n * n) if n else None
    kappa = (
        (Fraction(matches, n) - expected_agreement) / (1 - expected_agreement)
        if expected_agreement is not None and expected_agreement != 1
        else None
    )
    thresholds_met = raw >= Fraction(85, 100) and kappa is not None and kappa >= Fraction(70, 100)
    return {
        "agreement_version": "independent-agreement-v1",
        "manifest_sha256": manifest.manifest_sha256,
        "closure_sha256": data["closure_sha256"],
        "provenance": manifest.provenance,
        "purpose": "engineering_fixture_check"
        if manifest.provenance == "synthetic"
        else "calibration_agreement",
        "pair_count": len(pairs),
        "resolved_pair_count": n,
        "unresolved_pair_count": len(pairs) - n,
        "matching_binary_pair_count": matches,
        "raw_agreement": {"numerator": matches, "denominator": len(pairs), "value": float(raw)},
        "resolved_pair_coverage": {
            "numerator": n,
            "denominator": len(pairs),
            "value": n / len(pairs),
        },
        "cohens_kappa": float(kappa) if kappa is not None else None,
        "kappa_pair_denominator": n,
        "thresholds_met": thresholds_met,
        "calibration_gate": "PASSED"
        if (
            thresholds_met
            and len(pairs) == 60
            and manifest.provenance == "human"
            and manifest.schema_version in {"corpus-manifest-v2", "corpus-manifest-v3"}
            and manifest.corpus_version == "calibration-corpus-v1-candidate"
        )
        else "NOT_APPLICABLE_ENGINEERING"
        if manifest.provenance == "synthetic"
        else "NOT_PASSED",
    }


def protect_used_version(
    annotations: Sequence[HumanAnnotation],
    *,
    field: str,
    previous_version: str,
    proposed_version: str,
    previous_semantic_sha256: str,
    proposed_semantic_sha256: str,
) -> None:
    """Guarda explícita de revisão semântica; editorial usa o mesmo snapshot semântico."""
    if field not in {"label_guide_version", "annotation_protocol_version"}:
        raise ContractError("version: campo inválido")
    for value in (previous_version, proposed_version):
        _text("version", value)
    for value in (previous_semantic_sha256, proposed_semantic_sha256):
        digest(value)
    if (
        previous_version == proposed_version
        and previous_semantic_sha256 != proposed_semantic_sha256
        and any(
            row.provenance == "human" and getattr(row, field) == previous_version
            for row in annotations
        )
    ):
        raise ContractError("version: uso humano exige nova versão para mudança semântica")

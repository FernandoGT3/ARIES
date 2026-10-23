"""Synthetic engineering checks; no human release or judgments are produced."""

import sys
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

import pytest
from test_annotation_packages import context as package_context  # noqa: F401
from test_provisional_labeling import source as study_source  # noqa: F401

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))
from s45.calibration import CONFIRMATIONS, prepare, receive, reviewer_package

from aries.annotation.contracts import HumanAnnotation
from aries.annotation.review import agreement, close_round
from aries.contracts import ContractError


def approval(source):
    _, plan = prepare(source)
    return dict(
        schema="s45-calibration-release-v1",
        preparation_sha256=plan["sha256"],
        status="APPROVED",
        decided_by="synthetic-test",
        decided_at="2026-10-22T00:00:00Z",
        rationale="TEST ONLY",
        confirmations={k: True for k in CONFIRMATIONS},
    )


def test_preparation_does_not_release(request):
    source = request.getfixturevalue("study_source")
    manifest, plan = prepare(source)
    assert len(manifest.examples) == 60
    assert plan["human_status"] == "AWAITING_HUMAN_CHECKPOINT"
    gate = approval(source)
    gate["status"] = "PENDING"
    with pytest.raises(ContractError, match="AWAITING_HUMAN_CHECKPOINT"):
        reviewer_package(source, gate, "reviewer-A")
    gate = approval(source)
    gate["confirmations"]["reviewers_available"] = False
    with pytest.raises(ContractError, match="HUMAN_CONFIRMATION_INCOMPLETE"):
        reviewer_package(source, gate, "reviewer-A")


def test_slot_separation_and_binding(request):
    source = request.getfixturevalue("study_source")
    gate = approval(source)
    a = reviewer_package(source, gate, "reviewer-A")
    b = reviewer_package(source, gate, "reviewer-B")
    assert a["historical_package"] == source.packages["reviewer-A"]
    assert a["historical_package"]["items"] != b["historical_package"]["items"]
    assert "mapping" not in a and "predictions" not in a
    gate["preparation_sha256"] = "0" * 64
    with pytest.raises(ContractError, match="BINDING"):
        reviewer_package(source, gate, "reviewer-A")


def test_canonical_annotations_pending_closure_and_history(request):
    source = request.getfixturevalue("study_source")
    manifest, _ = prepare(source)
    gate = approval(source)
    rows = []
    for reviewer in ("reviewer-A", "reviewer-B"):
        batch = [
            HumanAnnotation(
                annotation_id=f"test-{reviewer}-{i}",
                example_id=e.example_id,
                prepared=e.prepared,
                manifest_sha256=manifest.manifest_sha256,
                annotator_id=reviewer,
                annotation_round=1,
                status="submitted",
                decision="needs_review",
                label=None,
                evidence=(),
                rationale="SYNTHETIC unresolved",
                created_at=datetime(2026, 10, 22, 1, tzinfo=timezone.utc),
                provenance="synthetic",
            )
            for i, e in enumerate(manifest.examples)
        ]
        assert set(receive(source, gate, reviewer, batch).values()) == {"needs_review"}
        with pytest.raises(ContractError, match="DUPLICATE_RESPONSE_HISTORY"):
            receive(source, gate, reviewer, batch, history=batch)
        with pytest.raises(ContractError):
            receive(source, gate, reviewer, [replace(batch[0], manifest_sha256="0" * 64)])
        rows.extend(batch)
    closure = close_round(
        manifest,
        source.context.view.documents,
        rows,
        annotation_round=1,
        closed_at=datetime(2026, 10, 22, 2, tzinfo=timezone.utc),
    )
    report = agreement(manifest, source.context.view.documents, rows, closure=closure)
    assert report["calibration_gate"] == "NOT_APPLICABLE_ENGINEERING"
    assert report["unresolved_pair_count"] == 60
    with pytest.raises(ContractError):
        close_round(
            manifest,
            source.context.view.documents,
            rows[:-1],
            annotation_round=1,
            closed_at=datetime(2026, 10, 22, 2, tzinfo=timezone.utc),
        )

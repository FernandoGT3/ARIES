"""S24 SYNTHETIC / ENGINEERING ONLY; nenhuma anotação ou pessoa simulada como real."""

import copy
from contextlib import ExitStack
from dataclasses import replace
from unittest.mock import patch

import pytest
from test_annotation_packages import PROTOCOL
from test_annotation_packages import context as package_context  # noqa: F401

from aries.annotation.checkpoint import Context, decide, pending, validate_checkpoint
from aries.annotation.response_io import inspect, read_private
from aries.annotation.workflow import write_artifact
from aries.annotation_packages import build as build_s22
from aries.annotation_packages.workflow import Inputs
from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint
from aries.reviewer_presentation import (
    RATIONALE,
    build,
    dossier,
    pending_checkpoint,
    presentation_order,
    verify,
)
from aries.reviewer_presentation.__main__ import main
from aries.reviewer_presentation.workflow import (
    create_bundle,
    load_s23,
    verify_bundle,
    verify_rejection,
    verify_s23_layout,
)


@pytest.fixture
def study(request):
    old = request.getfixturevalue("package_context")
    mapping, packages = build_s22(*old, PROTOCOL)
    context = Context(*old, mapping, packages, PROTOCOL, "e" * 64, "synthetic")
    gate = pending(context)
    rejected = decide(
        gate,
        {
            "status": "REJECTED",
            "decided_by": "synthetic-author",
            "decided_at": "2026-10-04T12:00:00+00:00",
            "rationale": RATIONALE,
            "pending_checkpoint_sha256": gate["checkpoint_sha256"],
        },
        context,
    )
    return context, gate, rejected


def test_order_membership_content_and_independent_oracle(study):
    context, gate, rejected = study
    original = fingerprint([context.mapping, context.packages, context.selection, gate])
    plan, packages = build(context, rejected)
    assert len(packages["reviewer-A"]["items"]) == len(packages["reviewer-B"]["items"]) == 60
    assert plan["ordered_example_ids"]["reviewer-A"] != plan["ordered_example_ids"]["reviewer-B"]
    for reviewer in ("reviewer-A", "reviewer-B"):
        original_items = {r["example_id"]: r for r in context.packages[reviewer]["items"]}
        received = {r["example_id"]: r for r in packages[reviewer]["items"]}
        assert original_items == received
        expected = sorted(
            original_items,
            key=lambda key: (
                fingerprint(
                    [
                        "reviewer-presentation-sha256-v1",
                        "aries-calibration-presentation-v1",
                        reviewer[-1],
                        key,
                    ]
                ),
                key,
            ),
        )
        assert expected == plan["ordered_example_ids"][reviewer]
    with (
        patch("aries.reviewer_presentation.build", side_effect=AssertionError("builder called")),
        patch(
            "aries.reviewer_presentation.presentation_order",
            side_effect=AssertionError("order builder called"),
        ),
    ):
        assert verify(plan, packages, context, rejected)["distinct_orders"]
    assert fingerprint([context.mapping, context.packages, context.selection, gate]) == original
    assert validate_checkpoint(gate, context)["status"] == "PENDING"
    assert validate_checkpoint(rejected, context)["status"] == "REJECTED"


def test_order_input_permutation_and_tie_break(monkeypatch):
    ids = ["synthetic-z", "synthetic-a", "synthetic-m"]
    for slot in ("A", "B"):
        assert presentation_order(ids, slot) == presentation_order(list(reversed(ids)), slot)
    monkeypatch.setattr("aries.reviewer_presentation.fingerprint", lambda _: "0" * 64)
    assert presentation_order(ids, "A") == sorted(ids)


def test_order_does_not_consume_source_stratum_rank_or_text(study):
    context, _, _ = study
    rows = context.mapping["items"]
    before = presentation_order([r["example_id"] for r in rows], "A")
    changed = copy.deepcopy(rows)
    changed.reverse()
    for r in changed:
        r["s21_selected_record"].update(
            source_id="changed", acquisition_stratum="changed", historical_rank_position=999
        )
        r["text"] = "SYNTHETIC changed text"
    assert presentation_order([r["example_id"] for r in changed], "A") == before


def test_identical_orders_fail_no_random_fallback(study, monkeypatch):
    context, _, rejected = study
    monkeypatch.setattr(
        "aries.reviewer_presentation.presentation_order", lambda values, slot: sorted(values)
    )
    with pytest.raises(ContractError, match="IDENTICAL_REVIEWER_ORDERS"):
        build(context, rejected)


@pytest.mark.parametrize(
    "field",
    [
        "stratum",
        "ranking",
        "acquisition_reason",
        "quota",
        "prediction",
        "model_output",
        "label",
        "reviewer_B_response",
        "annotation_id",
    ],
)
def test_surface_leaks_rejected_even_rehashed(study, field):
    context, _, rejected = study
    plan, packages = build(context, rejected)
    packages["reviewer-A"]["items"][0][field] = "FORBIDDEN_SYNTHETIC"
    rehash(plan, packages)
    with pytest.raises(ContractError):
        verify(plan, packages, context, rejected)


def rehash(plan, packages):
    for reviewer, package in packages.items():
        package["package_sha256"] = fingerprint(
            {k: v for k, v in package.items() if k != "package_sha256"}
        )
        plan["package_sha256"][reviewer] = package["package_sha256"]
    plan["plan_sha256"] = fingerprint({k: v for k, v in plan.items() if k != "plan_sha256"})


@pytest.mark.parametrize(
    "kind",
    [
        "missing",
        "duplicate",
        "unknown",
        "text",
        "prepared",
        "attribution",
        "language",
        "display",
        "order",
        "reviewer",
        "swapped",
        "schema",
        "extra",
        "round",
        "guide",
        "package_hash",
        "mapping",
    ],
)
def test_package_corruption(study, kind):
    context, _, rejected = study
    plan, packages = build(context, rejected)
    package = packages["reviewer-A"]
    items = package["items"]
    if kind == "missing":
        items.pop()
    elif kind == "duplicate":
        items[1] = copy.deepcopy(items[0])
    elif kind == "unknown":
        items[0]["example_id"] = "unknown"
    elif kind == "text":
        items[0]["prepared_text"] += " MODIFIED"
    elif kind == "prepared":
        items[0]["prepared"]["prepared_id"] = "unknown"
    elif kind == "attribution":
        items[0]["attribution"] = "different"
    elif kind == "language":
        items[0]["language"] = "pt"
    elif kind == "display":
        items[0]["display_mode"] = "reference_only"
    elif kind == "order":
        items.reverse()
    elif kind == "reviewer":
        package["annotator_id"] = "reviewer-B"
    elif kind == "swapped":
        packages["reviewer-A"], packages["reviewer-B"] = (
            packages["reviewer-B"],
            packages["reviewer-A"],
        )
    elif kind == "schema":
        package["schema_version"] = "calibration-annotation-package-v1"
    elif kind == "extra":
        package["extra"] = True
    elif kind == "round":
        package["annotation_round"] = 2
    elif kind == "guide":
        package["label_guide_version"] = "wrong"
    elif kind == "mapping":
        package["manifest_sha256"] = "a" * 64
    rehash(plan, packages)
    if kind == "package_hash":
        packages["reviewer-A"]["package_sha256"] = "f" * 64
    with pytest.raises(ContractError):
        verify(plan, packages, context, rejected)


@pytest.mark.parametrize(
    "kind",
    [
        "selection",
        "mapping",
        "membership",
        "seed",
        "algorithm",
        "schema",
        "unknown",
        "missing",
        "duplicate",
        "order",
        "identical",
        "hash",
    ],
)
def test_plan_corruption(study, kind):
    context, _, rejected = study
    plan, packages = build(context, rejected)
    fields = {
        "selection": "selection_sha256",
        "mapping": "mapping_sha256",
        "membership": "canonical_s21_membership_sha256",
        "seed": "presentation_seed",
        "algorithm": "presentation_order_version",
        "schema": "schema_version",
        "unknown": "extra",
    }
    if kind in fields:
        plan[fields[kind]] = "wrong"
    elif kind == "missing":
        plan["ordered_example_ids"]["reviewer-A"].pop()
    elif kind == "duplicate":
        plan["ordered_example_ids"]["reviewer-A"][1] = plan["ordered_example_ids"]["reviewer-A"][0]
    elif kind == "order":
        plan["ordered_example_ids"]["reviewer-A"].reverse()
        packages["reviewer-A"]["items"].reverse()
    elif kind == "identical":
        plan["ordered_example_ids"]["reviewer-B"] = plan["ordered_example_ids"]["reviewer-A"][:]
        packages["reviewer-B"]["items"] = copy.deepcopy(packages["reviewer-A"]["items"])
    rehash(plan, packages)
    if kind == "hash":
        plan["plan_sha256"] = "0" * 64
    with pytest.raises(ContractError):
        verify(plan, packages, context, rejected)


def test_rejection_and_human_gate_remain_separate(study, tmp_path):
    context, gate, rejected = study
    old = tmp_path / "pending.json"
    new = tmp_path / "rejected.json"
    write_artifact(old, gate)
    before = old.read_bytes()
    write_artifact(new, rejected)
    assert verify_rejection(new, context) == rejected
    assert old.read_bytes() == before
    with pytest.raises(ContractError):
        build(context, gate)
    plan, packages = build(context, rejected)
    next_gate = pending_checkpoint(plan, packages, context, rejected)
    assert next_gate["status"] == "PENDING" and next_gate["decision"] is None
    assert next_gate["schema_version"] == "preannotation-human-checkpoint-v2"
    assert (
        dossier(plan, packages, context, rejected)["human_governance"]["status"]
        == "PENDING HUMAN CONFIRMATION"
    )
    with pytest.raises(ContractError):
        validate_checkpoint(next_gate, context)


def test_disk_replay_no_science_or_responses(study, tmp_path):
    context, _, rejected = study

    def forbidden(*a, **k):
        raise AssertionError("FORBIDDEN_S24_OPERATION")

    targets = [
        "aries.calibration_selection.select",
        "aries.calibration_selection.choose",
        "aries.calibration_selection.selector.choose",
        "aries.historical_acquisition.acquire",
        "aries.classification.baseline.RuleBaselineClassifier.classify",
        "aries.classification.evaluation.evaluate",
        "aries.annotation.review.agreement",
        "aries.annotation.review.close_round",
        "aries.annotation.responses.integrate",
        "aries.annotation.response_io.import_batch",
        "aries.annotation.contracts.HumanAnnotation.from_mapping",
        "aries.annotation.workflow.freeze_corpus",
        "socket.socket.connect",
        "socket.getaddrinfo",
    ]
    with ExitStack() as stack:
        for target in targets:
            stack.enter_context(patch(target, forbidden))
        first, second = tmp_path / "one", tmp_path / "two"
        a = create_bundle(first, context, rejected, confirm_preparation=True)
        b = create_bundle(second, context, rejected, confirm_preparation=True)
        assert (
            a
            == b
            == verify_bundle(first, context, rejected)
            == verify_bundle(second, context, rejected)
        )
    for path in first.iterdir():
        assert path.stat().st_mode & 0o777 == 0o600
        if path.name != "execution.json":
            assert path.read_bytes() == (second / path.name).read_bytes()
    assert (first / "execution.json").read_bytes() != (second / "execution.json").read_bytes()
    assert first.stat().st_mode & 0o777 == 0o700
    assert len(list(first.iterdir())) == 8
    assert not any("response" in p.name for p in first.iterdir())


@pytest.mark.parametrize(
    "kind",
    [
        "symlink",
        "parent_symlink",
        "existing",
        "mode_dir",
        "mode_file",
        "extra",
        "partial",
        "autoapproved",
        "receipt",
        "software",
    ],
)
def test_private_io_failures(study, tmp_path, kind):
    context, _, rejected = study
    out = tmp_path / "bundle"
    if kind == "symlink":
        out.symlink_to(tmp_path / "absent")
        with pytest.raises(ContractError):
            create_bundle(out, context, rejected, confirm_preparation=True)
        return
    if kind == "parent_symlink":
        link = tmp_path / "link"
        link.symlink_to(tmp_path, target_is_directory=True)
        with pytest.raises(ContractError):
            create_bundle(link / "out", context, rejected, confirm_preparation=True)
        return
    create_bundle(out, context, rejected, confirm_preparation=True)
    if kind == "existing":
        with pytest.raises(ContractError):
            create_bundle(out, context, rejected, confirm_preparation=True)
        return
    if kind == "mode_dir":
        out.chmod(0o755)
    elif kind == "mode_file":
        (out / "reviewer-A.json").chmod(0o644)
    elif kind == "extra":
        write_artifact(out / "extra.json", {})
    elif kind == "partial":
        (out / "reviewer-B.json").unlink()
    elif kind == "autoapproved":
        gate = read_private(out / "checkpoint.json")
        gate.update(status="APPROVED", decision={})
        (out / "checkpoint.json").write_text(__import__("json").dumps(gate))
    else:
        (out / ("execution.json" if kind == "receipt" else "software.json")).write_text("{}")
    with pytest.raises((ContractError, KeyError)):
        verify_bundle(out, context, rejected)


def test_historical_s23_readable_without_overwriting(study, tmp_path, monkeypatch):
    context, _, _ = study
    old = tmp_path / "s23"
    inspect(old, context)
    before = {p.name: p.read_bytes() for p in old.iterdir()}
    monkeypatch.setattr("aries.reviewer_presentation.workflow.load_context", lambda *a: context)
    inputs = Inputs(tmp_path, (), tmp_path, tmp_path, tmp_path)
    assert load_s23(tmp_path, inputs, old) == context
    assert before == {p.name: p.read_bytes() for p in old.iterdir()}
    (old / "checkpoint.json").write_text("{}")
    with pytest.raises(ContractError):
        verify_s23_layout(old)


def test_source_rights_corruption_not_accepted(study):
    context, _, rejected = study
    mapping = copy.deepcopy(context.mapping)
    mapping["items"][0]["permission"]["annotation_display"] = False
    with pytest.raises(ContractError):
        build(replace(context, mapping=mapping), rejected)


def test_cli_optin_and_sanitized_failure(tmp_path, capsys):
    args = []
    for option in (
        "base",
        "run",
        "capacity-proof",
        "selection",
        "packages",
        "s23",
        "rejection",
        "audits",
        "output",
    ):
        args += ["--" + option, str(tmp_path)]
    with pytest.raises(SystemExit):
        main(["prepare", *args])
    assert main(["verify", *args]) == 1
    output = capsys.readouterr().err
    assert "PRESENTATION_INCOMPLETE" in output
    assert str(tmp_path) not in output


def test_disk_verifier_independent_and_rehashed_autoapproval_rejected(study, tmp_path, monkeypatch):
    import json
    from hashlib import sha256

    context, _, rejected = study
    out = tmp_path / "bundle"
    create_bundle(out, context, rejected, confirm_preparation=True)

    def forbidden(*a, **k):
        raise AssertionError("BUILDER_CALLED")

    monkeypatch.setattr("aries.reviewer_presentation.workflow.build", forbidden)
    monkeypatch.setattr("aries.reviewer_presentation.build", forbidden)
    monkeypatch.setattr("aries.reviewer_presentation.presentation_order", forbidden)
    assert verify_bundle(out, context, rejected)["distinct_orders"]
    path = out / "checkpoint.json"
    gate = read_private(path)
    gate.update(status="APPROVED", decision={})
    gate["checkpoint_sha256"] = fingerprint(
        {k: v for k, v in gate.items() if k != "checkpoint_sha256"}
    )
    path.write_text(json.dumps(gate))
    receipt = read_private(out / "execution.json")
    receipt["artifacts"]["checkpoint.json"] = sha256(path.read_bytes()).hexdigest()
    receipt["execution_sha256"] = fingerprint(
        {k: v for k, v in receipt.items() if k != "execution_sha256"}
    )
    (out / "execution.json").write_text(json.dumps(receipt))
    with pytest.raises(ContractError, match="GOVERNANCE_OR_READINESS"):
        verify_bundle(out, context, rejected)


def test_unapproved_generation_optin_and_bad_predecessor(study, tmp_path):
    context, _, rejected = study
    with pytest.raises(ContractError, match="EXPLICIT_PRIVATE_PREPARATION"):
        create_bundle(tmp_path / "absent", context, rejected)
    assert not (tmp_path / "absent").exists()
    modified = copy.deepcopy(rejected)
    modified["decision"]["rationale"] = "different reason"
    modified["checkpoint_sha256"] = fingerprint(
        {k: v for k, v in modified.items() if k != "checkpoint_sha256"}
    )
    with pytest.raises(ContractError, match="S23_RELEASE_REJECTION_REQUIRED"):
        build(context, modified)

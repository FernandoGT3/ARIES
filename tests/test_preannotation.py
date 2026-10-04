"""S23 SYNTHETIC / ENGINEERING ONLY. Aprovações/respostas abaixo são fixtures."""

import copy
import json
from contextlib import ExitStack
from dataclasses import replace
from unittest.mock import patch

import pytest
from test_annotation_packages import PROTOCOL
from test_annotation_packages import context as package_context  # noqa: F401

from aries.annotation.checkpoint import (
    Context,
    IntegrationError,
    decide,
    dossier,
    pending,
    validate_checkpoint,
)
from aries.annotation.contracts import HumanAnnotation
from aries.annotation.response_cli import main
from aries.annotation.response_io import (
    import_batch,
    inspect,
    read_private,
    verify_import,
    verify_inspection,
)
from aries.annotation.responses import integrate, validate_batch
from aries.annotation.workflow import write_artifact
from aries.annotation_packages import VERSIONS, build
from aries.classification.corpus import read_json
from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint


@pytest.fixture
def study(request):
    context = request.getfixturevalue("package_context")
    mapping, packages = build(*context, PROTOCOL)
    return Context(*context, mapping, packages, PROTOCOL, "e" * 64, "synthetic")


def approved(study, status="APPROVED"):
    checkpoint = pending(study)
    return decide(
        checkpoint,
        {
            "status": status,
            "decided_by": "synthetic-coordinator",
            "decided_at": "2026-10-03T00:00:00+00:00",
            "rationale": "SYNTHETIC / ENGINEERING ONLY",
            "pending_checkpoint_sha256": checkpoint["checkpoint_sha256"],
        },
        study,
    )


def batch(study, checkpoint, reviewer="reviewer-A"):
    responses = []
    for i, item in enumerate(study.packages[reviewer]["items"]):
        responses.append(
            {
                "schema_version": "human-annotation-v1",
                "annotation_id": f"synthetic-{reviewer}-{i}",
                "example_id": item["example_id"],
                "manifest_sha256": study.mapping["manifest_sha256"],
                "annotator_id": reviewer,
                "annotation_round": 1,
                "status": "submitted",
                "decision": "labeled",
                "label": "relevant",
                "evidence": [{"field": "prepared_text", "start": 0, "end": 1}],
                "rationale": "SYNTHETIC / ENGINEERING ONLY",
                "created_at": "2026-10-03T01:00:00+00:00",
                "provenance": study.provenance,
                **VERSIONS,
            }
        )
    return {
        "schema_version": "s22-response-batch-v1",
        "checkpoint_sha256": checkpoint["checkpoint_sha256"],
        "package_sha256": study.packages[reviewer]["package_sha256"],
        "annotator_id": reviewer,
        "annotation_round": 1,
        "responses": responses,
    }


@pytest.mark.parametrize("state", ["PENDING", "REJECTED"])
def test_gate_blocks_even_valid_batch(study, state):
    gate = pending(study) if state == "PENDING" else approved(study, state)
    with pytest.raises(IntegrationError, match="CHECKPOINT_" + state):
        integrate(batch(study, gate), gate, study)


def test_pending_dossier_never_approves_or_creates_response(study):
    result = dossier(study)
    assert result["human_checkpoint"] == "PENDING"
    assert result["ready_for_human_annotation"] == "NO"
    assert result["imported_responses"] == "NONE"
    assert "responses" not in result
    assert dossier(study) == result
    assert validate_checkpoint(result["checkpoint"], study)["decision"] is None
    changed = copy.deepcopy(result["checkpoint"])
    changed["status"] = "APPROVED"
    with pytest.raises(ContractError):
        validate_checkpoint(changed, study)
    changed["checkpoint_sha256"] = fingerprint(
        {k: v for k, v in changed.items() if k != "checkpoint_sha256"}
    )
    with pytest.raises(ContractError):
        validate_checkpoint(changed, study)


def test_approved_uses_existing_humanannotation_exactly(study):
    gate = approved(study)
    original = batch(study, gate)
    annotations, report = validate_batch(original, gate, study)
    assert len(annotations) == 60 and report["missing_count"] == 0
    assert all(isinstance(a, HumanAnnotation) for a in annotations)
    for response, annotation, linked in zip(
        original["responses"], annotations, study.mapping["items"], strict=True
    ):
        payload = annotation.to_mapping()
        prepared = payload.pop("prepared")
        assert fingerprint(payload) == fingerprint(response)
        assert prepared == linked["s21_selected_record"]["prepared"]
    assert integrate(original, gate, study)["observed_human_use"] is None
    assert original == batch(study, gate)


@pytest.mark.parametrize(
    "target",
    [
        "selection_sha256",
        "mapping_sha256",
        "package_sha256",
        "task_version",
        "label_guide_version",
        "annotation_protocol_version",
        "annotation_round",
        "protocol_files",
    ],
)
def test_changed_checkpoint_binding_even_rehashed_fails(study, target):
    gate = approved(study)
    gate["binding"][target] = "changed"
    gate["checkpoint_sha256"] = fingerprint(
        {k: v for k, v in gate.items() if k != "checkpoint_sha256"}
    )
    with pytest.raises(IntegrationError, match="MISMATCH"):
        validate_checkpoint(gate, study)


@pytest.mark.parametrize(
    "field,value",
    [
        ("annotator_id", "reviewer-X"),
        ("annotation_round", 2),
        ("annotation_round", True),
        ("package_sha256", "a" * 64),
        ("checkpoint_sha256", "a" * 64),
        ("schema_version", "unknown"),
        ("extra", True),
    ],
)
def test_bad_batch_header(study, field, value):
    gate = approved(study)
    source = batch(study, gate)
    source[field] = value
    with pytest.raises(ContractError):
        validate_batch(source, gate, study)


@pytest.mark.parametrize(
    "field,value",
    [
        ("example_id", "unknown"),
        ("annotation_id", "email@example.org"),
        ("annotator_id", "reviewer-B"),
        ("annotation_round", 2),
        ("manifest_sha256", "a" * 64),
        ("label", "made-up"),
        ("label", None),
        ("rationale", False),
        ("evidence", [{"field": "prepared_text", "start": 0, "end": 999999}]),
        ("label_guide_version", "wrong"),
        ("annotation_protocol_version", "wrong"),
        ("task_version", "wrong"),
        ("status", "accepted"),
        ("decision", "needs_expert_adjudication"),
        ("unknown", "value"),
        ("prepared", {}),
        ("provenance", "human"),
        ("created_at", "2026-10-02T00:00:00+00:00"),
    ],
)
def test_bad_response_fields(study, field, value):
    gate = approved(study)
    source = batch(study, gate)
    source["responses"][0][field] = value
    with pytest.raises(ContractError):
        validate_batch(source, gate, study)


@pytest.mark.parametrize(
    "kind", ["missing", "duplicate_example", "duplicate_id", "extra", "missing_id", "unknown_field"]
)
def test_missing_duplicates_extras_and_required_fields(study, kind):
    gate = approved(study)
    source = batch(study, gate)
    if kind == "missing":
        source["responses"].pop()
    elif kind == "duplicate_example":
        source["responses"][1]["example_id"] = source["responses"][0]["example_id"]
    elif kind == "duplicate_id":
        source["responses"][1]["annotation_id"] = source["responses"][0]["annotation_id"]
    elif kind == "extra":
        source["responses"].append(copy.deepcopy(source["responses"][0]))
    elif kind == "missing_id":
        del source["responses"][0]["annotation_id"]
    else:
        source["responses"][0]["extra"] = None
    with pytest.raises(ContractError):
        validate_batch(source, gate, study)
    if kind == "missing":
        rows, report = validate_batch(source, gate, study, require_complete=False)
        assert len(rows) == 59 and report["missing_count"] == 1 and report["status"] == "INCOMPLETE"


def test_independent_reviewers_and_explicit_history(study):
    gate = approved(study)
    a = batch(study, gate)
    b = batch(study, gate, "reviewer-B")
    first, _ = validate_batch(a, gate, study)
    second, _ = validate_batch(b, gate, study, history=first)
    assert len(second) == 60
    b["responses"][0]["annotation_id"] = first[0].annotation_id
    with pytest.raises(IntegrationError, match="DUPLICATE_RESPONSE_ID"):
        validate_batch(b, gate, study, history=first)
    with pytest.raises(IntegrationError, match="DUPLICATE_EXAMPLE"):
        validate_batch(a, gate, study, history=first)
    a["annotator_id"] = "reviewer-B"
    a["package_sha256"] = study.packages["reviewer-B"]["package_sha256"]
    with pytest.raises(IntegrationError, match="REVIEWER_MISMATCH"):
        validate_batch(a, gate, study)


def test_draft_needs_review_human_use_semantics_engineering_fixture(study):
    # Campos provenance=human exercitam o contrato em dados sintéticos, não pessoas reais.
    human = replace(study, provenance="human")
    gate = approved(human)
    source = batch(human, gate)
    source["responses"][0].update(
        status="draft",
        decision="needs_review",
        label=None,
        evidence=[],
        rationale="SYNTHETIC uncertain",
    )
    result = integrate(source, gate, human)
    assert result["observed_human_use"]["semantic_immutability_required"]
    assert result["diagnostic"]["draft_count"] == 1 and not result["diagnostic"]["round_closed"]
    assert result["annotations"][0]["status"] == "draft"
    source["responses"][0]["rationale"] = None
    with pytest.raises(ContractError):
        integrate(source, gate, human)


def test_disk_readonly_sources_replay_no_science(study, tmp_path):
    gate = approved(study)
    source = batch(study, gate)
    original = fingerprint([study.selection, study.mapping, study.packages, source, gate])

    def forbidden(*a, **k):
        raise AssertionError("Forbidden operation")

    with ExitStack() as stack:
        for target in [
            "aries.calibration_selection.select",
            "aries.calibration_selection.choose",
            "aries.calibration_selection.selector.choose",
            "aries.historical_acquisition.acquire",
            "aries.annotation.review.agreement",
            "aries.annotation.review.close_round",
            "aries.annotation.workflow.freeze_corpus",
            "aries.annotation.workflow.validate_annotations",
            "aries.classification.evaluation.evaluate",
            "aries.classification.baseline.RuleBaselineClassifier.classify",
            "socket.socket.connect",
            "socket.getaddrinfo",
        ]:
            stack.enter_context(patch(target, forbidden))
        first = tmp_path / "one"
        second = tmp_path / "two"
        assert import_batch(
            first, source, gate, study, history=(), confirm_import=True
        ) == import_batch(second, source, gate, study, history=(), confirm_import=True)
        assert verify_import(first, study)["response_count"] == 60
        assert (first / "integrated.json").read_bytes() == (second / "integrated.json").read_bytes()
        assert first.stat().st_mode & 0o777 == 0o700
        assert all(p.stat().st_mode & 0o777 == 0o600 for p in first.iterdir())
    assert fingerprint([study.selection, study.mapping, study.packages, source, gate]) == original


def test_pending_inspection_disk_and_no_auto_created_annotations(study, tmp_path):
    folder = tmp_path / "dossier"
    result = inspect(folder, study)
    assert result["human_checkpoint"] == "PENDING"
    assert set(p.name for p in folder.iterdir()) == {
        "checkpoint.json",
        "dossier.json",
        "execution.json",
        "software.json",
    }
    assert verify_inspection(folder, study) == result
    assert read_private(folder / "checkpoint.json") == pending(study)


@pytest.mark.parametrize(
    "name",
    ["integrated.json", "checkpoint.json", "source-batch.json", "software.json", "execution.json"],
)
def test_corrupted_import_fails(study, tmp_path, name):
    gate = approved(study)
    folder = tmp_path / "output"
    import_batch(folder, batch(study, gate), gate, study, history=(), confirm_import=True)
    (folder / name).write_text("{}")
    with pytest.raises((ContractError, KeyError)):
        verify_import(folder, study)


def test_exclusive_private_symlinks_and_optin(study, tmp_path):
    gate = approved(study)
    source = batch(study, gate)
    folder = tmp_path / "output"
    with pytest.raises(IntegrationError):
        import_batch(folder, source, gate, study)
    assert not folder.exists()
    inspect(folder, study)
    with pytest.raises(FileExistsError):
        inspect(folder, study)
    link = tmp_path / "link"
    link.symlink_to(folder, target_is_directory=True)
    with pytest.raises(ContractError):
        inspect(link, study)
    (folder / "checkpoint.json").chmod(0o644)
    with pytest.raises(IntegrationError):
        verify_inspection(folder, study)


def test_corrupt_source_and_protocol_are_not_autoapproved(study):
    mapping = copy.deepcopy(study.mapping)
    mapping["items"][0]["permission"]["annotation_display"] = False
    with pytest.raises(ContractError):
        pending(replace(study, mapping=mapping))
    with pytest.raises(ContractError):
        pending(replace(study, protocol_files={**PROTOCOL, "task_guide": "f" * 64}))


def test_cli_pending_blocks_import_even_optin(study, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr("aries.annotation.response_cli.load_context", lambda *a: study)
    gate = pending(study)
    write_artifact(tmp_path / "gate.json", gate)
    write_artifact(tmp_path / "batch.json", batch(study, gate))
    args = [
        "--base",
        str(tmp_path),
        "--run",
        str(tmp_path),
        "--capacity-proof",
        str(tmp_path),
        "--selection",
        str(tmp_path),
        "--packages",
        str(tmp_path),
        "--output",
        str(tmp_path / "result"),
        "--audits",
        str(tmp_path),
        "--checkpoint",
        str(tmp_path / "gate.json"),
        "--batch",
        str(tmp_path / "batch.json"),
    ]
    assert main(["import-response-batch", *args, "--confirm-import", "--history"]) == 1
    assert "CHECKPOINT_PENDING" in capsys.readouterr().err
    assert not (tmp_path / "result").exists()
    with pytest.raises(SystemExit):
        main(["decide", *args])


def test_import_reopens_existing_humanannotation_without_candidate_manifest(study, tmp_path):
    gate = approved(study)
    folder = tmp_path / "output"
    import_batch(folder, batch(study, gate), gate, study, history=(), confirm_import=True)
    payload = read_json(folder / "integrated.json")
    assert all(HumanAnnotation.from_mapping(item) for item in payload["annotations"])
    assert "corpus-manifest" not in json.dumps(payload)


def test_explicit_history_and_reopen_both_reviewers(study, tmp_path):
    from aries.annotation.response_io import load_history

    gate = approved(study)
    a, b = tmp_path / "a", tmp_path / "b"
    with pytest.raises(IntegrationError, match="EXPLICIT_HISTORY_REQUIRED"):
        import_batch(a, batch(study, gate), gate, study, confirm_import=True)
    import_batch(a, batch(study, gate), gate, study, history=(), confirm_import=True)
    history = load_history([a], study)
    import_batch(
        b, batch(study, gate, "reviewer-B"), gate, study, history=history, confirm_import=True
    )
    assert len(load_history([a, b], study)) == 120
    with pytest.raises(ContractError):
        load_history([a, a], study)
    with pytest.raises(ContractError):
        load_history([b], study)


@pytest.mark.parametrize("name", ["", "../src/x.py", "/tmp/x.py", "src/x.txt", "config/x.json"])
def test_historical_loader_rejects_bad_source_paths_or_bytes(study, tmp_path, name):
    from aries.annotation.response_io import load_context
    from aries.annotation_packages.workflow import Inputs

    root = tmp_path / "bundle"
    root.mkdir(mode=0o700)
    write_artifact(root / "mapping.json", study.mapping)
    files = {name: "0" * 64}
    write_artifact(root / "software.json", {"files": files, "tree_sha256": fingerprint(files)})
    inputs = Inputs(root, (root,), root, root, root)
    with pytest.raises((IntegrationError, OSError)):
        load_context(root, inputs)


def test_reversed_response_order_keeps_annotations_and_input_immutable(study):
    gate = approved(study)
    source = batch(study, gate)
    reversed_source = copy.deepcopy(source)
    reversed_source["responses"].reverse()
    result = integrate(source, gate, study)
    reversed_result = integrate(reversed_source, gate, study)
    assert result["annotations"] == reversed_result["annotations"]
    assert result["source_batch_sha256"] != reversed_result["source_batch_sha256"]
    assert source == batch(study, gate)


def test_incomplete_cli_report_never_exposes_response_fields(study, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr("aries.annotation.response_cli.load_context", lambda *a: study)
    gate = approved(study)
    source = batch(study, gate)
    source["responses"].pop()
    write_artifact(tmp_path / "gate.json", gate)
    write_artifact(tmp_path / "batch.json", source)
    args = [
        "verify-response",
        "--base",
        str(tmp_path),
        "--run",
        str(tmp_path),
        "--capacity-proof",
        str(tmp_path),
        "--selection",
        str(tmp_path),
        "--packages",
        str(tmp_path),
        "--output",
        str(tmp_path / "unused"),
        "--audits",
        str(tmp_path),
        "--checkpoint",
        str(tmp_path / "gate.json"),
        "--batch",
        str(tmp_path / "batch.json"),
        "--history",
    ]
    assert main(args) == 1
    output = capsys.readouterr().out
    assert json.loads(output)["missing_count"] == 1
    for response in source["responses"]:
        assert response["example_id"] not in output
        assert response["annotation_id"] not in output
        assert response["rationale"] not in output
    assert not (tmp_path / "unused").exists()

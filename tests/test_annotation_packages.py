"""S22 SYNTHETIC / ENGINEERING ONLY. Nenhum texto ou ID da seleção real."""

import copy
import json
from dataclasses import replace
from unittest.mock import patch

import pytest
from test_calibration_selection import DESIGN, LINEAGE, PLAN, specimen

from aries.annotation.contracts import CandidateManifest
from aries.annotation.workflow import export_package
from aries.annotation_packages import build, verify
from aries.annotation_packages.__main__ import main
from aries.annotation_packages.workflow import (
    Inputs,
    create_bundle,
    historical_verify,
    verify_bundle,
)
from aries.calibration_selection import select
from aries.classification.corpus import read_json
from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint

PROTOCOL = {"task_guide": "a" * 64, "annotation_protocol": "b" * 64}


@pytest.fixture
def context():
    view = specimen()
    candidates, rows = [], []
    for c, row in zip(view.candidates, view.rows, strict=True):
        row = copy.deepcopy(row)
        row["permission"]["attribution"] = "SYNTHETIC / ENGINEERING ONLY"
        candidates.append(
            replace(
                c,
                attribution=row["permission"]["attribution"],
                rights=replace(c.rights, may_redistribute=False),
                governance_status="allowed_internal",
            )
        )
        rows.append(row)
    view = replace(view, candidates=tuple(candidates), rows=tuple(rows))
    # Setup histórico sintético; as operações S22 abaixo nunca executam seleção.
    selection, _ = select(view, DESIGN, PLAN, LINEAGE, confirm_human_checkpoint=True)
    return selection, view, DESIGN, PLAN, LINEAGE


def test_sixty_same_membership_order_identity_projection_and_legacy(context):
    selection, view, *rest = context
    mapping, packages = build(*context, PROTOCOL)
    report = verify(mapping, packages, *context, PROTOCOL)
    assert report["selected_count"] == report["selected_components"] == 60
    a, b = packages["reviewer-A"], packages["reviewer-B"]
    assert a["items"] == b["items"]
    assert len({x["example_id"] for x in a["items"]}) == 60
    assert [x["prepared"] for x in a["items"]] == [x["prepared"] for x in selection["selected"]]
    assert all("annotation_id" not in x for x in a["items"])
    assert report["ready_for_human_annotation"].startswith("NO")
    assert report["label_guide"].endswith("NOT FROZEN")
    # Mesmo snapshot: o exportador legado continua reference_only sem redistribuição.
    manifest = CandidateManifest(
        corpus_id="synthetic",
        corpus_version="synthetic-v1",
        provenance="synthetic",
        examples=view.candidates,
    )
    assert CandidateManifest.from_mapping(manifest.to_mapping()) == manifest
    legacy = export_package(manifest, view.documents, annotator_id="reviewer-A", annotation_round=1)
    assert all(i["prepared_text"] is None for i in legacy["items"])
    assert all(i["prepared_text"] for i in a["items"])
    assert a["package_sha256"] != b["package_sha256"]


@pytest.mark.parametrize(
    "field",
    [
        "acquisition_stratum",
        "historical_rank_key",
        "historical_rank_position",
        "prediction",
        "label",
        "annotation_id",
        "score",
        "quota",
        "consensus",
        "reviewer_B_status",
        "unknown",
    ],
)
def test_reviewer_leak_or_unknown_rejected_even_rehashed(context, field):
    mapping, packages = build(*context, PROTOCOL)
    package = packages["reviewer-A"]
    package["items"][0][field] = "FORBIDDEN_TECHNICAL_VALUE"
    package["package_sha256"] = fingerprint(
        {k: v for k, v in package.items() if k != "package_sha256"}
    )
    with pytest.raises(ContractError):
        verify(mapping, packages, *context, PROTOCOL)


@pytest.mark.parametrize(
    "change", ["duplicate", "missing", "order", "wrong_id", "text", "version", "mapping", "B"]
)
def test_bundle_semantic_corruption(context, change):
    mapping, packages = copy.deepcopy(build(*context, PROTOCOL))
    items = packages["reviewer-A"]["items"]
    if change == "duplicate":
        items[1] = copy.deepcopy(items[0])
    elif change == "missing":
        items.pop()
    elif change == "order":
        items.reverse()
    elif change == "wrong_id":
        items[0]["example_id"] = items[1]["example_id"]
    elif change == "text":
        items[0]["prepared_text"] += " ADDED"
    elif change == "version":
        packages["reviewer-A"]["schema_version"] = "v999"
    elif change == "mapping":
        mapping["items"].pop()
    else:
        packages["reviewer-B"]["items"].pop()
    with pytest.raises(ContractError):
        verify(mapping, packages, *context, PROTOCOL)


@pytest.mark.parametrize(
    "field,value",
    [
        ("annotation_display", False),
        ("annotation_display", None),
        ("internal_storage", False),
        ("internal_display", None),
        ("observed_sha256", "c" * 64),
    ],
)
def test_rights_revalidated_before_copying(context, field, value):
    selection, view, *rest = context
    rows = copy.deepcopy(view.rows)
    rows[0]["permission"][field] = value
    with pytest.raises(ContractError):
        build(selection, replace(view, rows=rows), *rest, PROTOCOL)


@pytest.mark.parametrize(
    "kind", ["missing_reference", "raw", "prepared", "temporal", "ineligible", "duplicate_id"]
)
def test_source_or_selection_corruption(context, kind):
    selection, view, *rest = copy.deepcopy(context)
    c = view.candidates[0]
    key = c.prepared.prepared_id
    if kind == "missing_reference":
        del view.documents[key]
    elif kind == "raw":
        raw_key = (c.prepared.source_document_id, c.prepared.source_document_version)
        view.raws[raw_key] = replace(view.raws[raw_key], title="CHANGED")
    elif kind == "prepared":
        selection["selected"][0]["prepared"]["snapshot_sha256"] = "d" * 64
    elif kind == "temporal":
        view.publication_gates[key] = replace(view.publication_gates[key], temporal_json="{}")
    elif kind == "ineligible":
        view = replace(
            view, candidates=(replace(c, governance_status="excluded"), *view.candidates[1:])
        )
    else:
        view = replace(
            view,
            candidates=(replace(c, example_id=view.candidates[1].example_id), *view.candidates[1:]),
        )
    with pytest.raises(ContractError):
        build(selection, view, *rest, PROTOCOL)


@pytest.fixture
def disk(context, monkeypatch, tmp_path):
    # Disk I/O and verifier execute normally; source loader supplied controlled snapshots.
    monkeypatch.setattr("aries.annotation_packages.workflow.reopen", lambda _: context)
    monkeypatch.setattr("aries.annotation_packages.workflow.protocol_files", lambda: PROTOCOL)
    inputs = Inputs(tmp_path, (), tmp_path, tmp_path, tmp_path)
    return inputs, tmp_path / "bundle"


def test_disk_replay_private_permissions_no_forbidden_calls(context, disk):
    inputs, first = disk

    def forbidden(*a, **k):
        raise AssertionError("operation forbidden in package preparation")

    targets = [
        "aries.calibration_selection.select",
        "aries.calibration_selection.choose",
        "aries.calibration_selection.selector.choose",
        "aries.annotation.audited.AuditedSamplerInput.select",
        "aries.annotation.workflow.validate_annotations",
        "aries.annotation.workflow.freeze_corpus",
        "aries.annotation.review.agreement",
        "aries.classification.evaluation.evaluate",
        "socket.create_connection",
        "socket.socket.connect",
        "socket.getaddrinfo",
    ]
    from contextlib import ExitStack

    with ExitStack() as stack:
        for target in targets:
            stack.enter_context(patch(target, forbidden))
        report = create_bundle(first, inputs, confirm_preparation=True)
        assert verify_bundle(first, inputs) == report
        second = first.with_name("replay")
        assert create_bundle(second, inputs, confirm_preparation=True) == report
    for name in (
        "mapping.json",
        "reviewer-A.json",
        "reviewer-B.json",
        "readiness.json",
        "software.json",
    ):
        assert (first / name).read_bytes() == (second / name).read_bytes()
        assert (first / name).stat().st_mode & 0o777 == 0o600
    assert first.stat().st_mode & 0o777 == 0o700
    assert (first / "execution.json").read_bytes() != (second / "execution.json").read_bytes()
    with pytest.raises(ContractError):
        create_bundle(first, inputs, confirm_preparation=True)


@pytest.mark.parametrize(
    "name", ["mapping.json", "execution.json", "readiness.json", "reviewer-A.json", "software.json"]
)
def test_disk_corruption_or_partial(disk, name):
    inputs, path = disk
    create_bundle(path, inputs, confirm_preparation=True)
    (path / name).write_text("{}")
    with pytest.raises((ContractError, KeyError)):
        verify_bundle(path, inputs)
    (path / name).unlink()
    with pytest.raises(ContractError):
        verify_bundle(path, inputs)


def test_permissions_and_symlinks(disk):
    inputs, path = disk
    link = path.with_name("link")
    link.symlink_to(path, target_is_directory=True)
    with pytest.raises(ContractError):
        create_bundle(link, inputs, confirm_preparation=True)
    create_bundle(path, inputs, confirm_preparation=True)
    path.chmod(0o755)
    with pytest.raises(ContractError):
        verify_bundle(path, inputs)
    path.chmod(0o700)
    (path / "mapping.json").chmod(0o644)
    with pytest.raises(ContractError):
        verify_bundle(path, inputs)


def test_no_optin_no_output(disk):
    inputs, path = disk
    with pytest.raises(ContractError):
        create_bundle(path, inputs)
    assert not path.exists()


def test_verifier_does_not_call_generator(disk, monkeypatch):
    inputs, path = disk
    create_bundle(path, inputs, confirm_preparation=True)
    monkeypatch.setattr(
        "aries.annotation_packages.workflow.build", lambda *a: pytest.fail("generator called")
    )
    assert verify_bundle(path, inputs)["membership_equal"]


def test_cli_error_sanitized_and_optin(tmp_path, capsys):
    args = [
        "--base",
        str(tmp_path),
        "--run",
        str(tmp_path),
        "--capacity-proof",
        str(tmp_path),
        "--selection",
        str(tmp_path),
        "--output",
        str(tmp_path),
        "--audits",
        str(tmp_path),
    ]
    with pytest.raises(SystemExit):
        main(["prepare", *args])
    assert main(["verify", *args]) == 1
    assert "PACKAGE_PREPARATION_INCOMPLETE" in capsys.readouterr().err


def test_historical_verifier_refuses_altered_source_and_traversal(tmp_path):
    inputs = Inputs(tmp_path, (), tmp_path, tmp_path, tmp_path)
    for name in ("src/aries/__init__.py", "../escape.py", ""):
        files = {name: "f" * 64}
        (tmp_path / "software.json").write_text(
            json.dumps({"files": files, "tree_sha256": fingerprint(files)})
        )
        with pytest.raises(ContractError):
            historical_verify(inputs)


def test_receipt_change_even_rehashed_and_protocol_change(disk, monkeypatch):
    inputs, path = disk
    create_bundle(path, inputs, confirm_preparation=True)
    p = path / "execution.json"
    receipt = read_json(p)
    receipt["authorization"] = "HUMAN_USE"
    receipt["execution_sha256"] = fingerprint(
        {k: v for k, v in receipt.items() if k != "execution_sha256"}
    )
    p.write_text(json.dumps(receipt))
    with pytest.raises(ContractError):
        verify_bundle(path, inputs)
    monkeypatch.setattr(
        "aries.annotation_packages.workflow.protocol_files",
        lambda: {**PROTOCOL, "task_guide": "c" * 64},
    )
    with pytest.raises(ContractError):
        verify_bundle(path, inputs)

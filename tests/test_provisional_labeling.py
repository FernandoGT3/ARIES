"""S25 SYNTHETIC / ENGINEERING ONLY; nunca julgamento real ou resposta humana."""

import copy
import json
from contextlib import ExitStack
from hashlib import sha256
from unittest.mock import patch

import pytest
from test_annotation_packages import context as package_context  # noqa: F401

from aries.annotation.checkpoint import Context, decide, pending, seal
from aries.annotation.contracts import HumanAnnotation
from aries.annotation.response_io import read_private, write_bundle
from aries.annotation_packages import build as build_s22
from aries.annotation_packages.workflow import Inputs
from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint
from aries.provisional_labeling.__main__ import main
from aries.provisional_labeling.contracts import PASSES, POLICY, Source, build_request, governance
from aries.provisional_labeling.verification import compare, verify_pass, verify_request
from aries.provisional_labeling.workflow import (
    import_pass,
    inspect_pass,
    inspect_request,
    load_source,
    prepare,
    verify_s24_layout,
)
from aries.reviewer_presentation import RATIONALE, build, pending_checkpoint
from aries.reviewer_presentation.workflow import create_bundle


@pytest.fixture
def source(request):
    old = request.getfixturevalue("package_context")
    texts = {"task_guide": "SYNTHETIC GUIDE ONLY", "annotation_protocol": "SYNTHETIC PROTOCOL ONLY"}
    protocol = {k: sha256(v.encode()).hexdigest() for k, v in texts.items()}
    mapping, packages = build_s22(*old, protocol)
    context = Context(*old, mapping, packages, protocol, "e" * 64, "synthetic")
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
    plan, presentation = build(context, rejected)
    return Source(context, rejected, plan, presentation, texts)


def response(request):
    pass_id = request["machine_pass_id"]
    return seal(
        {
            "schema_version": "provisional-machine-pass-v1",
            "machine_pass_id": pass_id,
            "request_sha256": request["request_sha256"],
            "policy": copy.deepcopy(POLICY),
            "runtime": {
                "provider": "SYNTHETIC",
                "model_id": "SYNTHETIC-NOT-A-MODEL",
                "model_version": None,
                "runtime_id": "TEST-ONLY",
                "parameters": {},
            },
            "execution_id": "SYNTHETIC-" + pass_id,
            "isolation": "PROCESS_SEPARATION_DECLARED_NOT_ATTESTED",
            "annotations": [
                {
                    "schema_version": "provisional-machine-annotation-v1",
                    "example_id": item["input"]["example_id"],
                    "machine_pass_id": pass_id,
                    "input_sha256": item["input_sha256"],
                    "label": "irrelevant",
                    "needs_review": False,
                    "review_reason": None,
                    "rationale": "SYNTHETIC / ENGINEERING ONLY",
                    "evidence": [{"field": "prepared_text", "start": 0, "end": 1}],
                }
                for item in request["items"]
            ],
        },
        "pass_sha256",
    )


def rehash(value, field):
    value[field] = fingerprint({k: v for k, v in value.items() if k != field})


def test_exact_projection_independent_verifier_and_no_history_mutation(source):
    before = fingerprint(
        [source.context.mapping, source.context.packages, source.plan, source.packages]
    )
    requests = {p: build_request(source, p) for p in PASSES}
    for pass_id, request in requests.items():
        with patch(
            "aries.provisional_labeling.contracts.build_request", side_effect=AssertionError
        ):
            assert verify_request(request, source, pass_id) == request
            assert verify_pass(response(request), request, source, pass_id)["count"] == 60
        assert [r["input"] for r in request["items"]] == source.packages[PASSES[pass_id]]["items"]
    assert requests["machine-pass-A"]["items"] != requests["machine-pass-B"]["items"]
    assert before == fingerprint(
        [source.context.mapping, source.context.packages, source.plan, source.packages]
    )
    assert (
        pending_checkpoint(source.plan, source.packages, source.context, source.rejected)["status"]
        == "PENDING"
    )


@pytest.mark.parametrize(
    "kind",
    [
        "schema",
        "unknown",
        "package",
        "pass",
        "hash",
        "prompt",
        "guide",
        "missing",
        "extra",
        "duplicate",
        "order",
        "text",
        "label_leak",
        "prediction_leak",
        "human_response_leak",
        "prepared",
        "rights",
        "policy",
    ],
)
def test_request_corruption(source, kind):
    request = build_request(source, "machine-pass-A")
    if kind == "schema":
        request["schema_version"] = "HumanAnnotation"
    elif kind == "unknown":
        request["extra"] = True
    elif kind == "package":
        request["binding"]["package_sha256"] = "a" * 64
    elif kind == "pass":
        request["machine_pass_id"] = "machine-pass-B"
    elif kind == "prompt":
        request["prompt"] += "modified"
    elif kind == "guide":
        request["protocol_texts"]["task_guide"] += "modified"
    elif kind == "missing":
        request["items"].pop()
    elif kind == "extra":
        request["items"].append(copy.deepcopy(request["items"][0]))
    elif kind == "duplicate":
        request["items"][1] = copy.deepcopy(request["items"][0])
    elif kind == "order":
        request["items"].reverse()
    elif kind == "text":
        request["items"][0]["input"]["prepared_text"] += "modified"
    elif kind == "prepared":
        request["items"][0]["input"]["prepared"]["prepared_id"] = "a" * 64
    elif kind == "rights":
        request["items"][0]["input"]["display_mode"] = "reference_only"
    elif kind == "policy":
        request["policy"]["ground_truth"] = True
    elif kind.endswith("leak"):
        request["items"][0]["input"][kind] = "FORBIDDEN"
    rehash(request, "request_sha256")
    if kind == "hash":
        request["request_sha256"] = "a" * 64
    with pytest.raises(ContractError):
        verify_request(request, source, "machine-pass-A")


@pytest.mark.parametrize(
    "kind",
    [
        "schema",
        "label",
        "unknown",
        "package",
        "duplicate",
        "missing",
        "extra",
        "swap",
        "mix",
        "human",
        "gold",
        "evaluation",
        "needs_review",
        "reason",
        "rationale_empty",
        "rationale_long",
        "provenance",
        "hash",
        "input_hash",
        "evidence",
        "evidence_missing",
        "runtime",
        "parameters",
        "execution",
        "isolation",
    ],
)
def test_response_corruption(source, kind):
    request = build_request(source, "machine-pass-A")
    batch = response(request)
    row = batch["annotations"][0]
    if kind == "schema":
        batch["schema_version"] = "human-response-batch-v1"
    elif kind == "label":
        row["label"] = "OneHealth"
    elif kind == "unknown":
        row["unknown"] = True
    elif kind == "package":
        batch["request_sha256"] = "a" * 64
    elif kind == "duplicate":
        batch["annotations"][1] = copy.deepcopy(row)
    elif kind == "missing":
        batch["annotations"].pop()
    elif kind == "extra":
        batch["annotations"].append(copy.deepcopy(row))
    elif kind == "swap":
        batch["machine_pass_id"] = "machine-pass-B"
    elif kind == "mix":
        row["machine_pass_id"] = "machine-pass-B"
    elif kind == "human":
        row["annotator_id"] = "reviewer-A"
    elif kind in {"gold", "evaluation"}:
        batch[kind] = True
    elif kind == "needs_review":
        row["needs_review"] = 1
    elif kind == "reason":
        row["review_reason"] = "INVENTED"
    elif kind == "rationale_empty":
        row["rationale"] = " "
    elif kind == "rationale_long":
        row["rationale"] = "x" * 1001
    elif kind == "provenance":
        batch["policy"]["provenance"] = "human"
    elif kind == "input_hash":
        row["input_sha256"] = "a" * 64
    elif kind == "evidence":
        row["evidence"][0]["end"] = 10**8
    elif kind == "evidence_missing":
        row["evidence"] = []
    elif kind == "runtime":
        batch["runtime"]["model_id"] = None
    elif kind == "parameters":
        batch["runtime"]["parameters"] = {"x": []}
    elif kind == "execution":
        batch["execution_id"] = ""
    elif kind == "isolation":
        batch["isolation"] = "INDEPENDENT_HUMANS"
    rehash(batch, "pass_sha256")
    if kind == "hash":
        batch["pass_sha256"] = "a" * 64
    with pytest.raises(ContractError):
        verify_pass(batch, request, source, "machine-pass-A")


def test_needs_review_and_aggregate_comparison(source):
    requests = {p: build_request(source, p) for p in PASSES}
    a, b = [response(r) for r in requests.values()]
    b["annotations"][0].update(
        label=None,
        needs_review=True,
        review_reason="INSUFFICIENT_OR_AMBIGUOUS_EVIDENCE",
        evidence=[],
    )
    b["annotations"][1]["label"] = "relevant"
    rehash(b, "pass_sha256")
    report = compare(a, b, requests, source)
    assert (report["same_label"], report["different_label"], report["any_needs_review"]) == (
        58,
        1,
        1,
    )
    assert report["passes"][1]["counts"] == {"relevant": 1, "irrelevant": 58, "needs_review": 1}
    assert "example_id" not in json.dumps(report) and "rationale" not in json.dumps(report)
    b["execution_id"] = a["execution_id"]
    rehash(b, "pass_sha256")
    with pytest.raises(ContractError):
        compare(a, b, requests, source)


def test_no_human_promotion_or_scientific_operations(source, tmp_path):
    blocked = [
        "aries.annotation.responses.integrate",
        "aries.annotation.response_io.import_batch",
        "aries.annotation.review.agreement",
        "aries.annotation.review.close_round",
        "aries.annotation.workflow.freeze_corpus",
        "aries.classification.evaluation.evaluate",
        "aries.classification.baseline.RuleBaselineClassifier.classify",
        "aries.historical_acquisition.acquire",
        "aries.calibration_selection.select",
        "aries.calibration_selection.choose",
        "aries.calibration_selection.selector.choose",
        "socket.socket.connect",
        "socket.getaddrinfo",
    ]
    with ExitStack() as stack:
        for target in blocked:
            stack.enter_context(patch(target, side_effect=AssertionError("FORBIDDEN")))
        inputs, output = tmp_path / "inputs", tmp_path / "output"
        prepare(inputs, source, "machine-pass-A", confirm=True)
        request = read_private(inputs / "request.json")
        batch = response(request)
        report = import_pass(
            output,
            batch,
            inputs,
            source,
            "machine-pass-A",
            confirm=True,
            generation_receipt=generation_receipt(batch),
        )
        with patch("aries.provisional_labeling.workflow.import_pass", side_effect=AssertionError):
            assert inspect_pass(output, source, "machine-pass-A") == report
        assert governance(source)["s24_checkpoint"] == "PENDING"
    with pytest.raises(ContractError):
        HumanAnnotation.from_mapping(batch["annotations"][0])


@pytest.mark.parametrize(
    "kind",
    [
        "existing",
        "symlink",
        "ancestor",
        "directory_mode",
        "file_mode",
        "hash",
        "receipt",
        "software",
        "partial",
        "extra",
    ],
)
def test_private_io(source, tmp_path, kind):
    output = tmp_path / "inputs"
    if kind == "symlink":
        output.symlink_to(tmp_path / "missing")
    if kind == "ancestor":
        link = tmp_path / "link"
        link.symlink_to(tmp_path, target_is_directory=True)
        output = link / "inputs"
    if kind in {"symlink", "ancestor"}:
        with pytest.raises(ContractError):
            prepare(output, source, "machine-pass-A", confirm=True)
        return
    prepare(output, source, "machine-pass-A", confirm=True)
    if kind == "existing":
        with pytest.raises(ContractError):
            prepare(output, source, "machine-pass-A", confirm=True)
        return
    if kind == "directory_mode":
        output.chmod(0o755)
    elif kind == "file_mode":
        (output / "request.json").chmod(0o644)
    elif kind == "partial":
        (output / "request.json").unlink()
    elif kind == "extra":
        (output / "extra.json").write_text("{}")
    else:
        (
            output
            / {"hash": "request.json", "receipt": "execution.json", "software": "software.json"}[
                kind
            ]
        ).write_text("{}")
    with pytest.raises((ContractError, KeyError)):
        inspect_request(output, source, "machine-pass-A")


def test_replay_timestamps_and_private_modes(source, tmp_path):
    a, b = tmp_path / "one", tmp_path / "two"
    assert prepare(a, source, "machine-pass-A", confirm=True) == prepare(
        b, source, "machine-pass-A", confirm=True
    )
    assert (a / "request.json").read_bytes() == (b / "request.json").read_bytes()
    assert (a / "execution.json").read_bytes() != (b / "execution.json").read_bytes()
    assert a.stat().st_mode & 0o777 == 0o700
    assert all(p.stat().st_mode & 0o777 == 0o600 for p in a.iterdir())
    with pytest.raises(ContractError):
        prepare(tmp_path / "no-optin", source, "machine-pass-A")
    with pytest.raises(ContractError):
        import_pass(tmp_path / "no-import", {}, a, source, "machine-pass-A")


def test_historical_reopening_and_governance(source, tmp_path, monkeypatch):
    s24 = tmp_path / "s24"
    create_bundle(s24, source.context, source.rejected, confirm_preparation=True)
    before = {p.name: p.read_bytes() for p in s24.iterdir()}
    monkeypatch.setattr("aries.provisional_labeling.workflow.load_s23", lambda *a: source.context)
    monkeypatch.setattr(
        "aries.provisional_labeling.workflow.verify_rejection", lambda *a: source.rejected
    )
    # Preserve the historical verifier subprocess; stub only Git protocol lookup.
    import subprocess

    original = subprocess.check_output

    def lookup(args, **kwargs):
        if args[:2] == ["git", "show"]:
            key = "annotation_protocol" if "annotation-protocol" in args[2] else "task_guide"
            return source.protocol_texts[key].encode()
        return original(args, **kwargs)

    monkeypatch.setattr("aries.provisional_labeling.workflow.subprocess.check_output", lookup)
    loaded = load_source(
        tmp_path, Inputs(tmp_path, (), tmp_path, tmp_path, tmp_path), tmp_path, tmp_path, s24
    )
    assert loaded == source
    assert before == {p.name: p.read_bytes() for p in s24.iterdir()}
    assert governance(source)["waiver_or_approval"] is False
    (s24 / "checkpoint.json").write_text("{}")
    with pytest.raises(ContractError):
        verify_s24_layout(s24)


def test_cli_sanitized_failure_optin_and_governance(source, tmp_path, capsys, monkeypatch):
    args = []
    for option in (
        "base",
        "run",
        "capacity-proof",
        "selection",
        "packages",
        "s23",
        "rejection",
        "s24",
        "audits",
    ):
        args += ["--" + option, str(tmp_path)]
    output = tmp_path / "governance"
    args += ["--output", str(output)]
    with pytest.raises(SystemExit):
        main(["record-governance", *args])
    assert main(["verify-input", *args, "--pass-id", "machine-pass-A"]) == 1
    error = capsys.readouterr().err
    assert "S25_INCOMPLETE" in error and str(tmp_path) not in error
    monkeypatch.setattr("aries.provisional_labeling.__main__.load_source", lambda *a: source)
    assert main(["record-governance", *args, "--confirm-machine-only"]) == 0
    assert read_private(output / "governance.json")["s24_checkpoint"] == "PENDING"


def test_rehashed_diagnostic_cannot_promote_gold(source, tmp_path):
    inputs, output = tmp_path / "inputs", tmp_path / "output"
    prepare(inputs, source, "machine-pass-A", confirm=True)
    request = read_private(inputs / "request.json")
    batch = response(request)
    diagnostic = verify_pass(batch, request, source, "machine-pass-A")
    diagnostic["ground_truth"] = True
    write_bundle(
        output,
        {
            "request.json": request,
            "response.json": batch,
            "diagnostic.json": diagnostic,
            "generation-receipt.json": generation_receipt(batch),
        },
    )
    with pytest.raises(ContractError):
        inspect_pass(output, source, "machine-pass-A")


def generation_receipt(batch):
    return seal(
        {
            "schema_version": "provisional-machine-generation-receipt-v1",
            **{k: batch[k] for k in ("execution_id", "request_sha256", "pass_sha256")},
            "started_at": "2026-01-01T00:00:00+00:00",
            "finished_at": "2026-01-01T00:01:00+00:00",
            "provenance": "EXECUTOR_DECLARED_NOT_ATTESTED",
        },
        "receipt_sha256",
    )


@pytest.mark.parametrize("kind", ["missing", "unknown", "binding", "naive", "reversed", "hash"])
def test_generation_receipt(source, kind):
    from aries.provisional_labeling.verification import verify_generation_receipt

    batch = response(build_request(source, "machine-pass-A"))
    value = generation_receipt(batch)
    assert verify_generation_receipt(value, batch) == value
    if kind == "missing":
        value.pop("started_at")
    elif kind == "unknown":
        value["extra"] = True
    elif kind == "binding":
        value["execution_id"] = "OTHER"
    elif kind == "naive":
        value["started_at"] = "2026-01-01T00:00:00"
    elif kind == "reversed":
        value["finished_at"] = "2025-01-01T00:00:00+00:00"
    rehash(value, "receipt_sha256")
    if kind == "hash":
        value["receipt_sha256"] = "a" * 64
    with pytest.raises(ContractError):
        verify_generation_receipt(value, batch)


def test_future_receipt_rejected_before_writing(source, tmp_path):
    inputs, output = tmp_path / "inputs", tmp_path / "output"
    prepare(inputs, source, "machine-pass-A", confirm=True)
    batch = response(read_private(inputs / "request.json"))
    receipt = generation_receipt(batch)
    receipt["finished_at"] = "9999-01-01T00:00:00+00:00"
    rehash(receipt, "receipt_sha256")
    with pytest.raises(ContractError, match="GENERATION_AFTER_IMPORT"):
        import_pass(
            output,
            batch,
            inputs,
            source,
            "machine-pass-A",
            confirm=True,
            generation_receipt=receipt,
        )
    assert not output.exists()


def test_governance_rehashed_approval_rejected(source, tmp_path):
    from aries.provisional_labeling.workflow import inspect_governance

    value = governance(source)
    value["s24_checkpoint"] = "APPROVED"
    output = tmp_path / "governance"
    write_bundle(output, {"governance.json": value})
    with pytest.raises(ContractError, match="GOVERNANCE_MISMATCH"):
        inspect_governance(output, source)

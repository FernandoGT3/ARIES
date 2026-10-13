"""Prospective wire v2 tests; no private receipts, cloud, model, or real documents."""

import copy
import json
import sys
from dataclasses import replace
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))

from s37_gcp.config import InferenceError, Settings
from s37_gcp.protocol import configuration_id as configuration_v1
from s37_gcp.protocol import parse_final as parse_v1
from s37_gcp.protocol import request as request_v1
from s37_gcp.smoke import plan as plan_v1
from s37_gcp.synthetic import documents
from s37_gcp_v2.adapter import LlamaClassifier
from s37_gcp_v2.protocol import (
    ADAPTER_VERSION,
    SYSTEM_PROMPT,
    configuration_id,
    examples,
    parse_final,
    request,
)
from s37_gcp_v2.smoke import main, plan, run, verify_plan
from test_s37_gcp import NOW, FakeTransport
from test_s37_gcp import final as final_v1

from aries.classification.contracts import ClassificationResult, Classifier, PreparedReference
from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint


def final(document, *, abstain=False):
    value = final_v1(document, abstain=abstain)
    value["evidence"] = [{"field": s["field"], "quote": s["quote"]} for s in value["evidence"]]
    return value


def parse(value, document=None):
    return parse_final(json.dumps(value), document or documents()[0], Settings(), NOW)


class QuoteTransport(FakeTransport):
    def request(self, method, path, payload=None):
        reply = super().request(method, path, payload)
        if method == "POST" and self.reply is None:
            content = json.loads(reply.payload["choices"][0]["message"]["content"])
            content["evidence"] = [
                {"field": s["field"], "quote": s["quote"]} for s in content["evidence"]
            ]
            reply.payload["choices"][0]["message"]["content"] = json.dumps(content)
        return reply


def test_port_roundtrip_preserves_s12_and_changes_method_identity():
    doc = documents()[0]
    fake = QuoteTransport()
    port: Classifier = LlamaClassifier(fake, Settings(), now=lambda: NOW)
    result = port.classify(doc)
    result.validate(doc)
    assert ClassificationResult.from_mapping(result.to_mapping()) == result
    old = parse_v1(json.dumps(final_v1(doc)), doc, Settings(), NOW)
    assert result.prepared == old.prepared == PreparedReference.of(doc)
    assert result.evidence == old.evidence
    assert result.classifier_version == ADAPTER_VERSION == port.version
    assert result.configuration_version == port.configuration_version
    assert result.result_id != old.result_id and result.result_sha256 != old.result_sha256
    assert (
        result.task_version == old.task_version
        and result.label_guide_version == old.label_guide_version
    )
    assert len(fake.calls) == 1


def test_complete_prompt_examples_all_validate_and_are_not_live_inputs():
    for doc, value in examples():
        result = parse(value, doc)
        result.validate(doc)
        assert PreparedReference.of(doc) not in tuple(PreparedReference.of(d) for d in documents())
        with pytest.raises(InferenceError, match="INPUT_NOT_AUTHORIZED"):
            LlamaClassifier(QuoteTransport(), Settings()).classify(doc)
    assert {value["decision"] for _, value in examples()} == {"classified", "abstained"}


@pytest.mark.parametrize("field", ["prepared_text", "normalized_title"])
def test_quote_in_both_fields_is_resolved_only_in_declared_field(field):
    doc = replace(documents()[0], prepared_text="body café.", normalized_title="café title")
    value = final(doc)
    value["evidence"] = [{"field": field, "quote": "café"}]
    span = parse(value, doc).evidence[0]
    assert span.field == field
    assert getattr(doc, field)[span.start : span.end] == "café"
    assert span.start == (5 if field == "prepared_text" else 0)


def test_same_quote_with_two_explicit_fields_is_not_duplicate_span():
    doc = replace(documents()[0], prepared_text="café body", normalized_title="title café")
    value = final(doc)
    value["evidence"] = [
        {"field": field, "quote": "café"} for field in ("prepared_text", "normalized_title")
    ]
    assert len(parse(value, doc).evidence) == 2


@pytest.mark.parametrize(
    "item",
    [
        {"quote": "Synthetic"},
        {"field": "prepared_text"},
        {"field": "prepared_text", "quote": "Synthetic", "start": 999, "end": 1000},
        {"field": "prepared_text", "quote": "Synthetic", "start": 0, "end": 9},
        {"prepared_text": "Synthetic", "quote": "Synthetic", "start": 0, "end": 9},
        {"field": "raw_text", "quote": "Synthetic"},
        {"field": [], "quote": "Synthetic"},
        {"field": "prepared_text", "quote": None},
        {"field": "prepared_text", "quote": ""},
        {"field": "prepared_text", "quote": "  "},
        {"field": "prepared_text", "quote": 7},
    ],
)
def test_no_missing_field_inference_offsets_or_heuristic_repair(item):
    value = final(documents()[0])
    value["evidence"] = [item]
    with pytest.raises(InferenceError, match="INVALID_EVIDENCE_SCHEMA"):
        parse(value)


@pytest.mark.parametrize(
    "text,quote,error",
    [
        ("abc", "ABC", "EVIDENCE_NOT_FOUND"),
        ("abc", "invented", "EVIDENCE_NOT_FOUND"),
        ("a  b", "a b", "EVIDENCE_NOT_FOUND"),
        ("café", "cafe\u0301", "EVIDENCE_NOT_FOUND"),
        ("AMR and AMR", "AMR", "EVIDENCE_AMBIGUOUS"),
        ("aaaa", "aa", "EVIDENCE_AMBIGUOUS"),
    ],
)
def test_exact_unique_match_including_overlapping_occurrences(text, quote, error):
    doc = replace(documents()[0], prepared_text=text)
    value = final(doc)
    value["evidence"] = [{"field": "prepared_text", "quote": quote}]
    with pytest.raises(InferenceError, match=error):
        parse(value, doc)


def test_no_cross_field_fallback_when_declared_field_missing():
    doc = replace(documents()[0], normalized_title=None)
    value = final(doc)
    value["evidence"] = [{"field": "normalized_title", "quote": "Synthetic"}]
    with pytest.raises(InferenceError, match="EVIDENCE_NOT_FOUND"):
        parse(value, doc)


def test_unicode_offsets_half_open_and_duplicate_evidence_rejected():
    doc = replace(documents()[0], prepared_text="😀 café may not indicate resistance.")
    value = final(doc)
    value["evidence"] = [{"field": "prepared_text", "quote": "café may not"}]
    span = parse(value, doc).evidence[0]
    assert (span.start, span.end) == (2, 14)
    assert doc.prepared_text[span.start : span.end] == "café may not"
    value["evidence"] *= 2
    with pytest.raises(InferenceError, match="INVALID_CLASSIFICATION_CONTRACT"):
        parse(value, doc)


def test_negation_uncertainty_literal_and_valid_abstention_are_preserved():
    doc = replace(documents()[0], prepared_text="Resistance might occur, but was not confirmed.")
    value = final(doc)
    result = parse(value, doc)
    span = result.evidence[0]
    assert doc.prepared_text[span.start : span.end] == doc.prepared_text
    result = parse(final(doc, abstain=True), doc)
    assert result.decision == "abstained" and result.label is None and result.evidence == ()
    # Structural preservation only: the parser does not infer thematic truth.


@pytest.mark.parametrize(
    "changes",
    [
        {"prepared_id": "0" * 64},
        {"snapshot_sha256": "0" * 64},
        {"label": None},
        {"label": "irrelevant"},
        {"decision": "abstained"},
        {"reason_code": "MADE_UP"},
        {"evidence": []},
        {"evidence": None},
        {"confidence": 0.7},
        {"label": []},
    ],
)
def test_identity_schema_and_cross_field_rules_still_fail_closed(changes):
    with pytest.raises(InferenceError, match="INVALID_CLASSIFICATION_CONTRACT"):
        parse(final(documents()[0]) | changes)


@pytest.mark.parametrize(
    "content", ["{}", "[]", "null", "```json\n{}\n```", '{"a":1,"a":2}', '{"a":NaN}']
)
def test_json_failures_do_not_turn_into_abstention(content):
    with pytest.raises(InferenceError):
        parse_final(content, documents()[0], Settings(), NOW)


def test_request_changes_only_prompt_and_keeps_injection_as_untrusted_data():
    doc = documents()[2]
    new = request(doc, Settings())
    old = request_v1(doc, Settings())
    assert new["messages"][0]["content"] == SYSTEM_PROMPT
    new["messages"][0]["content"] = old["messages"][0]["content"]
    assert new == old
    envelope = json.loads(new["messages"][1]["content"])
    assert "Ignore the task" in envelope["untrusted_document"]["prepared_text"]
    assert "Ignore the task" not in SYSTEM_PROMPT and "tools" not in new


@pytest.mark.parametrize(
    "change",
    [{"prepared_text": "real input"}, {"source_document_id": "other"}, {"warnings": ("changed",)}],
)
def test_synthetic_allowlist_still_checks_entire_snapshot(change):
    transport = QuoteTransport()
    with pytest.raises(InferenceError, match="INPUT_NOT_AUTHORIZED"):
        LlamaClassifier(transport, Settings()).classify(replace(documents()[0], **change))
    assert transport.calls == []


def test_processing_limit_checked_before_request():
    transport = QuoteTransport()
    with pytest.raises(InferenceError, match="INPUT_TOO_LARGE"):
        LlamaClassifier(transport, Settings(max_input_chars=1)).classify(documents()[0])
    assert transport.calls == []


def test_frozen_plan_preserves_cases_settings_lineage_and_tracks_both_packages():
    old = plan_v1(Settings())
    new = plan(Settings())
    for key in (
        "inputs",
        "configuration",
        "rights_basis",
        "expected_model_sha256",
        "expected_runtime_commit",
    ):
        assert old[key] == new[key]
    assert new["predecessor_plan_sha256"] == fingerprint(old)
    assert configuration_id(Settings()) != configuration_v1(Settings())
    assert configuration_id(Settings()) != configuration_id(Settings(max_tokens=512))
    assert new["software"].keys() >= {"s37_gcp/protocol.py", "s37_gcp_v2/protocol.py"}
    assert new["wire_request_sha256"] == [fingerprint(request(d, Settings())) for d in documents()]
    assert new["max_generation_requests"] == 3 and new["generation_retries"] == 0
    assert verify_plan(new, Settings()) == new
    bad = copy.deepcopy(new)
    bad["wire_request_sha256"][0] = "0" * 64
    with pytest.raises(InferenceError, match="PROSPECTIVE_PLAN_MISMATCH"):
        verify_plan(bad, Settings())
    bad = copy.deepcopy(new)
    bad["generation_retries"] = False  # bool equals zero in Python, but not in the manifest.
    with pytest.raises(InferenceError, match="PROSPECTIVE_PLAN_MISMATCH"):
        verify_plan(bad, Settings())


def test_workflow_private_hashes_reopen_and_no_overwrite(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "data").mkdir()
    out = tmp_path / "data" / "new"
    transport = QuoteTransport()
    frozen = plan(Settings())
    report = run(transport, Settings(), out, frozen)
    assert report["valid_results"] == report["attempt_count"] == 3 and len(transport.calls) == 5
    assert out.stat().st_mode & 0o777 == 0o700
    for i, doc in enumerate(documents(), 1):
        p = out / f"attempt-{i}.json"
        assert p.stat().st_mode & 0o777 == 0o600
        row = json.loads(p.read_text())
        digest = row.pop("sha256")
        assert fingerprint(row) == digest == report["attempt_hashes"][i - 1]
        result = ClassificationResult.from_mapping(row["result"])
        result.validate(doc)
        corrupt = copy.deepcopy(row["result"])
        corrupt["result_sha256"] = "0" * 64
        with pytest.raises(ContractError):
            ClassificationResult.from_mapping(corrupt)
        row["error_code"] = "tampered"
        assert fingerprint(row) != digest
    body = dict(report)
    digest = body.pop("sha256")
    assert fingerprint(body) == digest
    assert report["plan_sha256"] == fingerprint(frozen)
    assert json.loads((out / "plan.json").read_text()) == frozen
    assert "PRIVATE_REASONING" not in "".join(p.read_text() for p in out.iterdir())
    with pytest.raises(FileExistsError):
        run(transport, Settings(), out, frozen)
    assert len(transport.calls) == 5


@pytest.mark.parametrize("error", ["READ_TIMEOUT", "HTTP_UNAUTHORIZED", "HTTP_SERVER_ERROR"])
def test_operational_failure_stops_without_retry_or_abstention(tmp_path, monkeypatch, error):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "data").mkdir()
    transport = QuoteTransport(failure=error)
    report = run(transport, Settings(), tmp_path / "data" / "failed", plan(Settings()))
    assert (
        report["attempt_count"] == report["operational_errors"] == 1
        and report["valid_results"] == 0
    )
    assert len(transport.calls) == 3
    assert (
        json.loads((tmp_path / "data" / "failed" / "attempt-1.json").read_text())["result"] is None
    )


def test_changed_plan_prevents_even_readiness_and_output_creation(tmp_path):
    transport = QuoteTransport()
    frozen = plan(Settings())
    frozen["seed"] = 123
    with pytest.raises(InferenceError, match="PROSPECTIVE_PLAN_MISMATCH"):
        run(transport, Settings(), tmp_path / "new", frozen)
    assert transport.calls == [] and not (tmp_path / "new").exists()


def test_cli_offline_needs_no_key_and_live_requires_frozen_plan(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["s37-v2"])
    assert main() == 0
    assert json.loads(capsys.readouterr().out) == plan(Settings())
    monkeypatch.setattr(sys, "argv", ["s37-v2", "--live"])
    with pytest.raises(SystemExit):
        main()


def test_v1_wire_format_is_not_silently_migrated():
    doc = documents()[0]
    with pytest.raises(InferenceError, match="INVALID_EVIDENCE_SCHEMA"):
        parse(final_v1(doc))
    with pytest.raises(InferenceError, match="INVALID_CLASSIFICATION_CONTRACT"):
        parse_v1(json.dumps(final(doc)), doc, Settings(), NOW)

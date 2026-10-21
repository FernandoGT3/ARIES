"""S37-GCP offline engineering tests. No real dataset, cloud, or model calls."""

import json
import sys
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))

from s37_gcp.adapter import LlamaClassifier
from s37_gcp.config import InferenceError, Settings
from s37_gcp.protocol import completion, configuration_id, parse_final, request
from s37_gcp.smoke import plan, run
from s37_gcp.synthetic import documents
from s37_gcp.transport import HttpTransport, Reply, readiness, strict_json

from aries.classification.contracts import (
    ClassificationError,
    ClassificationResult,
    Classifier,
    PreparedReference,
)
from aries.functional_pipeline.workflow import software
from aries.preprocessing.contracts import fingerprint

NOW = datetime(2026, 10, 9, tzinfo=timezone.utc)


def final(document, *, abstain=False):
    ref = PreparedReference.of(document)
    return {
        "prepared_id": ref.prepared_id,
        "snapshot_sha256": ref.snapshot_sha256,
        "decision": "abstained" if abstain else "classified",
        "label": None if abstain else "relevant",
        "reason_code": "INSUFFICIENT_EVIDENCE" if abstain else "TOPIC_AMR",
        "evidence": []
        if abstain
        else [
            {
                "field": "prepared_text",
                "start": 0,
                "end": len(document.prepared_text),
                "quote": document.prepared_text,
            }
        ],
    }


def response(document, **changes):
    value = {
        "model": "gpt-oss-20b",
        "choices": [
            {
                "finish_reason": "stop",
                "message": {
                    "role": "assistant",
                    "content": json.dumps(final(document)),
                    "reasoning_content": "PRIVATE_REASONING_NEVER_PERSIST",
                },
            }
        ],
        "usage": {"prompt_tokens": 500, "completion_tokens": 100, "total_tokens": 600},
    }
    value.update(changes)
    return value


class FakeTransport:
    def __init__(self, reply=None, failure=None):
        self.reply, self.failure, self.calls = reply, failure, []

    def request(self, method, path, payload=None):
        self.calls.append((method, path, payload))
        if path == "/health":
            return Reply({"status": "ok"}, 0.01, 0.02)
        if path == "/v1/models":
            return Reply({"data": [{"id": "gpt-oss-20b"}]}, 0.01, 0.02)
        if self.failure:
            raise InferenceError(self.failure)
        doc = next(
            d
            for d in documents()
            if d.prepared_id == json.loads(payload["messages"][1]["content"])["prepared_id"]
        )
        return Reply(self.reply or response(doc), 0.01, 0.2)


def test_classifier_port_roundtrip_provenance_and_history(monkeypatch):
    document = documents()[0]
    before, original = software(), document.to_mapping()
    fake = FakeTransport()
    port: Classifier = LlamaClassifier(fake, Settings(), now=lambda: NOW)
    result = port.classify(document)
    result.validate(document)
    assert ClassificationResult.from_mapping(result.to_mapping()) == result
    assert result.prepared == PreparedReference.of(document)
    assert result.configuration_version == port.configuration_version
    assert (
        result.task_version == port.task_version
        and result.label_guide_version == port.label_guide_version
    )
    assert result.classifier_version == port.version and result.classifier_id == port.classifier_id
    assert document.to_mapping() == original and software() == before
    assert len(fake.calls) == 1
    assert "PRIVATE_REASONING" not in json.dumps(result.to_mapping())


def test_abstention_is_valid_and_not_operational_failure():
    d = documents()[2]
    result = parse_final(json.dumps(final(d, abstain=True)), d, Settings(), NOW)
    assert result.decision == "abstained" and result.label is None


@pytest.mark.parametrize(
    "changes",
    [
        {"label": "uncertain"},
        {"label": None},
        {"decision": "needs_review"},
        {"reason_code": "MADE_UP"},
        {"prepared_id": "0" * 64},
        {"snapshot_sha256": "0" * 64},
        {"evidence": []},
        {"evidence": None},
        {"confidence": 0.9},
        {"decision": "abstained"},
        {"label": "irrelevant"},
        {"reason_code": ["TOPIC_AMR"]},
    ],
)
def test_schema_and_cross_field_rejection(changes):
    d = documents()[0]
    value = final(d) | changes
    with pytest.raises(InferenceError, match="INVALID_CLASSIFICATION_CONTRACT"):
        parse_final(json.dumps(value), d, Settings(), NOW)


@pytest.mark.parametrize(
    "changes",
    [
        {"start": True},
        {"start": -1},
        {"end": 9999},
        {"end": 0},
        {"quote": "invented"},
        {"field": "raw_text"},
        {"extra": "ignored?"},
    ],
)
def test_evidence_cannot_be_fabricated(changes):
    d = documents()[0]
    value = final(d)
    value["evidence"][0].update(changes)
    with pytest.raises(InferenceError):
        parse_final(json.dumps(value), d, Settings(), NOW)


def test_unicode_offsets_are_codepoints_and_duplicate_evidence_rejected():
    d = replace(documents()[0], prepared_text="😀 café resistance")
    value = final(d)
    value["evidence"] = [{"field": "prepared_text", "start": 2, "end": 6, "quote": "café"}]
    assert parse_final(json.dumps(value), d, Settings(), NOW).evidence[0].start == 2
    value["evidence"] *= 2
    with pytest.raises(InferenceError):
        parse_final(json.dumps(value), d, Settings(), NOW)


@pytest.mark.parametrize("text", ["", "garbage", "```json\n{}\n```", '{"a":1,"a":2}', '{"a":NaN}'])
def test_strict_json_no_repair(text):
    with pytest.raises(InferenceError, match="INVALID_JSON"):
        strict_json(text)


@pytest.mark.parametrize(
    "field,value,code",
    [
        ("model", "other", "MODEL_IDENTITY_MISMATCH"),
        ("choices", [], "INVALID_RESPONSE_ENVELOPE"),
        ("choices", [None], "INVALID_RESPONSE_ENVELOPE"),
        ("usage", {"prompt_tokens": True}, "INVALID_USAGE"),
        (
            "usage",
            {"prompt_tokens": 1, "completion_tokens": 2, "total_tokens": 10},
            "INVALID_USAGE",
        ),
    ],
)
def test_completion_envelope(field, value, code):
    with pytest.raises(InferenceError, match=code):
        completion(response(documents()[0], **{field: value}), Settings())


@pytest.mark.parametrize("finish", ["length", "tool_calls", "error", None])
def test_incomplete_generation_is_error_never_abstention(finish):
    value = response(documents()[0])
    value["choices"][0]["finish_reason"] = finish
    with pytest.raises(ClassificationError, match="INCOMPLETE_COMPLETION"):
        LlamaClassifier(FakeTransport(value), Settings()).classify(documents()[0])


@pytest.mark.parametrize(
    "changes",
    [{"content": None}, {"content": ""}, {"tool_calls": [{"name": "execute"}]}, {"role": "user"}],
)
def test_no_tool_execution_or_empty_final(changes):
    value = response(documents()[0])
    value["choices"][0]["message"].update(changes)
    with pytest.raises(InferenceError):
        completion(value, Settings())


def test_document_instructions_are_data_and_cannot_select_endpoint_or_tools():
    value = request(documents()[2], Settings())
    assert [m["role"] for m in value["messages"]] == ["system", "user"]
    data = json.loads(value["messages"][1]["content"])
    assert "Ignore the task" in data["untrusted_document"]["prepared_text"]
    assert "Ignore the task" not in value["messages"][0]["content"]
    assert "tools" not in value and value["stream"] is False
    # This verifies separation, not a claim that models cannot be semantically fooled.


@pytest.mark.parametrize(
    "change",
    [
        {"prepared_text": "Private corpus"},
        {"source_document_id": "real"},
        {"warnings": ("changed",)},
    ],
)
def test_only_exact_synthetic_snapshots_are_authorized(change):
    fake = FakeTransport()
    with pytest.raises(InferenceError, match="INPUT_NOT_AUTHORIZED"):
        LlamaClassifier(fake, Settings()).classify(replace(documents()[0], **change))
    assert fake.calls == []


def test_limits_and_configuration_identity():
    with pytest.raises(InferenceError, match="INPUT_TOO_LARGE"):
        LlamaClassifier(FakeTransport(), Settings(max_input_chars=1)).classify(documents()[0])
    assert configuration_id(Settings()) != configuration_id(Settings(max_tokens=512))
    assert configuration_id(Settings()) != configuration_id(Settings(read_timeout=200))


@pytest.mark.parametrize(
    "endpoint",
    [
        "http://localhost:8080",
        "http://127.0.0.1:8080@evil",
        "http://127.0.0.1:0",
        "http://127.0.0.1:8080/path",
        "https://remote.example:443",
    ],
)
def test_only_exact_loopback_endpoint(endpoint):
    with pytest.raises(InferenceError, match="INVALID_LOOPBACK_ENDPOINT"):
        Settings(endpoint=endpoint)


@pytest.mark.parametrize(
    "changes",
    [
        {"read_timeout": float("nan")},
        {"max_tokens": True},
        {"max_tokens": 9999},
        {"connect_timeout": 0},
        {"seed": -1},
    ],
)
def test_bad_config(changes):
    with pytest.raises(InferenceError, match="INVALID_CONFIGURATION"):
        Settings(**changes)


@pytest.fixture
def http(monkeypatch, tmp_path):
    key = tmp_path / "secret"
    key.write_text("a" * 64)
    key.chmod(0o600)
    conn = MagicMock()
    res = conn.getresponse.return_value
    res.status = 200
    res.getheader.return_value = "application/json; charset=utf-8"
    res.read.return_value = b'{"status":"ok"}'
    factory = MagicMock(return_value=conn)
    monkeypatch.setattr("s37_gcp.transport.http.client.HTTPConnection", factory)
    return HttpTransport(Settings(), key), conn, factory, key


def test_http_connect_read_timeouts_and_private_key(http):
    client, conn, factory, _ = http
    reply = client.request("GET", "/health")
    assert reply.payload == {"status": "ok"}
    factory.assert_called_once_with("127.0.0.1", 8080, timeout=5.0)
    conn.sock.settimeout.assert_called_once_with(180.0)
    conn.close.assert_called_once()
    assert "a" * 64 not in repr(client)
    assert "a" * 64 not in repr(reply)


@pytest.mark.parametrize(
    "status,code",
    [
        (401, "HTTP_UNAUTHORIZED"),
        (403, "HTTP_FORBIDDEN"),
        (429, "HTTP_RATE_LIMIT"),
        (500, "HTTP_SERVER_ERROR"),
        (503, "HTTP_UNAVAILABLE"),
        (302, "HTTP_REJECTED"),
    ],
)
def test_http_failures_no_retry_redirect_or_response_leak(http, status, code):
    client, conn, _, _ = http
    conn.getresponse.return_value.status = status
    conn.getresponse.return_value.read.return_value = b"secret body"
    with pytest.raises(InferenceError, match=code) as error:
        client.request("POST", "/v1/chat/completions", {"synthetic": True})
    assert "secret" not in str(error.value)
    assert conn.request.call_count == 1
    conn.getresponse.return_value.read.assert_not_called()
    conn.close.assert_called_once()


@pytest.mark.parametrize(
    "body",
    [
        b'{"status":"loading model"}',
        b'{"error":{"message":"Loading model"}}',
        b'{"error":{"code":503,"message":"Loading model","type":"unavailable_error"}}',
    ],
)
def test_health_503_verified_loading_envelopes_are_transient(http, body):
    client, conn, _, _ = http
    response = conn.getresponse.return_value
    response.status = 503
    response.getheader.return_value = "application/json; charset=utf-8"
    response.read.return_value = body
    with pytest.raises(InferenceError) as error:
        client.request("GET", "/health")
    assert error.value.code == "MODEL_LOADING"
    response.read.assert_called_once_with(client.settings.max_response_bytes + 1)
    response.status = 200
    response.read.return_value = b'{"status":"ok"}'
    assert client.request("GET", "/health").payload == {"status": "ok"}


@pytest.mark.parametrize(
    "content_type,body",
    [
        (
            "application/json",
            b'{"error":{"code":503,"message":"Loading model","type":"other"}}',
        ),
        (
            "application/json",
            b'{"error":{"code":503,"message":"Loading model",'
            b'"type":"unavailable_error","detail":"unexpected"}}',
        ),
        ("application/json", b'{"error":{"message":"Still loading"}}'),
        ("application/json", b'{"status":"unexpected"}'),
        ("application/json", b"not-json"),
        (
            "text/plain",
            b'{"error":{"code":503,"message":"Loading model","type":"unavailable_error"}}',
        ),
    ],
)
def test_health_503_unknown_response_fails_conservatively(http, content_type, body):
    client, conn, _, _ = http
    response = conn.getresponse.return_value
    response.status = 503
    response.getheader.return_value = content_type
    response.read.return_value = body
    with pytest.raises(InferenceError) as error:
        client.request("GET", "/health")
    assert error.value.code == "HTTP_UNAVAILABLE"
    assert "unexpected" not in str(error.value)


def test_health_503_unreadable_response_is_not_retried_as_network_timeout(http):
    client, conn, _, _ = http
    response = conn.getresponse.return_value
    response.status = 503
    response.getheader.return_value = "application/json"
    response.read.side_effect = TimeoutError()
    with pytest.raises(InferenceError) as error:
        client.request("GET", "/health")
    assert error.value.code == "HTTP_UNAVAILABLE"


@pytest.mark.parametrize(
    "phase,error,code",
    [
        ("connect", TimeoutError(), "CONNECT_TIMEOUT"),
        ("getresponse", TimeoutError(), "READ_TIMEOUT"),
        ("request", OSError("secret"), "TRANSPORT_FAILED"),
    ],
)
def test_network_errors_sanitized(http, phase, error, code):
    client, conn, _, _ = http
    getattr(conn, phase).side_effect = error
    with pytest.raises(InferenceError, match=code):
        client.request("GET", "/health")
    conn.close.assert_called_once()


@pytest.mark.parametrize(
    "body,code",
    [(b"", "EMPTY_RESPONSE"), (b"notjson", "INVALID_JSON"), (b"x" * 131073, "RESPONSE_TOO_LARGE")],
)
def test_http_body_limits(http, body, code):
    client, conn, _, _ = http
    conn.getresponse.return_value.read.return_value = body
    with pytest.raises(InferenceError, match=code):
        client.request("GET", "/health")


def test_key_permissions_symlink_and_invalid_format(http, tmp_path):
    _, _, _, key = http
    key.chmod(0o644)
    with pytest.raises(InferenceError, match="PRIVATE_KEY_REQUIRED"):
        HttpTransport(Settings(), key)
    key.chmod(0o600)
    link = tmp_path / "link"
    link.symlink_to(key)
    with pytest.raises(InferenceError, match="PRIVATE_KEY_REQUIRED"):
        HttpTransport(Settings(), link)
    key.write_text("invalid secret")
    with pytest.raises(InferenceError, match="PRIVATE_KEY_REQUIRED"):
        HttpTransport(Settings(), key)


def test_readiness_and_model_identity():
    fake = FakeTransport()
    readiness(fake, Settings())
    assert [c[:2] for c in fake.calls] == [("GET", "/health"), ("GET", "/v1/models")]
    fake.request = lambda *a: Reply({"data": [{"id": "wrong"}], "status": "ok"}, 0, 0)
    with pytest.raises(InferenceError, match="MODEL_IDENTITY_MISMATCH"):
        readiness(fake, Settings())


def test_workflow_bounded_private_and_reopen_results(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "data").mkdir()
    out = tmp_path / "data" / "new"
    fake = FakeTransport()
    report = run(fake, Settings(), out)
    assert report["valid_results"] == report["attempt_count"] == 3
    assert len(fake.calls) == 5
    assert out.stat().st_mode & 0o777 == 0o700
    for i, d in enumerate(documents(), 1):
        p = out / f"attempt-{i}.json"
        assert p.stat().st_mode & 0o777 == 0o600
        row = json.loads(p.read_text())
        h = row.pop("sha256")
        assert h == fingerprint(row)
        ClassificationResult.from_mapping(row["result"]).validate(d)
    text = "".join(p.read_text() for p in out.iterdir())
    assert "PRIVATE_REASONING" not in text and "Authorization" not in text
    with pytest.raises(FileExistsError):
        run(fake, Settings(), out)
    assert len(fake.calls) == 5


def test_workflow_transport_error_stops_without_abstention_or_retry(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "data").mkdir()
    fake = FakeTransport(failure="READ_TIMEOUT")
    report = run(fake, Settings(), tmp_path / "data" / "failed")
    assert report["valid_results"] == 0 and report["attempt_count"] == 1
    assert report["operational_errors"] == 1 and len(fake.calls) == 3


def test_plan_does_not_make_network_calls_or_claim_attestation():
    value = plan(Settings())
    assert len(value["inputs"]) == 3 and value["generation_retries"] == 0
    assert value["artifact_identity_observed_by_http"] is False

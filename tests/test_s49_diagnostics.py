"""TEST ONLY forensic boundaries: no cloud, credentials or real model."""

import json
from unittest.mock import Mock, patch

import pytest
from s37_gcp.config import InferenceError, Settings
from s37_gcp.transport import HttpTransport
from s39_p.storage import unseal
from s41_p.supervision import attempt
from s48.governance import verify_snapshot
from s49.diagnostics import Journal, failure, verify
from test_s49 import child_closes_ipc, child_exits_without_ipc, env  # noqa: F401

from aries.contracts import ContractError


@pytest.mark.parametrize(
    "scenario,code,last",
    [
        ("connect", "TRANSPORT_FAILED", "connect"),
        ("timeout", "READ_TIMEOUT", "request_sent"),
        ("http", "HTTP_FORBIDDEN", "response_headers"),
        ("json", "INVALID_JSON", "response_body"),
        ("read", "READ_TIMEOUT", "response_headers"),
        ("ok", None, "response_body"),
    ],
)
def test_http_observations_actual_transport(env, tmp_path, scenario, code, last):  # noqa: F811
    key = tmp_path / "key"
    key.write_text("a" * 64)
    key.chmod(0o600)
    journal = Journal(tmp_path / "data" / "diagnostics", "0" * 64)
    connection = Mock()
    response = connection.getresponse.return_value
    response.status = 403 if scenario == "http" else 200
    response.getheader.return_value = "application/json"
    response.read.return_value = b"bad" if scenario == "json" else b'{"status":"ok"}'
    if scenario == "connect":
        connection.connect.side_effect = OSError("Bearer SECRET")
    if scenario == "timeout":
        connection.getresponse.side_effect = TimeoutError("SECRET")
    if scenario == "read":
        response.read.side_effect = TimeoutError("SECRET")
    with patch("s37_gcp.transport.http.client.HTTPConnection", return_value=connection):
        transport = HttpTransport(Settings(), key, observer=journal.emit)
        if code:
            with pytest.raises(InferenceError) as caught:
                transport.request("POST", "/v1/chat/completions", {"test": "private"})
            assert caught.value.code == code
        else:
            assert transport.request("POST", "/v1/chat/completions", {}).payload == {"status": "ok"}
    journal.close()
    assert verify(journal.directory)["integrity"] == "VERIFIED"
    rows = [unseal(journal.directory / n) for n in journal.names]
    assert rows[-1]["stage"] == last
    assert "SECRET" not in json.dumps(rows) and "private" not in json.dumps(rows)
    connection.close.assert_called_once()


@pytest.mark.parametrize("target,exitcode", [(child_exits_without_ipc, 7), (child_closes_ipc, 0)])
def test_spawn_exit_and_pipe_failure_preserved(env, tmp_path, target, exitcode):  # noqa: F811
    doc, *_ = env
    journal = Journal(tmp_path / "data" / "events", "0" * 64)
    with pytest.raises(InferenceError, match="WORKER_FAILED"):
        attempt(
            verify_snapshot(doc),
            mode="SIMULATED",
            key_file=None,
            scenario="standard",
            timeout=5,
            guard=lambda: None,
            worker_target=target,
            on_diagnostic=journal.emit,
        )
    journal.close()
    rows = [unseal(journal.directory / n) for n in journal.names]
    exit_row = next(e for e in rows if e["stage"] == "worker_exit")
    # Parent cleanup may terminate a child that closed the Pipe but has not exited yet.
    assert exit_row["exitcode"] == exitcode or exit_row["cancelled_by_parent"]
    assert any(e.get("code") == "WORKER_FAILED" for e in rows)


def test_secret_and_unknown_message_not_retained(env, tmp_path):  # noqa: F811
    journal = Journal(tmp_path / "data" / "events", "0" * 64)
    journal.emit(
        {
            "stage": "executor_error",
            **failure(ContractError("Bearer private-token")),
            "payload": "secret",
            "authorization": "secret",
            "traceback": "secret",
        }
    )
    journal.close()
    text = (journal.directory / "000000.json").read_text()
    assert all(s not in text for s in ("private-token", "secret", "Bearer", "traceback"))
    assert unseal(journal.directory / "000000.json")["code"] == "UNCLASSIFIED_ERROR"
    path = journal.directory / "000000.json"
    path.write_text(path.read_text().replace("executor_error", "parser_error"))
    with pytest.raises(ContractError):
        verify(journal.directory)


def test_supervisor_gate_failure_preserved_and_child_cleaned(env, tmp_path):  # noqa: F811
    import multiprocessing

    from test_s49 import slow_worker

    doc, *_ = env
    journal = Journal(tmp_path / "data" / "gate-events", "0" * 64)
    calls = 0

    def guard():
        nonlocal calls
        calls += 1
        if calls > 1:
            raise ContractError("GUEST_ARTIFACT_CHANGED")

    with pytest.raises(ContractError, match="GUEST_ARTIFACT_CHANGED"):
        attempt(
            verify_snapshot(doc),
            mode="SIMULATED",
            key_file=None,
            scenario="standard",
            timeout=5,
            guard=guard,
            worker_target=slow_worker,
            on_diagnostic=journal.emit,
        )
    journal.close()
    events = [unseal(journal.directory / n) for n in journal.names]
    assert any(
        e["stage"] == "supervisor_gate" and e["code"] == "GUEST_ARTIFACT_CHANGED" for e in events
    )
    assert any(e["stage"] == "worker_exit" for e in events)
    assert not multiprocessing.active_children()


def test_worker_deadline_preserved(env, tmp_path):  # noqa: F811
    from test_s49 import slow_worker

    doc, *_ = env
    journal = Journal(tmp_path / "data" / "timeout-events", "0" * 64)
    with pytest.raises(InferenceError, match="ATTEMPT_DEADLINE"):
        attempt(
            verify_snapshot(doc),
            mode="SIMULATED",
            key_file=None,
            scenario="standard",
            timeout=0.1,
            guard=lambda: None,
            worker_target=slow_worker,
            on_diagnostic=journal.emit,
        )
    journal.close()
    events = [unseal(journal.directory / n) for n in journal.names]
    assert any(e.get("code") == "ATTEMPT_DEADLINE" for e in events)
    assert any(e.get("cancelled_by_parent") for e in events)


def token_proof():
    """Authorial test proof; never operational authorization or real tokenization."""
    from s49.generative_tokens import COUNTER_SCHEMA, expected_counter_identity

    return {
        "schema": "s49-exact-token-preflight-v1",
        "payload_sha256": "1" * 64,
        "prompt_tokens": 3699,
        "output_reserve_tokens": 1024,
        "context_tokens": 32768,
        "session_tokens_before": 0,
        "counter": expected_counter_identity(),
        "counter_evidence": {
            "schema": COUNTER_SCHEMA,
            "payload_sha256": "1" * 64,
            "rendered_prompt_sha256": "2" * 64,
            "template_date_utc": "2026-11-04",
            "prompt_tokens": 3699,
            "tokenization_only": True,
            "raw_streams_persisted": False,
            "reasoning_persisted": False,
        },
        "status": "PASS",
    }


def test_token_preflight_journal_reopen_and_sanitization(env, tmp_path):  # noqa: F811
    from aries.preprocessing.contracts import fingerprint

    journal = Journal(tmp_path / "data" / "tokens", "0" * 64)
    proof = token_proof()
    journal.emit({"stage": "token_preflight", "evidence": proof, "payload": "SECRET"})
    journal.close()
    row = unseal(journal.directory / "000000.json")
    assert row["evidence"] == proof
    assert row["evidence_sha256"] == fingerprint(proof)
    assert "SECRET" not in (journal.directory / "000000.json").read_text()
    assert verify(journal.directory, "0" * 64)["integrity"] == "VERIFIED"


@pytest.mark.parametrize(
    "change",
    [
        {"prompt_tokens": True},
        {"prompt_tokens": 31745},
        {"session_tokens_before": 60000},
        {"output_reserve_tokens": 2048},
        {"context_tokens": 65536},
        {"payload_sha256": "secret"},
        {"status": "FAIL"},
        {"prompt": "SECRET"},
        {"counter_evidence": None},
    ],
)
def test_invalid_token_evidence_fails_before_write(env, tmp_path, change):  # noqa: F811
    journal = Journal(tmp_path / "data" / "tokens", "0" * 64)
    with pytest.raises(ContractError):
        journal.emit({"stage": "token_preflight", "evidence": token_proof() | change})
    assert not journal.names


def test_token_evidence_semantic_tampering_resealed(env, tmp_path):  # noqa: F811
    from s39_p.storage import hashes, seal

    journal = Journal(tmp_path / "data" / "tokens", "0" * 64)
    journal.emit({"stage": "token_preflight", "evidence": token_proof()})
    journal.close()
    row = unseal(journal.directory / "000000.json")
    row["evidence"]["counter_evidence"]["prompt_tokens"] += 1
    (journal.directory / "000000.json").write_text(json.dumps(seal(row)))
    receipt = {"schema": row["schema"], "files": hashes(journal.directory, journal.names)}
    (journal.directory / "receipt.json").write_text(json.dumps(seal(receipt)))
    with pytest.raises(ContractError, match="INVALID_TOKEN_PREFLIGHT_EVIDENCE"):
        verify(journal.directory)


def test_unknown_stage_explicit_failure_and_historical_events(env, tmp_path):  # noqa: F811
    journal = Journal(tmp_path / "data" / "legacy", "0" * 64)
    with pytest.raises(ContractError, match="INVALID_DIAGNOSTIC_STAGE") as caught:
        journal.emit({"stage": "unknown"})
    assert failure(caught.value)["code"] == "INVALID_DIAGNOSTIC_STAGE"
    journal.emit({"stage": "executor_error", "code": "UNCLASSIFIED_ERROR"})
    journal.emit({"stage": "graph_persisted"})
    journal.close()
    assert verify(journal.directory)["events"] == 2


def test_live_pretransport_token_journal_and_single_transport_failure(env, tmp_path):  # noqa: F811
    from s49.executor import LiveExecutor
    from s49.protocol import request
    from test_s49 import reference_context

    doc = verify_snapshot(env[0])
    journal = Journal(tmp_path / "data" / "live-boundary", "0" * 64)
    preflight = Mock()
    preflight.check.return_value = token_proof()
    executor = LiveExecutor(
        tmp_path / "absent-key",
        lambda: None,
        timeout=185,
        max_calls=3,
        max_total_tokens=60000,
        diagnostics=journal,
        token_preflight=preflight,
    )
    with patch("s49.executor.attempt", return_value={"error": "TRANSPORT_FAILED"}) as transport:
        with pytest.raises(InferenceError, match="TRANSPORT_FAILED"):
            executor.invoke(request("classification", doc, reference_context(), {}), doc)
    transport.assert_called_once()
    assert executor.calls == 1 and executor.tokens == 0
    journal.close()
    rows = [unseal(journal.directory / name) for name in journal.names]
    assert [row["stage"] for row in rows] == [
        "token_preflight",
        "attempt_started",
        "executor_error",
    ]
    assert verify(journal.directory)["integrity"] == "VERIFIED"


@pytest.mark.parametrize(
    "content,consumed,code",
    [
        ("x" * 16001, 0, "S49_PROMPT_BUDGET"),
        ("界" * 11000, 0, "S49_TOKEN_RESERVE_REQUIRED"),
        ("x", 60000, "S49_CALL_OR_TOKEN_LIMIT"),
        ("x", 59000, "S49_TOKEN_RESERVE_REQUIRED"),
    ],
)
def test_live_limits_before_transport(env, tmp_path, content, consumed, code):  # noqa: F811
    from s49.executor import LiveExecutor

    executor = LiveExecutor(
        tmp_path / "absent", lambda: None, timeout=185, max_calls=3, max_total_tokens=60000
    )
    executor.tokens = consumed
    with patch("s49.executor.attempt") as transport:
        with pytest.raises(ContractError, match=code):
            executor.invoke(
                {
                    "agent": "classification",
                    "messages": [
                        {"role": "user", "content": content},
                    ],
                },
                verify_snapshot(env[0]),
            )
    transport.assert_not_called()
    assert executor.calls == 0


def test_token_evidence_hash_and_stage_binding(env, tmp_path):  # noqa: F811
    from s39_p.storage import hashes, seal

    journal = Journal(tmp_path / "data" / "tokens", "0" * 64)
    journal.emit({"stage": "token_preflight", "evidence": token_proof()})
    journal.close()
    row = unseal(journal.directory / "000000.json")
    for change in ({"evidence_sha256": "0" * 64}, {"stage": "graph_persisted"}):
        (journal.directory / "000000.json").write_text(json.dumps(seal(row | change)))
        receipt = {"schema": row["schema"], "files": hashes(journal.directory, journal.names)}
        (journal.directory / "receipt.json").write_text(json.dumps(seal(receipt)))
        with pytest.raises(ContractError):
            verify(journal.directory)

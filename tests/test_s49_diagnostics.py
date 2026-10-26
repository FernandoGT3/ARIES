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

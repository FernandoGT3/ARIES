"""Synthetic local feedback; no agents, external endpoints or human participation."""

import hashlib
import json
import secrets
import sqlite3
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from http.client import HTTPResponse
from pathlib import Path
from types import SimpleNamespace

import pytest
from demo.s50_b import core
from demo.s50_b.core import Auth, Feedback, Store
from demo.s50_b.server import Handler
from test_demo_ui import _pair

from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "ROOT", tmp_path)
    directory = tmp_path / "feedback"
    directory.mkdir(mode=0o700)
    auth_path = tmp_path / "auth.json"
    token = secrets.token_urlsafe(32)
    auth_path.write_text(
        json.dumps(
            {
                "schema": "s50-local-auth-v1",
                "operators": {"TEST_ONLY_OPERATOR": hashlib.sha256(token.encode()).hexdigest()},
            }
        )
    )
    auth_path.chmod(0o600)
    source = tmp_path / "source"
    source.mkdir()
    (source / "receipt.json").write_text("authorial fixture receipt")
    (source / "result.json").write_text("authorial fixture result")
    view = {
        "source_kind": "FUNCTIONAL_BATCH",
        "query_identity": "a" * 64,
        "presentation_sha256": "b" * 64,
        "batch": {"batch_id": "test-batch", "plan_sha256": "c" * 64},
        "document": {
            "identity": {"document_id": "test", "document_version": "v1"},
            "validity": {
                "content_redacted": False,
                "contract_validated": True,
                "alert_authorized": False,
            },
            "evidence": [{"evidence_id": "d" * 64}],
        },
    }

    def document(query):
        if query != "a" * 64:
            raise ContractError("S50_DOCUMENT_NOT_FOUND")
        return deepcopy(view)

    origin = {
        "documents": [
            {
                "identity": deepcopy(view["document"]["identity"]),
                "bundle_sha256": "e" * 64,
                "agents": {
                    "classification": {"result_sha256": "1" * 64},
                    "extraction": {"result_sha256": "2" * 64},
                    "summarization": {"result_sha256": "3" * 64},
                },
            }
        ]
    }

    def rows(value):
        assert value is origin
        return [("a" * 64, origin["documents"][0])]

    adapter = SimpleNamespace(output=source, document=document, _reopen=lambda: origin, _rows=rows)
    service = Feedback(
        {"FUNCTIONAL_BATCH": adapter}, Store(directory), Auth(auth_path), test_only=True
    )
    return service, "Bearer " + token, view


def payload(service, bearer):
    ctx = service.context(bearer, "FUNCTIONAL_BATCH", "a" * 64)
    return {
        "ticket": ctx["ticket"],
        "signature": ctx["signature"],
        "request_id": "synthetic_request_0001",
        "decision": "INCONCLUSIVE",
        "rationale": "Synthetic TEST_ONLY decision, no scientific assessment.",
        "evidence_ids": ["d" * 64],
        "supersedes": None,
    }


def test_record_reopen_correct_and_idempotency(setup):
    service, bearer, _ = setup
    request = payload(service, bearer)
    first = service.submit(bearer, request)
    assert service.submit(bearer, request) == first
    assert first["operator"] == "TEST_ONLY_OPERATOR"
    assert first["provenance"] == "TEST_ONLY" and not first["alert_authorized"]
    request.update(
        request_id="synthetic_request_0002", supersedes=first["event_sha256"], decision="CONTEST"
    )
    second = service.submit(bearer, request)
    assert second["previous"] == first["event_sha256"]
    assert Store(service.store.directory).reopen() == [first, second]
    assert len(service.context(bearer, "FUNCTIONAL_BATCH", "a" * 64)["history"]) == 2


def test_binding_is_complete_and_derived_from_reopened_source(setup):
    service, bearer, view = setup
    binding = service.context(bearer, "FUNCTIONAL_BATCH", "a" * 64)["ticket"]["binding"]
    assert binding == {
        "source": "FUNCTIONAL_BATCH",
        "query_identity": "a" * 64,
        "identity": {"document_id": "test", "document_version": "v1"},
        "batch": {"batch_id": "test-batch", "plan_sha256": "c" * 64},
        "bundle_sha256": "e" * 64,
        "result_sha256": fingerprint(service.sources["FUNCTIONAL_BATCH"]._reopen()),
        "result_file_sha256": hashlib.sha256(b"authorial fixture result").hexdigest(),
        "agent_result_sha256": {
            "classification": "1" * 64,
            "extraction": "2" * 64,
            "summarization": "3" * 64,
        },
        "view_sha256": fingerprint(view),
        "receipt_sha256": hashlib.sha256(b"authorial fixture receipt").hexdigest(),
        "presentation_sha256": "b" * 64,
        "feedback_software": core.software(),
        "feedback_contract": "s50-human-feedback-v1",
        "evidence_ids": ["d" * 64],
    }


@pytest.mark.parametrize(
    "change",
    [
        {"operator": "forged"},
        {"reviewer_id": "forged"},
        {"decision": "OUTBREAK_CONFIRMED"},
        {"evidence_ids": ["e" * 64]},
        {"rationale": "secret\ncontrol"},
        {"rationale": "x" * 2001},
        {"request_id": "short"},
        {"supersedes": "e" * 64},
    ],
)
def test_invalid_request(setup, change):
    service, bearer, _ = setup
    request = payload(service, bearer)
    request.update(change)
    with pytest.raises(ContractError):
        service.submit(bearer, request)
    assert service.store.reopen() == []


def test_auth_disabled_invalid_revoked(setup):
    service, bearer, _ = setup
    with pytest.raises(ContractError, match="UNAUTHENTICATED"):
        service.context("Bearer " + "x" * 43, "FUNCTIONAL_BATCH", "a" * 64)
    request = payload(service, bearer)
    service.auth = None
    with pytest.raises(ContractError, match="DISABLED"):
        service.submit(bearer, request)


@pytest.mark.parametrize("change", ["id", "expires", "operator", "signature"])
def test_signed_observation_cannot_target_another_view(setup, change):
    service, bearer, _ = setup
    request = payload(service, bearer)
    if change == "id":
        request["ticket"]["binding"]["query_identity"] = "f" * 64
    elif change == "signature":
        request["signature"] = "f" * 64
    else:
        request["ticket"][change] = 0 if change == "expires" else "forged"
    with pytest.raises(ContractError, match="TICKET"):
        service.submit(bearer, request)


@pytest.mark.parametrize(
    "change",
    ["version", "receipt", "result", "bundle", "agent", "redacted", "rights", "tampered"],
)
def test_source_reopened_and_stale_rights_rejected(setup, change):
    service, bearer, view = setup
    request = payload(service, bearer)
    if change == "version":
        view["document"]["identity"]["document_version"] = "v2"
    elif change == "receipt":
        (service.sources["FUNCTIONAL_BATCH"].output / "receipt.json").write_text("changed")
    elif change == "result":
        (service.sources["FUNCTIONAL_BATCH"].output / "result.json").write_text("changed")
    elif change == "bundle":
        service.sources["FUNCTIONAL_BATCH"]._reopen()["documents"][0]["bundle_sha256"] = "f" * 64
    elif change == "agent":
        service.sources["FUNCTIONAL_BATCH"]._reopen()["documents"][0]["agents"]["extraction"][
            "result_sha256"
        ] = "f" * 64
    elif change == "redacted":
        view["document"]["validity"]["content_redacted"] = True
    elif change == "rights":
        view["document"]["validity"]["contract_validated"] = False
    else:

        def reject(query):
            raise ContractError("BUNDLE_TAMPERED")

        service.sources["FUNCTIONAL_BATCH"].document = reject
    with pytest.raises(ContractError):
        service.submit(bearer, request)
    assert service.store.reopen() == []


def test_missing_document(setup):
    service, bearer, _ = setup
    with pytest.raises(ContractError, match="NOT_FOUND"):
        service.context(bearer, "FUNCTIONAL_BATCH", "f" * 64)


def test_concurrency_and_conflict(setup):
    service, bearer, _ = setup
    request = payload(service, bearer)
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(lambda _: service.submit(bearer, request), range(2)))
    assert results[0] == results[1] and len(service.store.reopen()) == 1
    request["rationale"] = "different"
    with pytest.raises(ContractError, match="IDEMPOTENCY"):
        service.submit(bearer, request)
    request["request_id"] = "another_request_0002"
    with pytest.raises(ContractError, match="REVISION_CONFLICT"):
        service.submit(bearer, request)


def test_sidecar_vanishing_between_check_and_stat_is_absent(setup, monkeypatch):
    """Journal apagado por outra transação entre exists() e stat() não é erro."""
    service, bearer, _ = setup
    service.submit(bearer, payload(service, bearer))
    journal = Path(str(service.store.path) + "-journal")
    journal.write_bytes(b"")
    journal.chmod(0o600)
    original = core.private

    def vanishing(path, **kwargs):
        if str(path).endswith("-journal"):
            journal.unlink()  # outra transação termina exatamente aqui
        return original(path, **kwargs)

    monkeypatch.setattr(core, "private", vanishing)
    with service.store.connect(readonly=True) as db:
        assert db.execute("SELECT count(*) FROM events").fetchone()[0] == 1
    monkeypatch.setattr(core, "private", original)
    # Um auxiliar presente continua sujeito a todas as regras de privacidade.
    journal.write_bytes(b"")
    journal.chmod(0o644)
    with pytest.raises(ContractError, match="S50B_MODE"):
        with service.store.connect(readonly=True):
            pass
    journal.unlink()


def test_rollback_append_only_and_tamper(setup):
    service, bearer, _ = setup
    first = service.submit(bearer, payload(service, bearer))
    with pytest.raises(RuntimeError):
        with service.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("INSERT INTO events VALUES (2, 'x', 'x', '{}')")
            raise RuntimeError("interrupted before commit")
    assert service.store.reopen() == [first]
    with service.store.connect() as db:
        with pytest.raises(sqlite3.IntegrityError, match="APPEND_ONLY"):
            db.execute("DELETE FROM events")
        with pytest.raises(sqlite3.IntegrityError, match="APPEND_ONLY"):
            db.execute("UPDATE events SET request_id='forbidden'")
        db.execute("DROP TRIGGER no_UPDATE")  # Simulate an attacker with filesystem access.
        bad = {**first, "rationale": "tampered"}
        db.execute("UPDATE events SET payload=?", (json.dumps(bad),))
        db.execute(core.trigger_sql("UPDATE"))
    with pytest.raises(ContractError, match="HASH"):
        service.store.reopen()


def test_missing_append_only_trigger_is_rejected(setup):
    service, bearer, _ = setup
    service.submit(bearer, payload(service, bearer))
    with service.store.connect() as db:
        db.execute("DROP TRIGGER no_DELETE")
    with pytest.raises(ContractError, match="DATABASE_SCHEMA"):
        service.store.reopen()


def test_private_paths(setup, tmp_path):
    service, _, _ = setup
    link = tmp_path / "link"
    link.symlink_to(service.store.directory, target_is_directory=True)
    with pytest.raises(ContractError, match="PATH"):
        Store(link)
    service.store.path.chmod(0o644)
    with pytest.raises(ContractError, match="MODE"):
        service.store.reopen()


def test_software_identity():
    assert len(core.software()) == 64
    assert fingerprint({"schema": core.SCHEMA})


def http(service, bearer, method, path, body=None, headers=None):
    content = json.dumps(body).encode() if body is not None else b""
    fields = {
        "Host": "127.0.0.1:8767",
        "Origin": "http://127.0.0.1:8767",
        "Authorization": bearer,
        "X-ARIES-Feedback": "1",
        "Content-Type": "application/json",
        "Content-Length": str(len(content)),
    }
    fields.update(headers or {})
    raw = f"{method} {path} HTTP/1.0\r\n" + "".join(f"{k}: {v}\r\n" for k, v in fields.items())
    with _pair() as (client, peer):
        client.sendall(raw.encode() + b"\r\n" + content)
        Handler(peer, ("127.0.0.1", 9000), SimpleNamespace(service=service, server_port=8767))
        response = HTTPResponse(client)
        response.begin()
        return response.status, json.loads(response.read())


def test_http_authenticated_roundtrip(setup):
    service, bearer, _ = setup
    status, ctx = http(
        service, bearer, "GET", "/feedback/context?source=FUNCTIONAL_BATCH&id=" + "a" * 64
    )
    assert status == 200
    request = payload(service, bearer)
    request.update(ticket=ctx["ticket"], signature=ctx["signature"])
    status, event = http(service, bearer, "POST", "/feedback/events", request)
    assert status == 200 and event["operator"] == "TEST_ONLY_OPERATOR"


@pytest.mark.parametrize(
    "headers",
    [
        {"Origin": "https://evil.invalid"},
        {"Origin": "null"},
        {"Sec-Fetch-Site": "cross-site"},
        {"Host": "evil.invalid"},
        {"Cookie": "ambient=1"},
        {"X-ARIES-Feedback": "0"},
        {"Content-Type": "text/plain"},
        {"Authorization": "Bearer forged"},
    ],
)
def test_http_rejects_browser_attacks(setup, headers):
    service, bearer, _ = setup
    status, _ = http(service, bearer, "POST", "/feedback/events", payload(service, bearer), headers)
    assert status in (403, 409)
    assert not service.store.reopen()


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/feedback/events"),
        ("POST", "/feedback/context"),
        ("GET", "/feedback/context?source=FUNCTIONAL_BATCH&id=" + "a" * 64 + "&extra=1"),
        (
            "GET",
            "/feedback/context?source=FUNCTIONAL_BATCH&source=PROSPECTIVE_BATCH&id=" + "a" * 64,
        ),
        ("GET", "/feedback/context/extra?source=FUNCTIONAL_BATCH&id=" + "a" * 64),
        ("GET", "/feedback/%63ontext?source=FUNCTIONAL_BATCH&id=" + "a" * 64),
        ("PUT", "/feedback/events"),
    ],
)
def test_http_rejects_wrong_method_similar_route_and_extra_parameters(setup, method, path):
    service, bearer, _ = setup
    body = payload(service, bearer) if method != "GET" else None
    status, _ = http(service, bearer, method, path, body)
    assert status == 409
    assert not service.store.reopen()


def test_http_disabled_without_auth_configuration(setup):
    service, bearer, _ = setup
    service.auth = None
    status, result = http(
        service,
        bearer,
        "GET",
        "/feedback/context?source=FUNCTIONAL_BATCH&id=" + "a" * 64,
    )
    assert status == 403 and result == {"error": "S50B_DISABLED"}


def test_expiry_and_revocation(setup, monkeypatch):
    service, bearer, _ = setup
    request = payload(service, bearer)
    monkeypatch.setattr(core.time, "time", lambda: request["ticket"]["expires"] + 1)
    with pytest.raises(ContractError, match="TICKET"):
        service.submit(bearer, request)
    assert service.auth is not None
    service.auth.path.write_text(
        json.dumps({"schema": "s50-local-auth-v1", "operators": {"ANOTHER_OPERATOR": "a" * 64}})
    )
    with pytest.raises(ContractError, match="UNAUTHENTICATED"):
        service.submit(bearer, request)


def test_distinct_concurrent_submissions_have_one_head(setup):
    service, bearer, _ = setup
    first = service.submit(bearer, payload(service, bearer))
    request = payload(service, bearer)
    request["supersedes"] = first["event_sha256"]

    def send(number):
        try:
            return service.submit(
                bearer,
                {
                    **request,
                    "request_id": f"synthetic_parallel_{number}",
                    "rationale": f"Synthetic correction {number}",
                },
            )
        except ContractError as error:
            return str(error)

    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(send, (1, 2)))
    assert sum(isinstance(v, dict) for v in results) == 1
    assert "S50B_REVISION_CONFLICT" in results
    assert len(service.store.reopen()) == 2


def test_process_death_rolls_back_and_read_does_not_create(setup, tmp_path):
    service, bearer, _ = setup
    first = service.submit(bearer, payload(service, bearer))
    program = """
import os, sqlite3, sys
db = sqlite3.connect(sys.argv[1])
db.execute('BEGIN IMMEDIATE')
db.execute("INSERT INTO events VALUES (2, 'x', 'x', '{}')")
os._exit(7)
"""
    run = subprocess.run([sys.executable, "-c", program, str(service.store.path)], check=False)
    assert run.returncode == 7
    # Opening the writer recovers SQLite's hot journal; no event is fabricated.
    assert Store(service.store.directory).reopen() == [first]
    assert Store.read(service.store.directory) == [first]
    empty = tmp_path / "empty"
    empty.mkdir(mode=0o700)
    with pytest.raises(FileNotFoundError):
        Store.read(empty)
    assert list(empty.iterdir()) == []


def test_empty_existing_database_is_not_silently_reinitialized(setup):
    service, _, _ = setup
    service.store.path.write_bytes(b"")
    with pytest.raises(ContractError, match="DATABASE_INCOMPLETE"):
        Store(service.store.directory)


def test_history_cannot_expose_withdrawn_support_ids(setup):
    service, bearer, view = setup
    request = payload(service, bearer)
    request["evidence_ids"] = []
    service.submit(bearer, request)
    view["document"]["evidence"] = []
    with pytest.raises(ContractError, match="HISTORY_RIGHTS_CHANGED"):
        service.context(bearer, "FUNCTIONAL_BATCH", "a" * 64)

"""A09-P3: fila consultiva read-only sobre a saída A09-P2 de pacotes autorais.

Os pacotes C0/C1-v2 vêm dos produtores canônicos com executor autoral (fixture S51),
sem modelo, rede, porta fixa ou GCP; a saída A09-P2 é derivada uma vez e depois só
consultada. Nenhum artefato real do E23 é lido por esta suíte.
"""

import json
import sys
from datetime import timedelta
from hashlib import sha256
from http.client import HTTPResponse
from pathlib import Path
from types import SimpleNamespace

import pytest

# Raiz do repositório: `demo.*` também sob `pytest` direto (CI), não só `python -m`.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))

from a09_consultative.derived import RECORD_FILES, derive, persist
from a09_consultative.sources import C0, C1V2, Sources
from demo.a09 import presentation as a09_presentation
from demo.a09.presentation import AREAS, A09Presentation, _ordered
from demo.s38 import server
from demo.s51.presentation import C0Presentation
from s39_p.storage import save, unseal
from test_demo_ui import _pair
from test_s51_portal import forbid_processing
from test_s51_portal_c1v2 import authored_corpus as authored_corpus
from test_s51_portal_c1v2 import packages as packages
from test_s51_portal_c1v2 import request_data as request_data
from test_s51_portal_c1v2 import v2 as v2

from aries.contracts import ContractError
from aries.prioritization.baseline import ConservativePrioritizer

LABELS = ("risco alto", "surto confirmado", "alerta urgente", "high risk")


@pytest.fixture
def derived(packages):
    p = packages
    sources = Sources(p.corpus, p.sha, p.c0, p.batch, p.ledger, p.manifest)
    output = p.root / "a09-p2"
    package = persist(derive(sources, lambda: p.now), output, sources)
    return SimpleNamespace(
        p=p,
        sources=sources,
        output=output,
        manifest=package["receipt"]["manifest_sha256"],
        package=package,
    )


def view(d, *, at=None, manifest=None):
    when = at or d.p.now
    return A09Presentation(d.output, d.sources, manifest or d.manifest, clock=lambda: when)


def forbid_derivation(monkeypatch):
    forbid_processing(monkeypatch)

    def forbidden(*args, **kwargs):
        pytest.fail("A09-P3 derivou, recalculou ou gravou")

    monkeypatch.setattr(ConservativePrioritizer, "assess", forbidden)
    monkeypatch.setattr("aries.prioritization.policy.decide", forbidden)
    monkeypatch.setattr("a09_consultative.derived.derive", forbidden)
    monkeypatch.setattr("a09_consultative.derived.persist", forbidden)
    monkeypatch.setattr("a09_consultative.policy.evaluate", forbidden)
    monkeypatch.setattr("s39_p.storage.save", forbidden)
    monkeypatch.setattr("a09_consultative.derived.save", forbidden)


def snapshot(*roots):
    files = {}
    for root in roots:
        paths = [root] if root.is_file() else sorted(x for x in root.rglob("*") if x.is_file())
        files.update({str(x): sha256(x.read_bytes()).hexdigest() for x in paths})
    return files


def call(adapter, path, *, host="127.0.0.1:8766"):
    with _pair() as (client, peer):
        client.settimeout(10)
        client.sendall(f"GET {path} HTTP/1.0\r\nHost: {host}\r\n\r\n".encode())
        instance = SimpleNamespace(
            adapters={}, s50_adapters={}, s51_adapters={}, a09_adapter=adapter, server_port=8766
        )
        server.Handler(peer, ("127.0.0.1", 1), instance)
        response = HTTPResponse(client)
        response.begin()
        return response.status, dict(response.headers), response.read()


def test_queue_reads_p2_without_processing_or_writing(derived, monkeypatch):
    d, p = derived, derived.p
    before = snapshot(d.output, p.corpus, p.c0, p.batch, p.ledger)
    listing = sorted(x.name for x in p.root.iterdir())
    forbid_derivation(monkeypatch)
    a09 = view(d)
    overview = a09.overview()
    counts = d.package["manifest.json"]["counts"]
    assert overview["documents"] == 23 and overview["assessments"] == 46
    assert overview["s34_assessments"] == counts["s34_assessments"]
    assert sum(overview["areas"].values()) == 46
    for condition in (C0, C1V2):
        summary = overview["conditions"][condition]
        assert summary["assessments"] == 23
        assert summary["routing"] == counts["conditions"][condition]["routing"]
        assert summary["review_recorded"] == 0
    assert overview["conditions"][C1V2]["s34_scored"] == 0
    assert overview["validity"]["derived"] is True
    assert overview["validity"]["part_of_condition"] is False
    assert overview["validity"]["alert_authorized"] is False
    # Fila por condição: grupos particionam os registros; S34 só em C0.
    records = {c: d.package[RECORD_FILES[c]]["records"] for c in (C0, C1V2)}
    for condition in (C0, C1V2):
        queue = a09.queue(condition)
        assert queue["condition"] == condition
        assert [i["rank"] for i in queue["items"]] == list(range(1, 24))
        grouped = [x for g in queue["groups"].values() for x in g["s34"] + g["unscored"]]
        assert sorted(grouped) == sorted(r["record_id"] for r in records[condition])
        for item in queue["items"]:
            assert item["area"] in AREAS
            assert {
                "REQUIRED": "REVIEW",
                "NOT_DETERMINED": "TECHNICAL",
                "NOT_INDICATED": "NOT_INDICATED",
            }[item["review_indication"]] == item["area"]
            assert item["review_performed"] == "NOT_OBSERVED"
        if condition == C1V2:
            assert all(i["score"] is None for i in queue["items"])
            assert all(not g["s34"] for g in queue["groups"].values())
    # Navegação: identidade S51 do registro é a mesma da projeção S51 na posição.
    s51 = C0Presentation(p.c0, p.corpus, p.sha, clock=lambda: p.now).overview()
    s51_ids = {item["rank"]: item["query_identity"] for item in s51["items"]}
    queue = a09.queue(C0)
    assert all(i["s51_query_identity"] == s51_ids[i["rank"]] for i in queue["items"])
    first = queue["items"][0]
    detail = a09.document(C0, first["record_id"])
    assert detail["query_identity"] == first["record_id"]
    assert detail["assessment"]["alert_authorized"] is False
    assert detail["assessment"]["review"]["performed"] == "NOT_OBSERVED"
    for ref in detail["assessment"]["support"]["references"]:
        assert (ref["evidence_id"] is not None) is (ref["status"] == "AVAILABLE")
    assert a09.document(C1V2, first["record_id"]) is None  # registro de outra condição
    # Nenhum texto documental, caminho privado ou rótulo alarmista nas respostas.
    texts = [
        row["prepared"]["prepared_text"][:60]
        for row in unseal(p.corpus / "corpus.json")["request"]["candidates"]
        if row["prepared"].get("prepared_text")
    ]
    dumped = json.dumps([overview, a09.queue(C1V2), detail], ensure_ascii=False)
    assert not any(text in dumped for text in texts)
    assert str(p.root) not in dumped and "/data/" not in dumped
    assert not any(label in dumped.lower() for label in LABELS)
    assert snapshot(d.output, p.corpus, p.c0, p.batch, p.ledger) == before
    assert sorted(x.name for x in p.root.iterdir()) == listing


def test_s34_order_follows_s34_rule_and_unscored_uses_rank():
    def record(record_id, rank, score, prepared):
        return {
            "record_id": record_id,
            "rank": rank,
            "prepared_id": prepared,
            "assessment": {"score": score},
        }

    rows = [
        record("a", 4, 1, "p4"),
        record("b", 2, 2, "p9"),
        record("c", 3, 1, "p1"),
        record("d", 1, None, "p0"),
        record("e", 7, None, "p2"),
        record("f", 5, 0, "p3"),
    ]
    scored, unscored = _ordered(rows)
    assert scored == ["b", "c", "a", "f"]  # score decrescente, desempate por prepared_id
    assert unscored == ["d", "e"]  # posição E23, nunca misturado ao S34


def test_fail_closed_on_manifest_pin_and_tampering(derived):
    d = derived
    with pytest.raises(ContractError, match="A09P3_MANIFEST_MISMATCH"):
        view(d, manifest="0" * 64).overview()
    target = d.output / RECORD_FILES[C1V2]
    value = unseal(target)
    value["records"][0]["assessment"]["score"] = 1
    target.unlink()
    save(target, value)
    with pytest.raises(ContractError):
        view(d).queue(C1V2)
    status, headers, body = call(view(d), "/api/a09/overview")
    assert status == 409 and headers["Cache-Control"] == "no-store"
    message = json.loads(body)
    assert message["state"] == "VALIDATION_BLOCKED"
    assert str(d.p.root) not in body.decode()


def test_current_rights_are_rechecked_on_every_query(derived, monkeypatch):
    d, p = derived, derived.p
    late = p.now + timedelta(hours=2)  # autorizações autorais expiram em 1 h
    with pytest.raises(ContractError):
        view(d, at=late).overview()
    status, _, body = call(view(d, at=late), "/api/a09/queue?condition=C0")
    assert status == 409 and b"record_id" not in body
    import demo.s51.c1v2 as c1v2_module
    import demo.s51.presentation as presentation_module

    original = presentation_module.display_state
    first = unseal(p.c0 / "results.json")["rows"][0]["candidate_id"]

    def revoked(row, now):
        if row["candidate"]["example_id"] == first:
            return "REDACTED", "RIGHTS_REVOKED"
        return original(row, now)

    monkeypatch.setattr(presentation_module, "display_state", revoked)
    monkeypatch.setattr(c1v2_module, "display_state", revoked)
    a09 = view(d)
    item = a09.queue(C0)["items"][0]
    assert (item["candidate_id"], item["display_state"]) == (first, "REDACTED")
    detail = a09.document(C0, item["record_id"])
    support = detail["assessment"]["support"]
    assert detail["record"]["derived_display_state"] == "DISPLAYABLE"
    assert support["status"] == "REDACTED" and support["events"] == []
    assert all(r["evidence_id"] is None and r["target_id"] is None for r in support["references"])


def test_routes_validate_parameters_and_availability(derived):
    a09 = view(derived)
    record = a09.queue(C0)["items"][0]["record_id"]
    cases = [
        ("/api/a09/overview", 200),
        ("/api/a09/queue?condition=C0", 200),
        (f"/api/a09/document?condition=C0&id={record}", 200),
        (f"/api/a09/document?condition=C1-v2&id={record}", 404),
        ("/api/a09/queue?condition=C1-v3", 400),
        ("/api/a09/queue?condition=X", 400),
        ("/api/a09/queue", 400),
        ("/api/a09/overview?condition=C0", 400),
        ("/api/a09/queue?condition=C0&condition=C1-v2", 400),
        ("/api/a09/document?condition=C0&id=../data", 400),
        ("/api/a09/document?condition=C0&id=ABC", 400),
        ("/api/a09/document?condition=C0", 400),
        ("/api/a09/queue?condition=C0&path=/etc", 400),
    ]
    for path, expected in cases:
        status, headers, body = call(a09, path)
        assert status == expected, (path, status, body)
        assert headers["Cache-Control"] == "no-store"
    assert call(None, "/api/a09/overview")[0] == 503
    assert call(a09, "/api/a09/overview", host="localhost:8766")[0] == 403
    status, _, body = call(a09, "/api/a09/queue?condition=C1-v2")
    payload = json.loads(body)
    assert payload["condition"] == "C1-v2"
    assert all(item["score"] is None for item in payload["items"])


def test_presentation_imports_only_read_only_interfaces():
    source = Path(a09_presentation.__file__).read_text(encoding="utf-8")
    for forbidden in (
        "derive(",
        "persist(",
        "evaluate(",
        "ConservativePrioritizer",
        "save(",
        "subprocess",
        "socket",
        "urllib",
        "s51_b_c1v3",
    ):
        assert forbidden not in source, forbidden

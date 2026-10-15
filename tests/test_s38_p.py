"""Consulta S38 com contratos reais, entradas autorais e bloqueio de análise."""

import json
import sys
from dataclasses import replace
from http.client import HTTPResponse
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from test_demo_ui import _pair
from test_demo_ui import bundle as bundle_fixture
from test_demo_ui import context as context_fixture
from test_s37_p import admitted as admitted_fixture
from test_s37_p import make_plan

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from demo.s38 import server
from demo.s38.presentation import KINDS, Presentation
from s37_p import query, synthetic, workflow

from aries.contracts import ContractError
from aries.functional_classification import admit

bundle = bundle_fixture
context = context_fixture
admitted = admitted_fixture


@pytest.fixture
def prospective(admitted):
    out = admitted[2] / "result"
    workflow.run(make_plan(admitted), out)
    return out


def request(paths, path, method="GET", headers=()):
    with _pair() as (client, peer):
        client.settimeout(10)
        lines = [f"{method} {path} HTTP/1.0", *headers]
        if not any(h.lower().startswith("host:") for h in headers):
            lines.append("Host: 127.0.0.1:8766")
        client.sendall(("\r\n".join(lines) + "\r\n\r\n").encode())
        adapters = {k: Presentation(k, p) for k, p in paths.items()}
        server.Handler(peer, ("127.0.0.1", 1), SimpleNamespace(adapters=adapters, server_port=8766))
        response = HTTPResponse(client, method=method)
        response.begin()
        return response.status, dict(response.headers), response.read()


def forbid_analysis(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Consulta executou análise")

    for component, method in (
        (workflow.Preprocessor, "prepare"),
        (workflow.RuleBaselineClassifier, "classify"),
        (workflow.RuleExtractor, "extract"),
        (workflow.ExtractiveBaseline, "summarize"),
        (workflow.ConservativePrioritizer, "assess"),
    ):
        monkeypatch.setattr(component, method, forbidden)


def test_both_modes_readonly(bundle, prospective, monkeypatch):
    forbid_analysis(monkeypatch)
    for kind, path, count in ((KINDS[0], bundle[0], 3), (KINDS[1], prospective, 6)):
        adapter = Presentation(kind, path)
        result = adapter.overview()
        assert result["summary"]["documents"] == count
        assert result["bundle_kind"] == kind
        assert result["queue"]["alert_authorized"] is False
        assert all(r["alert_authorized"] is False for r in result["queue"]["review_items"])
        for item in result["items"]:
            detail = adapter.document(item["query_identity"])
            assert detail["analysis"]["document_version"] == item["document_version"]
            assert len(detail["analysis"]["stages"]) == 5
        status, headers, body = request({kind: path}, "/api/overview?kind=" + kind)
        assert status == 200 and json.loads(body) == result
        assert headers["Cache-Control"] == "no-store"
    assert result["summary"]["labels"] == {"relevant": 2, "irrelevant": 1, "abstained": 3}
    assert result["summary"]["scores"] == {"0": 4, "1": 2, "2": 0}


def test_all_evidence_is_literal(prospective, monkeypatch):
    rows, _ = query.reopen(prospective)
    forbid_analysis(monkeypatch)
    adapter = Presentation(KINDS[1], prospective)
    count = 0
    for row in rows:
        for stage, step in (
            ("classification", "classification"),
            ("mentions", "extraction"),
            ("events", "extraction"),
            ("summarization", "summarization"),
        ):
            payload = row["analysis"]["stages"][step]["result"]
            for index, candidate in enumerate(
                payload[stage if step == "extraction" else "evidence"]
            ):
                result = adapter.evidence(row["selection_key"], stage, index)
                span = result["evidence"]
                assert result["text"] == row["prepared"][span["field"]][span["start"] : span["end"]]
                assert result["qualifiers"] == candidate
                assert result["prepared_id"] == row["prepared"]["prepared_id"]
                count += 1
    assert count == 16


def test_preparation_failure_and_absence(admitted, monkeypatch):
    plan = make_plan(admitted)
    out = admitted[2] / "failed"
    with patch.object(workflow.Preprocessor, "prepare", side_effect=ContractError("synthetic")):
        workflow.run(plan, out)
    forbid_analysis(monkeypatch)
    result = Presentation(KINDS[1], out).overview()
    assert result["summary"]["error_count"] == 6
    for item in result["items"]:
        assert item["prepared_id"] is None and item["score"] is None
        assert item["classification_decision"] is None
        assert item["stages"]["preparation"] == "FAILED"
        assert item["stages"]["classification"] == "SKIPPED"


def test_versions_never_collide(admitted):
    w, _, tmp = admitted
    raw = synthetic.document(1, synthetic.CASES[0][0])
    revised = replace(raw, document_version="authored-v2", original_text="Synthetic revised text.")
    admit(w, revised, *synthetic.rights(revised), set())
    out = tmp / "versions"
    workflow.run(make_plan(admitted), out)
    adapter = Presentation(KINDS[1], out)
    items = [r for r in adapter.overview()["items"] if r["document_id"] == raw.document_id]
    assert len(items) == 2 and len({r["query_identity"] for r in items}) == 2
    assert {
        adapter.document(r["query_identity"])["analysis"]["document_version"] for r in items
    } == {"authored-v1", "authored-v2"}


@pytest.mark.parametrize(
    "change", ["rights", "output", "software", "manifest", "receipt", "symlink"]
)
def test_revalidation_fails_without_partial_content(prospective, admitted, change):
    adapter = Presentation(KINDS[1], prospective)
    assert adapter.overview()["summary"]["documents"] == 6
    if change == "rights":
        path = next((admitted[0] / "items").glob("*.json"))
        value = json.loads(path.read_text())
        value["permission"]["internal_display"] = False
    elif change == "software":
        path = prospective / "receipt.json"
        value = json.loads(path.read_text())
        value["software"] = {}
    elif change == "symlink":
        path = prospective / "results.json"
        moved = prospective / "copy.json"
        path.rename(moved)
        path.symlink_to(moved)
        value = None
    else:
        path = (
            prospective
            / {"output": "results.json", "manifest": "manifest.json", "receipt": "receipt.json"}[
                change
            ]
        )
        value = {}
    if value is not None:
        path.write_text(json.dumps(value))
    status, _, body = request({KINDS[1]: prospective}, "/api/overview?kind=" + KINDS[1])
    assert status in {409, 503}
    assert set(json.loads(body)) == {"state", "message"}
    assert str(prospective).encode() not in body


@pytest.mark.parametrize(
    "path,status",
    [
        ("/api/overview?kind=unknown", 400),
        ("/api/overview", 400),
        ("/api/overview?kind=HISTORICAL_S35&kind=PROSPECTIVE_S37", 400),
        ("/api/document?kind=PROSPECTIVE_S37&id=../secret", 400),
        ("/api/overview?kind=PROSPECTIVE_S37&path=/tmp", 400),
        ("/../../.env", 404),
        ("/api/evidence?kind=PROSPECTIVE_S37&id=x&stage=unknown&index=0", 400),
    ],
)
def test_routes(path, status):
    assert request({KINDS[1]: Path("missing")}, path)[0] == status


@pytest.mark.parametrize(
    "headers",
    [
        ("Host: localhost:8766",),
        ("Origin: null",),
        ("Origin: https://external.example",),
        ("Sec-Fetch-Site: cross-site",),
        ("Host: 127.0.0.1:8766", "Host: evil"),
    ],
)
def test_origins(headers):
    status, response, _ = request({}, "/", headers=headers)
    assert status == 403 and "Access-Control-Allow-Origin" not in response


@pytest.mark.parametrize("method", ["POST", "PUT", "DELETE", "PATCH", "OPTIONS"])
def test_writes(method):
    assert request({}, "/", method)[0] == 501


def test_paths_and_adapter(tmp_path):
    with pytest.raises(ContractError):
        Presentation("auto", tmp_path)
    alias = tmp_path / "alias"
    alias.symlink_to(tmp_path)
    for path in (alias, tmp_path / ".." / tmp_path.name):
        with pytest.raises(ContractError):
            Presentation(KINDS[0], path).checked()


def test_unicode_offsets_and_no_evidence(admitted):
    w, _, tmp = admitted
    raw = synthetic.document(99, "🧬 Café. Antibiotic resistance was not detected in Brazil.")
    admit(w, raw, *synthetic.rights(raw), set())
    out = tmp / "unicode"
    workflow.run(make_plan(admitted), out)
    adapter = Presentation(KINDS[1], out)
    items = adapter.overview()["items"]
    item = next(r for r in items if r["document_id"] == raw.document_id)
    result = adapter.evidence(item["query_identity"], "mentions", 0)
    assert result["text"] == "Antibiotic resistance"
    assert result["evidence"]["start"] == 8
    assert result["evidence"]["end"] == 29
    absent = next(r for r in items if r["summary"] == "TEXT_UNAVAILABLE")
    assert absent["classification_decision"] == "abstained" and absent["score"] == 0
    with pytest.raises(ContractError, match="EVIDENCE_NOT_FOUND"):
        adapter.evidence(absent["query_identity"], "summarization", 0)


def test_shared_assets_and_local_server():
    for path in ("/", "/base.js", "/s38.js", "/styles.css"):
        status, headers, content = request({}, path)
        assert status == 200 and content
        assert "default-src 'none'" in headers["Content-Security-Policy"]
    assert "load();" not in server.asset("/base.js")[0].decode().splitlines()[-1]
    assert b"innerHTML" not in server.asset("/s38.js")[0]
    with server.DemoServer({}, 0) as service:
        assert service.server_address[0] == "127.0.0.1"
    assert service.socket.fileno() == -1

"""S36: transporte local por socketpair; nenhuma conexão TCP externa na suíte."""

import importlib.util
import json
import socket
from contextlib import contextmanager
from http.client import HTTPResponse
from pathlib import Path
from threading import Thread
from types import SimpleNamespace

import pytest
from test_extraction import context as context_fixture
from test_extraction import hashes

from aries.functional_pipeline import workflow

context = context_fixture
spec = importlib.util.spec_from_file_location(
    "demo_s36", Path(__file__).parents[1] / "demo/s36/server.py"
)
demo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(demo)


@pytest.fixture
def bundle(context):
    w, h, rid, tmp = context
    out = tmp / "bundle"
    workflow.run(w, rid, h, out)
    return out, w, h


def request(bundle, path="/", method="GET", headers=()):
    with _pair() as (client, peer):
        client.settimeout(3)
        lines = [f"{method} {path} HTTP/1.0", *headers]
        if not any(h.lower().startswith("host:") for h in headers):
            lines.append("Host: 127.0.0.1:8765")
        client.sendall(("\r\n".join(lines) + "\r\n\r\n").encode())
        demo.Handler(peer, ("127.0.0.1", 1), SimpleNamespace(bundle=bundle, server_port=8765))
        response = HTTPResponse(client, method=method)
        response.begin()
        return response.status, dict(response.headers), response.read()


@contextmanager
def _pair():
    client, peer = socket.socketpair()
    try:
        yield client, peer
    finally:
        client.close()
        peer.close()


def test_local_start_stop():
    with demo.DemoServer(Path("missing"), 0) as server:
        assert server.server_address[0] == "127.0.0.1"
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
        thread.start()
        server.shutdown()
        thread.join(timeout=2)
        assert not thread.is_alive()
    assert server.socket.fileno() == -1


def test_overview_details_evidence_queue_and_readonly(bundle, monkeypatch, capsys):
    out, w, h = bundle
    before = hashes(h), hashes(out)

    def forbidden(*args, **kwargs):
        raise AssertionError("Análise proibida durante consulta")

    for cls, method in (
        (workflow.Preprocessor, "prepare"),
        (workflow.RuleBaselineClassifier, "classify"),
        (workflow.RuleExtractor, "extract"),
        (workflow.ExtractiveBaseline, "summarize"),
        (workflow.ConservativePrioritizer, "assess"),
    ):
        monkeypatch.setattr(cls, method, forbidden)
    status, headers, body = request(out, "/api/overview")
    assert status == 200 and headers["Cache-Control"] == "no-store"
    overview = json.loads(body)
    assert overview["summary"]["documents"] == 3
    assert len(overview["queue"]["review_items"]) == 1
    assert overview["queue"]["alert_authorized"] is False
    for item in overview["items"]:
        status, _, body = request(out, "/api/document?id=" + item["document_id"])
        assert status == 200
        detail = json.loads(body)
        assert set(detail["stages"]) == set(workflow.STAGES)
        assert detail["source"]["original_url"].startswith("https://")
    relevant = next(i for i in overview["items"] if i["label"] == "relevant")
    status, _, body = request(
        out, f"/api/evidence?id={relevant['document_id']}&stage=mentions&index=0"
    )
    evidence = json.loads(body)
    assert status == 200 and evidence["category"] == "resistance"
    assert evidence["text"] == "Antimicrobial resistance"
    assert evidence["used_by_priority"] is True
    assert evidence["context"]["selected"] == evidence["text"]
    assert (hashes(h), hashes(out)) == before
    assert capsys.readouterr().out == capsys.readouterr().err == ""


@pytest.mark.parametrize(
    "path,status",
    [
        ("/api/document?id=unknown", 404),
        ("/api/evidence?id=functional-0&stage=mentions&index=999", 404),
        ("/api/evidence?id=functional-0&stage=mentions&index=-1", 400),
        ("/api/evidence?id=functional-0&stage=private&index=0", 400),
        ("/api/document?id=../../.env", 400),
        ("/api/document?id=a&id=b", 400),
        ("/api/document", 400),
        ("/api/overview?bundle=/private", 400),
        ("/../data/results.json", 404),
        ("/%2e%2e/.env", 404),
    ],
)
def test_invalid_parameters_and_no_filesystem_routes(bundle, path, status):
    assert request(bundle[0], path)[0] == status


@pytest.mark.parametrize(
    "headers",
    [
        ("Host: attacker.example",),
        ("Host: localhost:8765",),
        ("Host: 127.0.0.1:8765", "Host: attacker.example"),
        ("Origin: https://attacker.example",),
        ("Origin: null",),
        ("Sec-Fetch-Site: cross-site",),
    ],
)
def test_host_origin_rejected_before_query(bundle, monkeypatch, headers):
    monkeypatch.setattr(demo.query, "inspect", lambda *_: pytest.fail("consulta indevida"))
    status, response, _ = request(bundle[0], "/api/overview", headers=headers)
    assert status == 403 and "Access-Control-Allow-Origin" not in response


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE", "OPTIONS"])
def test_no_write_methods(bundle, method):
    before = hashes(bundle[0])
    status, headers, _ = request(bundle[0], "/api/document?id=functional-0", method)
    assert status == 501 and headers["Cache-Control"] == "no-store"
    assert hashes(bundle[0]) == before


@pytest.mark.parametrize("kind", ["rights", "output", "software", "missing"])
def test_invalid_bundle_releases_no_partial_content(bundle, kind):
    out, w, _ = bundle
    if kind == "rights":
        item = next((w / "items").glob("*.json"))
        data = json.loads(item.read_text())
        data["permission"]["internal_display"] = False
        item.write_text(json.dumps(data))
    elif kind == "output":
        (out / "results.json").write_text('{"items":[]}')
    elif kind == "software":
        path = out / "receipt.json"
        data = json.loads(path.read_text())
        data["software"] = {}
        path.write_text(json.dumps(data))
    else:
        out = out / "missing"
    status, _, body = request(out, "/api/overview")
    assert status in {409, 503}
    result = json.loads(body)
    assert set(result) == {"state", "message"}
    assert b"Antimicrobial" not in body and str(w).encode() not in body


def test_failed_stage_distinct_from_no_extraction(context, monkeypatch):
    w, h, rid, tmp = context
    good = tmp / "good"
    workflow.run(w, rid, h, good)
    view = json.loads(request(good, "/api/overview")[2])
    assert any(
        i["extraction"] == "NO_SUPPORTED_EXTRACTION" and i["score"] == 0 for i in view["items"]
    )

    def fail(*args, **kwargs):
        raise workflow.ExtractionError()

    monkeypatch.setattr(workflow.RuleExtractor, "extract", fail)
    bad = tmp / "bad"
    workflow.run(w, rid, h, bad)
    view = json.loads(request(bad, "/api/overview")[2])
    assert view["summary"]["error_count"] == 3
    assert all(i["score"] is None and i["stages"]["extraction"] == "FAILED" for i in view["items"])


@pytest.mark.parametrize(
    "url",
    [
        "javascript:alert(1)",
        "data:text/html,a",
        "https://user:pass@host.test",
        "https://host.test/\npath",
        "https://host.test\\@bad.test",
        "//host.test",
    ],
)
def test_unsafe_external_urls(url):
    assert demo.safe_url(url) is None


def test_safe_assets_and_head(bundle):
    for path in ("/", "/app.js", "/styles.css"):
        status, headers, body = request(bundle[0], path)
        assert status == 200 and body
        assert "script-src 'self'" in headers["Content-Security-Policy"]
        assert headers["Referrer-Policy"] == "no-referrer"
    status, _, body = request(bundle[0], "/", "HEAD")
    assert status == 200 and body == b""
    javascript = (demo.STATIC / "app.js").read_text()
    assert "textContent" in javascript
    assert "innerHTML" not in javascript and "insertAdjacentHTML" not in javascript


def test_unicode_context_uses_canonical_offsets(monkeypatch):
    # Um caractere fora do BMP vale um ponto de código Python, dois UTF-16 no navegador.
    monkeypatch.setattr(
        demo,
        "document",
        lambda *_: {
            "stages": {
                "extraction": {
                    "result": {
                        "mentions": [
                            {"category": "resistance", "rule_id": "rule", "mention_id": "m"}
                        ]
                    }
                },
                "prioritization": {
                    "result": {
                        "decision": {
                            "reason_code": "reason",
                            "mention_ids": ["m"],
                            "event_reviews": [],
                        }
                    }
                },
                "summarization": {
                    "result": {
                        "evidence": [
                            {
                                "text": "🧪 AMR.",
                                "span": {"field": "prepared_text", "start": 0, "end": 6},
                            }
                        ]
                    }
                },
            }
        },
    )
    monkeypatch.setattr(
        demo.query,
        "show",
        lambda *a, **k: {
            "text": "AMR",
            "evidence": {"field": "prepared_text", "start": 2, "end": 5},
        },
    )
    result = demo.evidence(Path("unused"), "id", "mentions", 0)
    assert result["context"] == {
        "before": "🧪 ",
        "selected": "AMR",
        "after": ".",
        "span": {"field": "prepared_text", "start": 0, "end": 6},
    }

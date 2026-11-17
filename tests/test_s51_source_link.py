"""D3-F1: URL original no detalhe S51, enriquecida fora da assinatura A09-P2.

Corpus autoral e C0 da fixture ``package`` (test_s51_portal); sem rede, modelo ou GCP.
O registro real do E23 só é lido, em modo somente leitura, quando ``data/`` existe.
"""

import json
import sys
from datetime import timedelta
from http.client import HTTPResponse
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))

import demo.s51.source_link as source_link
from demo.s38 import server
from demo.s51.source_link import SourceLinks, safe_url
from test_demo_ui import _pair
from test_s51_a import request_data as request_data
from test_s51_a_v2 import v2 as v2
from test_s51_portal import adapter, forbid_processing
from test_s51_portal import package as package

from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint


def _source(package, candidate_id):
    corpus = __import__("s51_a.corpus", fromlist=["reopen"]).reopen(package.corpus)
    return next(
        row
        for row in corpus["request"]["candidates"]
        if row["candidate"]["example_id"] == candidate_id
    )


def _detail(package, *, at=None, index=1):
    view = adapter(package, at=at)
    item = view.overview()["items"][index]
    return item, view.document(item["query_identity"])


def test_safe_url_accepts_only_recorded_absolute_http_urls():
    for value in ("https://example.test/a?b=1#c", "http://example.test/", "HTTPS://Example.test/x"):
        assert safe_url(value) == value  # devolvida exatamente como gravada
    for value in (
        None,
        "",
        123,
        "javascript:alert(1)",
        "data:text/html,x",
        "file:///etc/passwd",
        "ftp://example.test/",
        "/relative/path",
        "https:///missing-host",
        "https://user:pw@example.test/",
        "https://user@example.test/",
        "https://example.test/a b",
        "https://example.test/\nx",
        "https://example.test/" + "a" * 2048,
        "https://[::1/",
    ):
        assert safe_url(value) is None, value


def test_displayable_detail_gains_the_recorded_url_and_keeps_identity(package, monkeypatch):
    forbid_processing(monkeypatch)
    item, detail = _detail(package)
    links = SourceLinks(package.corpus, package.sha, clock=lambda: package.now)
    enriched = links.enrich(detail)
    identity = enriched["document"]["identity"]
    raw = _source(package, item["candidate_id"])["raw"]
    assert identity["original_url"] == raw["original_url"]
    assert {k: v for k, v in identity.items() if k != "original_url"} == detail["document"][
        "identity"
    ]
    assert {k: v for k, v in enriched.items() if k != "document"} == {
        k: v for k, v in detail.items() if k != "document"
    }
    assert "original_url" not in detail["document"]["identity"]  # entrada não é mutada
    assert enriched["document"]["display"]["state"] == "DISPLAYABLE"


def test_redacted_or_currently_expired_documents_never_get_a_url(package):
    later = package.now + timedelta(minutes=45)  # ``package.first`` expira em 30 min
    view = adapter(package, at=later)
    item = next(i for i in view.overview()["items"] if i["candidate_id"] == package.first)
    redacted = view.document(item["query_identity"])
    links = SourceLinks(package.corpus, package.sha, clock=lambda: later)
    assert links.enrich(redacted) == redacted
    assert "original_url" not in redacted["document"]["identity"]
    # Projeção exibível, mas o direito corrente do enriquecimento já expirou.
    _, detail = _detail(package)
    view_now = adapter(package)
    first = next(i for i in view_now.overview()["items"] if i["candidate_id"] == package.first)
    displayable = view_now.document(first["query_identity"])
    assert displayable["document"]["display"]["state"] == "DISPLAYABLE"
    assert "original_url" not in links.enrich(displayable)["document"]["identity"]


def test_revoked_rights_absent_or_unsafe_urls_are_omitted(package, monkeypatch):
    _, detail = _detail(package)
    links = SourceLinks(package.corpus, package.sha, clock=lambda: package.now)
    with monkeypatch.context() as patched:
        patched.setattr(
            source_link, "display_state", lambda row, now: ("REDACTED", "RIGHTS_REVOKED")
        )
        assert "original_url" not in links.enrich(detail)["document"]["identity"]
    module = __import__("s51_a.corpus", fromlist=["reopen"])
    original = module.reopen
    for value in (None, "", "javascript:alert(1)", "https://user:pw@example.test/"):

        def reopen(path, value=value):
            corpus = original(path)
            for row in corpus["request"]["candidates"]:
                row["raw"]["original_url"] = value
            return corpus

        monkeypatch.setattr(module, "reopen", reopen)
        changed = SourceLinks(
            package.corpus, fingerprint(reopen(package.corpus)), clock=lambda: package.now
        )
        assert "original_url" not in changed.enrich(detail)["document"]["identity"], value
    monkeypatch.setattr(module, "reopen", original)


def test_identity_binding_and_corpus_identity_are_enforced(package):
    _, detail = _detail(package)
    links = SourceLinks(package.corpus, package.sha, clock=lambda: package.now)
    for field in (
        "candidate_id",
        "document_id",
        "document_version",
        "prepared_id",
        "prepared_sha256",
    ):
        forged = json.loads(json.dumps(detail))
        forged["document"]["identity"][field] = "0" * 64
        assert "original_url" not in links.enrich(forged)["document"]["identity"], field
    with pytest.raises(ContractError, match="S51_CORPUS_IDENTITY_MISMATCH"):
        SourceLinks(package.corpus, "0" * 64, clock=lambda: package.now).enrich(detail)
    for malformed in ({}, {"document": None}, {"document": {"identity": None, "display": {}}}):
        assert links.enrich(malformed) == malformed


def _request(adapters, links, path):
    with _pair() as (client, peer):
        client.settimeout(10)
        client.sendall(f"GET {path} HTTP/1.0\r\nHost: 127.0.0.1:8766\r\n\r\n".encode())
        instance = SimpleNamespace(
            adapters={},
            s50_adapters={},
            s51_adapters=adapters,
            source_links=links,
            server_port=8766,
        )
        server.Handler(peer, ("127.0.0.1", 1), instance)
        response = HTTPResponse(client)
        response.begin()
        return response.status, response.read()


def test_server_adds_the_url_only_to_the_document_route(package):
    view = adapter(package, at=package.now)
    adapters = {"C0": view}
    links = SourceLinks(package.corpus, package.sha, clock=lambda: package.now)
    status, body = _request(adapters, links, "/api/s51/overview?condition=C0")
    overview = json.loads(body)
    assert status == 200 and "original_url" not in body.decode()
    identity = overview["items"][1]["query_identity"]
    status, body = _request(adapters, links, f"/api/s51/document?condition=C0&id={identity}")
    assert status == 200
    url = json.loads(body)["document"]["identity"]["original_url"]
    assert url.startswith("https://") and str(package.root) not in body.decode()
    status, body = _request(adapters, None, f"/api/s51/document?condition=C0&id={identity}")
    assert status == 200 and "original_url" not in json.loads(body)["document"]["identity"]
    status, _ = _request(adapters, links, "/api/s51/document?condition=C0&id=" + "0" * 64)
    assert status == 404


def test_enrichment_module_is_outside_the_a09_p2_signature():
    from a09_consultative.derived import implementation

    assert "demo/s51/source_link.py" not in implementation()
    assert "demo/s38/server.py" not in implementation()


REAL = Path(__file__).resolve().parents[1] / "data"
E23 = REAL / "s51-a-v2-enriched-e23-freeze-20261107-v1"
C0_REAL = REAL / "s51-protocol-a-deterministic-baseline-20261107-v1"
E23_SHA = "67009260c71c8417f5ab971d4efdcc8dc6e5c8dd33df623db46cf57b9f0f7c89"


@pytest.mark.skipif(
    not (E23.is_dir() and C0_REAL.is_dir()), reason="registros privados ausentes (CI)"
)
def test_real_c0_details_receive_their_recorded_urls_read_only(monkeypatch):
    from demo.s51.presentation import C0Presentation

    monkeypatch.chdir(REAL.parent)
    view = C0Presentation(C0_REAL, E23, E23_SHA)
    links = SourceLinks(E23, E23_SHA)
    corpus = __import__("s51_a.corpus", fromlist=["reopen"]).reopen(E23)
    raw = {r["candidate"]["example_id"]: r["raw"] for r in corpus["request"]["candidates"]}
    linked = 0
    for item in view.overview()["items"]:
        detail = links.enrich(view.document(item["query_identity"]))
        url = detail["document"]["identity"].get("original_url")
        if item["display_state"] == "DISPLAYABLE" and safe_url(
            raw[item["candidate_id"]]["original_url"]
        ):
            assert url == raw[item["candidate_id"]]["original_url"]
            linked += 1
        else:
            assert url is None
    assert linked >= 1

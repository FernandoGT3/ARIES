"""S51 portal: projeção read-only C0 sobre pacotes autorais; nenhum reprocessamento."""

import json
import sys
from datetime import timedelta
from http.client import HTTPResponse
from pathlib import Path
from types import SimpleNamespace

import pytest
from test_demo_ui import _pair

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))

from demo.s38 import server
from demo.s51 import presentation
from demo.s51.presentation import (
    PRESENTATION_VERSION,
    C0Presentation,
    display_state,
    implementation,
)
from s39_p.storage import save, unseal
from s51_a import corpus
from s51_b.adapter import execute_deterministic
from test_s51_a import request_data as request_data
from test_s51_a_v2 import approval_v2
from test_s51_a_v2 import v2 as v2
from test_s51_b import _auth

from aries.classification import RuleBaselineClassifier
from aries.contracts import ContractError
from aries.extraction.rules import RuleExtractor
from aries.preprocessing.contracts import fingerprint
from aries.summarization.baseline import ExtractiveBaseline


@pytest.fixture
def package(v2, tmp_path, monkeypatch):
    """Corpus autoral congelado e C0 executada uma vez pelo produtor canônico."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "data").mkdir(exist_ok=True)
    from datetime import datetime, timezone

    now = datetime.now(timezone.utc)
    for row in v2["candidates"]:
        row["valid_until"] = (now + timedelta(days=2)).isoformat()
    # Um documento selecionado expira antes da autorização de armazenamento.
    first = corpus.inspect(v2, now=now)["selected"][0]
    for row in v2["candidates"]:
        if row["candidate"]["example_id"] == first:
            row["valid_until"] = (now + timedelta(minutes=30)).isoformat()
    corpus_dir = tmp_path / "data" / "corpus"
    value = corpus.freeze(v2, approval_v2(v2), corpus_dir)
    results_dir = tmp_path / "data" / "c0"
    execute_deterministic(
        corpus_dir, fingerprint(value), _auth(value, now), results_dir, clock=lambda: now
    )
    return SimpleNamespace(
        corpus=corpus_dir,
        results=results_dir,
        sha=fingerprint(value),
        value=value,
        now=now,
        first=first,
        root=tmp_path,
    )


def adapter(package, *, at=None, **changes):
    values = {"results": package.results, "corpus": package.corpus, "corpus_sha256": package.sha}
    values.update(changes)
    when = at or package.now
    return C0Presentation(
        values["results"], values["corpus"], values["corpus_sha256"], clock=lambda: when
    )


def forbid_processing(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("S51 portal tentou reprocessar")

    monkeypatch.setattr(RuleBaselineClassifier, "classify", forbidden)
    monkeypatch.setattr(RuleExtractor, "extract", forbidden)
    monkeypatch.setattr(ExtractiveBaseline, "summarize", forbidden)
    monkeypatch.setattr("s51_b.adapter.execute_deterministic", forbidden)
    monkeypatch.setattr("s51_b.adapter._run_document", forbidden)
    monkeypatch.setattr("s51_b.adapter.prepare_llm_preflight", forbidden)
    monkeypatch.setattr("s51_a.corpus.freeze", forbidden)
    monkeypatch.setattr("urllib.request.urlopen", forbidden)
    for target in (
        "s49.executor.LiveExecutor.invoke",
        "s49.executor.SimulatedExecutor.invoke",
        "s48.embedding.Encoder.encode",
        "s48.retrieval.SemanticRetriever.retrieve",
        "s48.retrieval.build_index",
        "s42_m.graph.build_graph",
    ):
        try:
            monkeypatch.setattr(target, forbidden)
        except (AttributeError, ImportError):
            # Módulos opcionais ausentes não podem ser chamados pela projeção.
            pass


def request(adapters, path, *, configured=True):
    with _pair() as (client, peer):
        client.settimeout(10)
        client.sendall(f"GET {path} HTTP/1.0\r\nHost: 127.0.0.1:8766\r\n\r\n".encode())
        instance = SimpleNamespace(
            adapters={},
            s50_adapters={},
            s51_adapters=adapters if configured else {},
            server_port=8766,
        )
        server.Handler(peer, ("127.0.0.1", 1), instance)
        response = HTTPResponse(client)
        response.begin()
        return response.status, dict(response.headers), response.read()


def test_reopens_and_projects_without_processing(package, monkeypatch):
    forbid_processing(monkeypatch)
    view = adapter(package)
    overview = view.overview()
    persisted = unseal(package.results / "results.json")
    assert overview["presentation_version"] == PRESENTATION_VERSION
    assert overview["presentation_sha256"] == fingerprint(implementation())
    assert overview["condition"] == "C0"
    assert overview["condition_method"] == "RULE_BASELINE"
    assert overview["corpus_sha256"] == package.sha
    # Contagens vêm do pacote reaberto, não de constantes da projeção.
    assert overview["summary"] == persisted["summary"]
    assert overview["corpus"]["documents"] == len(persisted["rows"]) == 23
    assert sum(overview["corpus"]["categories"].values()) == 23
    assert overview["validity"]["scientific_evaluation"] == "NOT_PERFORMED"
    assert overview["validity"]["metrics"] is None
    assert overview["validity"]["alert_authorized"] is False
    assert overview["validity"]["rag"] == "NOT_EXECUTED"
    identities = [item["query_identity"] for item in overview["items"]]
    assert len(set(identities)) == 23
    assert [item["candidate_id"] for item in overview["items"]] == package.value["report"][
        "selected"
    ]
    mentions = events = spans = 0
    for item in overview["items"]:
        detail = view.document(item["query_identity"])
        assert detail["query_identity"] == item["query_identity"]
        document = detail["document"]
        stages = document["stages"]
        row = next(r for r in persisted["rows"] if r["candidate_id"] == item["candidate_id"])
        for name in ("A05", "A06", "A08"):
            assert stages[name]["status"] == row["stages"][name]["status"]
        content = document["content"]
        for evidence in document["evidence"]:
            span = evidence["span"]
            assert evidence["text"] == content[span["field"]][span["start"] : span["end"]]
        if stages["A06"]["result"]:
            mentions += len(stages["A06"]["result"]["mentions"])
            events += len(stages["A06"]["result"]["events"])
        if stages["A08"]["result"]:
            spans += len(stages["A08"]["result"]["evidence_ids"])
            ids = {e["evidence_id"] for e in document["evidence"]}
            assert set(stages["A08"]["result"]["evidence_ids"]) <= ids
        if stages["A05"]["status"] == "ABSTAINED":
            assert stages["A06"]["result"] is None and stages["A06"]["status"] == "SKIPPED"
    assert mentions == persisted["summary"]["mentions"]
    assert events == persisted["summary"]["candidate_events"]
    assert spans == persisted["summary"]["summary_evidence_spans"]


def test_responses_do_not_expose_private_material(package):
    view = adapter(package)
    overview = view.overview()
    detail = view.document(overview["items"][1]["query_identity"])
    for value in (overview, detail):
        text = json.dumps(value)
        assert str(package.root) not in text
        for forbidden in (
            "corpus_path",
            "approved_by",
            "rights_evidence",
            "rights_notes",
            "document_scope",
            "original_url",
            "aliases",
            "original_text",
            "metadata_json",
            "prompt",
            "duration_seconds",
        ):
            assert forbidden not in text


def test_server_endpoints_parameters_and_headers(package):
    view = adapter(package)
    adapters = {"C0": view}
    status, headers, body = request(adapters, "/api/s51/overview?condition=C0")
    assert status == 200 and headers["Cache-Control"] == "no-store"
    overview = json.loads(body)
    identity = overview["items"][1]["query_identity"]
    status, _, body = request(adapters, f"/api/s51/document?condition=C0&id={identity}")
    assert status == 200 and json.loads(body)["query_identity"] == identity
    for path, code in (
        ("/api/s51/overview", 400),
        ("/api/s51/overview?condition=C0&extra=1", 400),
        ("/api/s51/overview?condition=C0&condition=C0", 400),
        ("/api/s51/overview?condition=RULE_BASELINE", 400),
        ("/api/s51/overview?condition=C1", 400),
        ("/api/s51/overview?condition=C1-v3", 503),
        ("/api/s51/document?condition=C0&id=../etc", 400),
        ("/api/s51/document?condition=C0&id=" + "0" * 64, 404),
        (f"/api/s51/document?condition=C1-v2&id={identity}", 503),
        (f"/api/s51/evidence?condition=C0&id={identity}", 404),
        ("/api/s51/overview?condition=C0&path=/tmp", 400),
    ):
        status, _, body = request(adapters, path)
        assert status == code, path
        assert str(package.root) not in body.decode()
    status, _, body = request(adapters, "/api/s51/overview?condition=C0", configured=False)
    assert status == 503 and json.loads(body)["state"] == "S51_CONDITION_UNAVAILABLE"


def test_document_rights_expire_at_query_time(package):
    later = package.now + timedelta(minutes=45)
    view = adapter(package, at=later)
    overview = view.overview()
    item = next(i for i in overview["items"] if i["candidate_id"] == package.first)
    assert item["display_state"] == "REDACTED"
    assert item["display_reason"] == "RIGHTS_EXPIRED"
    assert item["title"] is None
    assert set(item["stages"]["A05"]) == {"status"}
    assert overview["availability"] == {"documents": 23, "displayable": 22, "redacted": 1}
    detail = view.document(item["query_identity"])["document"]
    assert detail["content"] is None
    assert detail["evidence"] == []
    assert all(stage["result"] is None for stage in detail["stages"].values())
    assert "attribution" not in detail["display"] and "source_name" not in detail["identity"]
    # O mesmo documento estava exibível antes da expiração.
    before = adapter(package).document(item["query_identity"])["document"]
    assert before["display"]["state"] == "DISPLAYABLE" and before["content"]


def test_expired_result_authorization_blocks_everything(package):
    view = adapter(package, at=package.now + timedelta(hours=2))
    with pytest.raises(ContractError, match="AUTHORIZATION_INACTIVE"):
        view.overview()
    status, _, body = request({"C0": view}, "/api/s51/overview?condition=C0")
    assert status == 409
    assert json.loads(body)["state"] == "VALIDATION_BLOCKED"


@pytest.mark.parametrize(
    "change, reason",
    [
        ("revoked", "RIGHTS_REVOKED"),
        ("purpose", "PURPOSE_INCOMPATIBLE"),
        ("display", "DISPLAY_NOT_GRANTED"),
        ("unknown", "DISPLAY_NOT_GRANTED"),
        ("expired", "RIGHTS_EXPIRED"),
    ],
)
def test_display_state_fails_closed(package, change, reason):
    from copy import deepcopy

    row = deepcopy(package.value["request"]["candidates"][0])
    if change == "revoked":
        row["revoked"] = True
    elif change == "purpose":
        row["purpose"] = "OTHER_PURPOSE"
    elif change == "display":
        row["candidate"]["rights"]["may_display_internal"] = False
    elif change == "unknown":
        row["candidate"]["rights"]["may_display_internal"] = None
    else:
        row["valid_until"] = (package.now - timedelta(seconds=1)).isoformat()
    assert display_state(row, package.now) == ("REDACTED", reason)


def _reseal(path, mutate):
    value = unseal(path)
    mutate(value)
    path.unlink()
    save(path, value)


@pytest.mark.parametrize(
    "failure",
    ["tampered", "missing", "producer", "corpus_identity", "corpus_path", "schema", "duplicate"],
)
def test_origin_failures_release_no_content(package, monkeypatch, failure):
    expected = package.sha
    corpus_dir = package.corpus
    if failure == "tampered":
        _reseal(
            package.results / "results.json",
            lambda v: v["rows"][0].__setitem__("content_sha256", "0" * 64),
        )
    elif failure == "missing":
        (package.results / "receipt.json").unlink()
    elif failure == "producer":
        monkeypatch.setattr("s51_b.adapter.implementation", lambda: {"other.py": "0" * 64})
    elif failure == "corpus_identity":
        expected = "1" * 64
    elif failure == "corpus_path":
        corpus_dir = package.root / "data" / "other-corpus"
    elif failure == "schema":
        monkeypatch.setattr(presentation, "RESULT_SCHEMA", "s51-other-results-v9")
    else:
        monkeypatch.setattr(presentation, "_query_identity", lambda value: "f" * 64)
    view = adapter(package, corpus=corpus_dir, corpus_sha256=expected)
    with pytest.raises(ContractError):
        view.overview()
    status, _, body = request({"C0": view}, "/api/s51/overview?condition=C0")
    assert status == 409
    assert set(json.loads(body)) == {"state", "message"}


def test_paths_and_identity_are_operator_configuration_only(package, tmp_path):
    link = tmp_path / "data" / "link"
    link.symlink_to(package.results)
    for results, sha in (
        (link, package.sha),
        (package.root / "data" / ".." / "data" / "c0", package.sha),
        (package.results, "not-a-sha"),
    ):
        with pytest.raises(ContractError):
            C0Presentation(results, package.corpus, sha)
    with pytest.raises(ContractError, match="QUERY_ID_INVALID"):
        adapter(package).document("../corpus.json")


def test_query_identity_binds_condition_and_document(package):
    view = adapter(package)
    items = view.overview()["items"]
    for item in items:
        assert (
            view.document(item["query_identity"])["document"]["identity"]["document_id"]
            == item["document_id"]
        )
    # A identidade de C0 é ligada à condição; outra condição nunca a resolve.
    monkey_condition = adapter(package)
    monkey_condition.condition = "C1"
    assert monkey_condition.document(items[0]["query_identity"]) is None


def test_stage_projection_preserves_abstention_skips_and_event_candidates():
    """Estados que a fixture autoral não produz são projetados sem reinterpretação."""
    document = SimpleNamespace(normalized_title="Title", prepared_text="No ESBL was detected here.")
    evidence = presentation._Evidence("a" * 64, document, ("normalized_title", "prepared_text"))
    abstained = C0Presentation._stage(
        "A05",
        {
            "status": "ABSTAINED",
            "reason": None,
            "result": {
                "decision": "abstained",
                "label": None,
                "reason_code": "AMBIGUOUS_SCOPE",
                "evidence": [],
            },
        },
        evidence,
        True,
    )
    assert abstained["result"]["label"] is None
    assert abstained["result"]["evidence_ids"] == []
    skipped = C0Presentation._stage(
        "A06",
        {"status": "SKIPPED", "reason": "A05_DID_NOT_FORWARD_RELEVANT", "result": None},
        evidence,
        True,
    )
    assert skipped == {
        "status": "SKIPPED",
        "reason": "A05_DID_NOT_FORWARD_RELEVANT",
        "result": None,
    }
    sanitized = C0Presentation._stage(
        "A08",
        {"status": "OPERATIONAL_ERROR", "reason": "boom /tmp/x", "result": None},
        evidence,
        True,
    )
    assert sanitized["reason"] == "UNSPECIFIED"
    span = {"field": "prepared_text", "start": 0, "end": 26}
    extraction = C0Presentation._stage(
        "A06",
        {
            "status": "SUCCEEDED",
            "reason": None,
            "result": {
                "state": "SUPPORTED_EXTRACTION",
                "mentions": [],
                "events": [
                    {
                        "event_id": "e1",
                        "event_type": "resistance_report",
                        "state": "TEXTUAL_CANDIDATE_NOT_CONFIRMED",
                        "negation": "NEGATED",
                        "uncertainty": "NONE",
                        "mention_ids": ["m1"],
                        "rule_id": "r",
                        "text": document.prepared_text,
                        "evidence": span,
                        "location_id": None,
                    }
                ],
            },
        },
        evidence,
        True,
    )
    event = extraction["result"]["events"][0]
    assert event["state"] == "TEXTUAL_CANDIDATE_NOT_CONFIRMED"
    assert event["negation"] == "NEGATED"
    assert "location_id" not in event and "text" not in event
    assert evidence.items[-1]["text"] == document.prepared_text
    with pytest.raises(ContractError, match="TEXT_MISMATCH"):
        evidence.add("A06", "mention", span, {"text": "different"})
    with pytest.raises(ContractError, match="SPAN_INVALID"):
        evidence.add("A06", "mention", {"field": "prepared_text", "start": 0, "end": 99}, {})
    redacted = C0Presentation._stage(
        "A05",
        {"status": "SUCCEEDED", "reason": None, "result": {"label": "relevant"}},
        evidence,
        False,
    )
    assert redacted["result"] is None

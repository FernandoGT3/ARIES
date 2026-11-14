"""S51 portal C1-v2: projeção read-only e comparação C0 × C1-v2 sobre lotes autorais.

O lote C1-v2 é produzido pelo produtor canônico com executor autoral (sem modelo,
rede ou GCP), incluindo respostas rejeitadas e um erro operacional. A projeção e a
comparação só reabrem, validam e selecionam campos.
"""

import json
import sys
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))

from demo.s51 import c1v2 as c1v2_module
from demo.s51.c1v2 import PRESENTATION_VERSION, C1V2Presentation, outcome, reason_code
from demo.s51.comparison import Comparison, cohen_kappa
from demo.s51.presentation import C0Presentation
from s39_p.storage import save, unseal
from s51_b.adapter import execute_deterministic
from test_s51_a import request_data as request_data
from test_s51_a_v2 import v2 as v2
from test_s51_b import _auth
from test_s51_b_c1 import authored_corpus as authored_corpus
from test_s51_b_c1_gcp_resumability import AuthoredLiveExecutor, _finalize, _run
from test_s51_portal import forbid_processing, request

from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint

#: Desfechos autorais por posição: (agente, tipo de falha).
FAILURES = {
    2: ("classification", "error"),
    4: ("extraction", "invalid"),
    6: ("summarization", "invalid"),
}


class MixedExecutor(AuthoredLiveExecutor):
    """Executor autoral; injeta resposta não JSON ou exceção em documentos escolhidos."""

    documents: dict[str, int] = {}

    def __init__(self, agent: str) -> None:
        super().__init__(agent)
        self.agent = agent

    def invoke(self, request_value: dict[str, Any], document: Any) -> Any:
        plan = FAILURES.get(self.documents.get(document.source_document_id, 0))
        if plan == (self.agent, "error"):
            raise RuntimeError("authored operational failure")
        value = super().invoke(request_value, document)
        if plan == (self.agent, "invalid"):
            return replace(value, final="not json")
        return value


@pytest.fixture
def packages(authored_corpus, monkeypatch):
    frozen, now, root = authored_corpus
    rows = {r["candidate"]["example_id"]: r for r in frozen["request"]["candidates"]}
    ranks = {
        rows[example_id]["prepared"]["source_document_id"]: rank
        for rank, example_id in enumerate(frozen["report"]["selected"], 1)
    }
    monkeypatch.setattr(MixedExecutor, "documents", ranks)
    monkeypatch.setattr("test_s51_b_c1_gcp_resumability.AuthoredLiveExecutor", MixedExecutor)
    batch, ledger = root / "c1v2-batch", root / "c1v2-ledger.sqlite"
    for index in range(1, 24):
        _, execution, paths = _run(frozen, now, root, batch, ledger, index)
        _finalize(frozen, batch, ledger, execution, paths, now)
    c0_dir = root / "c0"
    execute_deterministic(
        root / "corpus", fingerprint(frozen), _auth(frozen, now), c0_dir, clock=lambda: now
    )
    manifest = fingerprint(unseal(batch / "manifest.json"))
    return SimpleNamespace(
        frozen=frozen,
        now=now,
        root=root,
        batch=batch,
        ledger=ledger,
        c0=c0_dir,
        corpus=root / "corpus",
        sha=fingerprint(frozen),
        manifest=manifest,
    )


def c1(p, *, at=None, manifest=None):
    when = at or p.now
    return C1V2Presentation(
        p.batch, p.ledger, p.corpus, p.sha, manifest or p.manifest, clock=lambda: when
    )


def c0(p, *, at=None):
    when = at or p.now
    return C0Presentation(p.c0, p.corpus, p.sha, clock=lambda: when)


def test_c1v2_projection_comparison_and_server(packages, monkeypatch):
    forbid_processing(monkeypatch)
    for target in (
        "s51_b_c1.gcp_resumability.run_gcp_live_increment",
        "s51_b_c1.runner._run_document",
    ):
        monkeypatch.setattr(target, lambda *a, **k: pytest.fail("C1 reexecutado"))
    ledger_before = packages.ledger.read_bytes()
    view = c1(packages)
    overview = view.overview()
    assert overview["presentation_version"] == PRESENTATION_VERSION
    assert overview["condition"] == "C1-v2"
    assert overview["manifest_sha256"] == packages.manifest
    assert overview["execution"]["batch_status"] == "COMPLETE"
    assert overview["execution"]["sessions_terminated"] == 23
    summary = overview["summary"]
    # Contagens derivadas dos checkpoints selados, conferidas contra eles.
    checkpoints = sorted((packages.batch / "checkpoints").glob("*.json"))
    sealed = [unseal(path)["result"] for path in checkpoints]
    for name in ("A05", "A06", "A08"):
        expected: dict[str, int] = {}
        for row in sealed:
            status = row["stages"][name]["status"]
            expected[status] = expected.get(status, 0) + 1
        assert summary["stage_denominators"][name] == expected
    assert summary["outcomes"]["A05"]["OPERATIONAL_ERROR"] == 1
    assert summary["outcomes"]["A06"]["REJECTED"] == 1
    assert summary["outcomes"]["A08"]["REJECTED"] == 1
    assert summary["attempts"]["operational_error"] == 1
    assert summary["attempts"]["rejected"] == 2
    assert summary["tokens"]["output_usage_complete"] is False
    assert summary["metrics"] is None
    assert overview["validity"]["scientific_evaluation"] == "NOT_PERFORMED"
    assert overview["validity"]["rag"] == "NOT_EXECUTED"
    items = overview["items"]
    assert len({item["query_identity"] for item in items}) == 23
    by_rank = {item["rank"]: item for item in items}
    assert by_rank[2]["stages"]["A05"]["outcome"] == "OPERATIONAL_ERROR"
    assert by_rank[2]["stages"]["A05"]["stage_reason"] == "UNMAPPED_REASON"
    assert by_rank[2]["stages"]["A06"]["outcome"] == "SKIPPED_UPSTREAM_FAILURE"
    assert by_rank[1]["stages"]["A05"]["stage_reason"] is None
    assert isinstance(by_rank[1]["stages"]["A05"]["reason_code"], str)
    assert by_rank[4]["stages"]["A06"]["outcome"] == "REJECTED"
    assert by_rank[4]["stages"]["A06"]["stage_reason"] == "INVALID_JSON_RESPONSE"
    assert by_rank[4]["stages"]["A08"]["outcome"] == "SKIPPED_UPSTREAM_FAILURE"
    assert by_rank[6]["stages"]["A08"]["outcome"] == "REJECTED"
    # Detalhe: evidências literais e indicadores operacionais, sem payload.
    for item in items:
        detail = view.document(item["query_identity"])
        document = detail["document"]
        for evidence in document["evidence"]:
            span = evidence["span"]
            assert (
                evidence["text"] == document["content"][span["field"]][span["start"] : span["end"]]
            )
        text = json.dumps(detail)
        for forbidden in (
            str(packages.root),
            "approved_by",
            "request_sha256",
            "payload_sha256",
            "session_id",
            "runtime_evidence",
            "rights_notes",
            'prompt"',
        ):
            assert forbidden not in text
    error = view.document(by_rank[2]["query_identity"])["document"]["stages"]["A05"]
    assert error["operations"]["model_response"] is False
    assert error["operations"]["usage_recorded"] is False
    rejected = view.document(by_rank[4]["query_identity"])["document"]["stages"]["A06"]
    assert rejected["result"] is None and rejected["operations"]["model_response"] is True
    assert view.document("0" * 64) is None
    # Comparação pareada pelos resultados primários selados.
    comparison = Comparison(c0(packages), view).compare()
    assert comparison["pairing"] == {
        "documents": 23,
        "compared": 23,
        "redacted": 0,
        "keys": ["candidate_id", "prepared_id", "prepared_sha256", "content_sha256"],
        "exact": True,
    }
    crosstab = comparison["a05"]["crosstab"]
    assert sum(sum(row.values()) for row in crosstab.values()) == 23
    assert crosstab["relevant"]["error"] == 1
    assert comparison["a05"]["decided_pairs"] == 22
    assert comparison["metrics"] is None
    row2 = next(r for r in comparison["rows"] if r["rank"] == 2)
    assert row2["A05"]["agreement"] == "C1_NO_OBSERVATION"
    assert set(row2["query_identities"]) == {"C0", "C1-v2"}
    # Endpoints HTTP.
    adapters = {"C0": c0(packages), "C1-v2": view}
    status, headers, body = request(adapters, "/api/s51/overview?condition=C1-v2")
    assert status == 200 and headers["Cache-Control"] == "no-store"
    assert json.loads(body)["condition"] == "C1-v2"
    identity = by_rank[4]["query_identity"]
    status, _, body = request(adapters, f"/api/s51/document?condition=C1-v2&id={identity}")
    assert status == 200 and json.loads(body)["query_identity"] == identity
    # Uma identidade C1-v2 não resolve na C0, e vice-versa.
    status, _, _ = request(adapters, f"/api/s51/document?condition=C0&id={identity}")
    assert status == 404
    status, _, body = request(adapters, "/api/s51/comparison?baseline=C0&condition=C1-v2")
    assert (
        status == 200 and json.loads(body)["presentation_version"] == "s51-condition-comparison-v1"
    )
    for path, code in (
        ("/api/s51/overview?condition=C1", 400),
        ("/api/s51/overview?condition=C1-v1", 400),
        ("/api/s51/overview?condition=C1-v3", 503),
        ("/api/s51/comparison?baseline=C0", 400),
        ("/api/s51/comparison?baseline=C1-v2&condition=C0", 400),
        ("/api/s51/comparison?baseline=C0&condition=C1-v3", 400),
        ("/api/s51/comparison?baseline=C0&condition=C1-v2&x=1", 400),
    ):
        status, _, body = request(adapters, path)
        assert status == code, path
        assert str(packages.root) not in body.decode()
    status, _, body = request(
        {"C0": c0(packages)}, "/api/s51/comparison?baseline=C0&condition=C1-v2"
    )
    assert status == 503
    assert packages.ledger.read_bytes() == ledger_before


def test_c1v2_fails_closed_and_applies_rights_at_query_time(packages, monkeypatch):
    # Identidade de manifesto divergente.
    with pytest.raises(ContractError, match="BATCH_IDENTITY"):
        c1(packages, manifest="1" * 64).overview()
    # Autorização de armazenamento expirada no instante da consulta.
    with pytest.raises(ContractError, match="AUTHORIZATION_INACTIVE"):
        c1(packages, at=packages.now + timedelta(days=30)).overview()
    status, _, body = request(
        {"C1-v2": c1(packages, at=packages.now + timedelta(days=30))},
        "/api/s51/overview?condition=C1-v2",
    )
    assert status == 409 and set(json.loads(body)) == {"state", "message"}
    # Direitos por documento: documento não exibível perde conteúdo e derivados.
    original = c1v2_module.display_state
    target = c1(packages).overview()["items"][0]["candidate_id"]

    def redact_first(row, now):
        if row["candidate"]["example_id"] == target:
            return "REDACTED", "RIGHTS_EXPIRED"
        return original(row, now)

    monkeypatch.setattr(c1v2_module, "display_state", redact_first)
    view = c1(packages)
    item = view.overview()["items"][0]
    assert item["display_state"] == "REDACTED" and item["title"] is None
    assert set(item["stages"]["A05"]) == {"status", "outcome", "stage_reason"}
    detail = view.document(item["query_identity"])["document"]
    assert detail["content"] is None and detail["evidence"] == []
    assert all(stage["result"] is None for stage in detail["stages"].values())
    comparison = Comparison(c0(packages), view).compare()
    redacted = next(r for r in comparison["rows"] if r["candidate_id"] == target)
    assert redacted["display_state"] == "REDACTED" and "A05" not in redacted
    assert redacted["title"] is None and "A06" not in redacted and "A08" not in redacted
    # Agregados excluem o redigido: nenhuma dedução por subtração.
    assert comparison["pairing"]["redacted"] == 1 and comparison["pairing"]["compared"] == 22
    crosstab_total = sum(sum(row.values()) for row in comparison["a05"]["crosstab"].values())
    assert crosstab_total == 22
    assert sum(s["documents"] for s in comparison["a05"]["by_stratum"]) == 22
    assert (
        comparison["a06"]["both_executed"]
        + comparison["a06"].get("only_C0", 0)
        + comparison["a06"].get("only_C1-v2", 0)
        <= 22
    )
    a08_c0 = sum(v for k, v in comparison["a08"].items() if k.startswith("C0_"))
    assert a08_c0 == 22
    # Identidades cruzadas do par redigido só abrem detalhes redigidos.
    detail_c1 = view.document(redacted["query_identities"]["C1-v2"])["document"]
    assert detail_c1["content"] is None and detail_c1["evidence"] == []
    monkeypatch.setattr(
        "demo.s51.presentation.display_state",
        lambda row, now: (
            ("REDACTED", "RIGHTS_EXPIRED")
            if row["candidate"]["example_id"] == target
            else original(row, now)
        ),
    )
    detail_c0 = c0(packages).document(redacted["query_identities"]["C0"])["document"]
    assert detail_c0["content"] is None and detail_c0["evidence"] == []
    assert all(stage["result"] is None for stage in detail_c0["stages"].values())
    monkeypatch.setattr(c1v2_module, "display_state", original)
    # Referências RAG inesperadas e adulteração do ledger bloqueiam.
    import s51_b_c1.gcp_resumability as resumability

    canonical = resumability.reopen_gcp_live_resumable
    monkeypatch.setattr(resumability, "reopen_gcp_live_resumable", _with_references(canonical))
    with pytest.raises(ContractError, match="UNEXPECTED_REFERENCES"):
        c1(packages).overview()
    monkeypatch.setattr(resumability, "reopen_gcp_live_resumable", canonical)
    first = sorted((packages.batch / "checkpoints").glob("*.json"))[0]
    value = unseal(first)
    value["result"]["stages"]["A05"]["result"]["label"] = "irrelevant"
    first.unlink()
    save(first, value)
    with pytest.raises(ContractError):
        c1(packages).overview()


def test_ledger_is_only_read_through_a_temporary_copy(packages, monkeypatch):
    """Original sem permissão de escrita: nenhuma consulta escreve ou cria arquivos."""
    import os
    import sqlite3 as sqlite

    original_connect = sqlite.connect
    calls: list[tuple[str, bool]] = []

    def recording(database, *args, **kwargs):
        calls.append((str(database), bool(kwargs.get("uri"))))
        return original_connect(database, *args, **kwargs)

    monkeypatch.setattr(sqlite, "connect", recording)
    ledger, folder = packages.ledger, packages.ledger.parent
    before = (ledger.read_bytes(), ledger.stat().st_mtime_ns, sorted(os.listdir(folder)))
    ledger_mode, folder_mode = ledger.stat().st_mode, folder.stat().st_mode
    ledger.chmod(0o444)
    folder.chmod(0o555)
    try:
        view = c1(packages)
        overview = view.overview()
        view.document(overview["items"][0]["query_identity"])
        Comparison(c0(packages), view).compare()
    finally:
        folder.chmod(folder_mode)
        ledger.chmod(ledger_mode)
    after = (ledger.read_bytes(), ledger.stat().st_mtime_ns, sorted(os.listdir(folder)))
    assert after == before
    on_original = [(db, uri) for db, uri in calls if str(ledger) in db]
    assert on_original and all(uri and db.endswith("?mode=ro") for db, uri in on_original)
    assert any(db.endswith("ledger.sqlite") and str(folder) not in db for db, _ in calls)


def _with_references(original):
    def wrapped(*args, **kwargs):
        value = original(*args, **kwargs)
        value["checkpoints"][0]["result"]["stages"]["A05"]["references"] = [{"id": "x"}]
        return value

    return wrapped


@pytest.mark.parametrize(
    "stage, expected",
    [
        (
            {"status": "SUCCEEDED", "reason": None, "result": {"mentions": [], "events": []}},
            "VALID_EMPTY",
        ),
        (
            {"status": "SUCCEEDED", "reason": None, "result": {"mentions": [{}], "events": []}},
            "VALID",
        ),
        (
            {"status": "INVALID_RESPONSE", "reason": "INVALID_LITERAL_EVIDENCE", "result": None},
            "REJECTED",
        ),
        (
            {"status": "OPERATIONAL_ERROR", "reason": "ContractError", "result": None},
            "OPERATIONAL_ERROR",
        ),
        ({"status": "PREFLIGHT_FAILED", "reason": "X", "result": None}, "BLOCKED_BEFORE_SEND"),
        (
            {"status": "SKIPPED", "reason": "A05_DID_NOT_FORWARD_RELEVANT", "result": None},
            "SKIPPED_NOT_FORWARDED",
        ),
        (
            {"status": "SKIPPED", "reason": "UPSTREAM_INVALID_RESPONSE", "result": None},
            "SKIPPED_UPSTREAM_FAILURE",
        ),
    ],
)
def test_outcomes_distinguish_valid_empty_rejected_error_and_skipped(stage, expected):
    assert outcome("A06", stage) == expected


def test_valid_empty_is_not_revealed_for_redacted_documents():
    stage = {"status": "SUCCEEDED", "reason": None, "result": {"mentions": [], "events": []}}
    assert outcome("A06", stage, displayable=False) == "VALID"


def test_reason_codes_never_expose_unmapped_free_text():
    assert reason_code("ContractError") == "CONTRACT_ERROR"
    assert (
        reason_code("extraction: relação sem evidência local") == "RELATION_WITHOUT_LOCAL_EVIDENCE"
    )
    assert reason_code("classification: campos ausentes/desconhecidos") == "MISSING_OR_UNKNOWN_KEYS"
    assert reason_code("INVALID_LITERAL_EVIDENCE") == "INVALID_LITERAL_EVIDENCE"
    assert reason_code("/home/user/private path") == "UNMAPPED_REASON"
    assert reason_code(None) is None


def test_cohen_kappa_is_descriptive_and_undefined_when_degenerate():
    pairs = [("relevant", "relevant")] * 10 + [("irrelevant", "irrelevant")] * 6
    pairs.append(("irrelevant", "relevant"))
    assert cohen_kappa(pairs) == 0.876
    assert cohen_kappa([("relevant", "relevant")] * 3) is None
    assert cohen_kappa([]) is None


def test_paths_and_identities_are_operator_configuration_only(tmp_path):
    for args in (
        (tmp_path / "b", tmp_path / "l", tmp_path / "c", "not-a-sha", "a" * 64),
        (tmp_path / "b", tmp_path / "l", tmp_path / "c", "a" * 64, "short"),
        (tmp_path / ".." / "b", tmp_path / "l", tmp_path / "c", "a" * 64, "a" * 64),
    ):
        with pytest.raises(ContractError):
            C1V2Presentation(*args)

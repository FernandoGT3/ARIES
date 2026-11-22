"""E3-B: piloto PubMed supervisionado, verificado só com respostas autorais e sem rede."""

import json
import socket
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))

from briefing_catalog.catalog import Catalog
from d4_monitoring.ledger import AnalysisLedger
from e3_pilot.__main__ import main
from e3_pilot.acquisition import load_manifest
from e3_pilot.pilot import reopen, run
from e3_pilot.profile import build_exclusions, load_profile, profile_sha256
from s39_p.storage import save, unseal
from s42_m.graph import ORDER

from aries.collection import CollectionError
from aries.collection.http_common import HttpResponse
from aries.contracts import ContractError
from aries.persistence.sqlite import SQLiteDocumentRepository
from aries.repository import PersistenceError

REPO_PROFILE = (
    Path(__file__).resolve().parents[1] / "extensions/e3_pilot/profiles/e3b-pilot-v1.json"
)
ABSTRACT = (
    "Multidrug-resistant Salmonella enterica isolates were recovered from retail poultry meat. "
    "Isolates carried the blaCTX-M-15 gene and were resistant to ciprofloxacin. "
    "Antimicrobial resistance in the food chain requires One Health surveillance."
)
RIGHTS = {
    "fields": ["title", "abstract", "metadata"],
    "purposes": ["STORE", "PROCESS", "DISPLAY_INTERNAL"],
    "full_text": False,
    "redistribute": False,
}
ANALYSIS_TRACE = [*ORDER, "technical_validation"]


# -- respostas autorais ------------------------------------------------------------------------


def search(*ids, total=None):
    count = len(ids) if total is None else total
    items = "".join(f"<Id>{i}</Id>" for i in ids)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n<eSearchResult>'
        f"<Count>{count}</Count><RetMax>{len(ids)}</RetMax><RetStart>0</RetStart>"
        f"<IdList>{items}</IdList><QueryTranslation>authored</QueryTranslation></eSearchResult>"
    )


def article(pmid, doi=None, *, abstract=ABSTRACT, title="Authored AMR record"):
    ids = f'<ArticleId IdType="pubmed">{pmid}</ArticleId>'
    if doi:
        ids += f'<ArticleId IdType="doi">{doi}</ArticleId>'
    text = f"<Abstract><AbstractText>{abstract}</AbstractText></Abstract>" if abstract else ""
    return (
        f"<PubmedArticle><MedlineCitation><PMID>{pmid}</PMID><Article>"
        "<Journal><Title>Authored Journal</Title><JournalIssue><PubDate><Year>2026</Year>"
        f"<Month>Oct</Month></PubDate></JournalIssue></Journal><ArticleTitle>{title}</ArticleTitle>"
        f"{text}<Language>eng</Language></Article></MedlineCitation>"
        f"<PubmedData><ArticleIdList>{ids}</ArticleIdList></PubmedData></PubmedArticle>"
    )


def fetch(*articles):
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n<PubmedArticleSet>'
        + "".join(articles)
        + ("</PubmedArticleSet>")
    )


def esearch(term):
    return {"term": term, "retstart": "0", "retmax": "1", "sort": "pub_date"}


class Replay:
    """Manifesto autoral no formato gravado pela aquisição LIVE."""

    def __init__(self, root="data/replay"):
        self.root = Path(root)
        self.root.mkdir(parents=True)
        (self.root / "responses").mkdir()
        self.entries = []

    def add(self, target_id, operation, parameters, body):
        data = body.encode() if isinstance(body, str) else body
        index = len(self.entries) + 1
        name = f"responses/{index:03d}-{operation}.xml"
        (self.root / name).write_bytes(data)
        self.entries.append(
            {
                "index": index,
                "target_id": target_id,
                "operation": operation,
                "parameters": parameters,
                "file": name,
                "sha256": sha256(data).hexdigest(),
                "bytes": len(data),
            }
        )
        return self

    def record(self, target_id, term, pmid, body):
        self.add(target_id, "esearch", esearch(term), search(pmid))
        return self.add(target_id, "efetch", {"id": pmid}, fetch(body))

    def write(self):
        path = self.root / "acquisition.json"
        save(
            path,
            {
                "schema": "e3-pilot-acquisition-v1",
                "origin": "AUTHORED_FIXTURE",
                "responses": self.entries,
                "attempts": [],
            },
        )
        return path


def target(target_id, *, pmid=None, doi=None, role="PRIMARY", rights=None):
    return {
        "target_id": target_id,
        "role": role,
        "pmid": pmid,
        "doi": doi,
        "dimension": "FOOD",
        "rationale": "authored test target",
        "rights": dict(rights or RIGHTS),
    }


def profile(*targets, maximum=5):
    return {
        "schema": "e3-pilot-profile-v1",
        "profile_id": "e3-test",
        "max_documents": maximum,
        "reserve_policy": "ON_PRIMARY_FAILURE",
        "rights_decision": {
            "reference": "E3_TEST_RIGHTS",
            "decided_by": "TEST_ONLY",
            "decided_on": "2026-11-22",
        },
        "targets": list(targets),
    }


@pytest.fixture(autouse=True)
def offline(tmp_path, monkeypatch):
    """Diretório privado próprio e rede bloqueada: nenhuma chamada externa acidental."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "data").mkdir()

    def forbidden(*args, **kwargs):
        pytest.fail("E3-B tentou acessar a rede")

    monkeypatch.setattr(socket.socket, "connect", forbidden)
    monkeypatch.setattr(socket, "create_connection", forbidden)
    monkeypatch.setattr("urllib.request.urlopen", forbidden)
    monkeypatch.setattr("aries.collection.pubmed_http.urllib_transport", forbidden)
    monkeypatch.delenv("NCBI_EMAIL", raising=False)


@pytest.fixture
def exclusions():
    path = Path("data/exclusions.json")
    save(
        path,
        {
            "schema": "e3-pilot-exclusions-v1",
            "catalog_import_id": "test-import",
            "e23": {"e23:EX-1": ["doi:10.0000/e23.one", "pmid:910000099"]},
            "s51a": {"s51a-candidate:S-1": ["doi:10.0000/s51a.one"]},
        },
    )
    return path


def execute(value, exclusions, replay, name="run-1", **kwargs):
    return run(value, exclusions, Path("data/state"), Path("data") / name, replay=replay, **kwargs)


def decisions(result):
    return {t["target_id"]: (t["decision"], t["reason"]) for t in result["targets"]}


# -- admissão, identidade e deduplicação -------------------------------------------------------


def test_admitted_documents_go_through_ingestion_and_the_s42m_graph(exclusions):
    replay = (
        Replay()
        .record("T1", "910000001[uid]", "910000001", article("910000001", "10.0000/t1"))
        .record("T2", "10.0000/t2[doi]", "910000002", article("910000002", "10.0000/T2"))
        .write()
    )
    value = profile(
        target("T1", pmid="910000001", doi="10.0000/t1"), target("T2", doi="10.0000/t2")
    )
    result = execute(value, exclusions, replay)
    assert result["mode"] == "REPLAY"
    assert decisions(result) == {"T1": ("ADMITTED", None), "T2": ("ADMITTED", None)}
    assert result["status"] == "COMPLETED" and result["alert_authorized"] is False
    assert result["counts"]["requests"] == 4 and result["counts"]["processed"] == 2
    results = unseal(Path("data/run-1/results.json"))
    assert results["notifications"] == 0 and results["scientific_evaluation"] == "NOT_PERFORMED"
    first = results["targets"][0]
    assert first["observed"] == {"pmid": "910000001", "dois": ["10.0000/t1"]}
    assert first["document"]["rights"]["material"] == ["abstract", "metadata", "title"]
    assert first["document"]["rights"]["full_text"] is False
    assert all(item["trace"] == ANALYSIS_TRACE for item in results["processed"])
    run_value = unseal(Path("data/run-1/run.json"))
    assert run_value["llm"] is False and run_value["gcp"] is False
    assert run_value["authorization_sha256"] is None
    repository = SQLiteDocumentRepository(Path("data/state/documents.sqlite3"))
    raw = repository.get(first["document"]["document_id"], first["document"]["document_version"])
    repository.close()
    assert raw is not None and raw.original_text == ABSTRACT and raw.external_id == "910000001"
    entries = AnalysisLedger(Path("data/state/analyses.sqlite3")).entries()
    assert {e["outcome"] for e in entries} == {"ANALYZED"} and len(entries) == 2


@pytest.mark.parametrize(
    ("declared", "served", "reason"),
    [
        (
            {"pmid": "910000001", "doi": "10.0000/expected"},
            ("910000001", "10.0000/other"),
            "DOI_MISMATCH",
        ),
        ({"pmid": "910000001", "doi": "10.0000/expected"}, ("910000001", None), "DOI_ABSENT"),
        ({"pmid": "910000001", "doi": None}, ("910000005", None), "PMID_MISMATCH"),
    ],
)
def test_identity_mismatch_is_rejected_and_the_reserve_records_why(
    exclusions, declared, served, reason
):
    pmid, doi = served
    term = f"{declared['pmid']}[uid]"
    replay = (
        Replay()
        .add("T1", "esearch", esearch(term), search(pmid))
        .add("T1", "efetch", {"id": pmid}, fetch(article(pmid, doi)))
        .record("R1", "910000003[uid]", "910000003", article("910000003"))
        .write()
    )
    value = profile(target("T1", **declared), target("R1", pmid="910000003", role="RESERVE"))
    result = execute(value, exclusions, replay)
    assert decisions(result) == {"T1": ("IDENTITY_MISMATCH", reason), "R1": ("ADMITTED", None)}
    reserve = result["targets"][1]
    assert reserve["substitutes"] == {"target_id": "T1", "reason": "IDENTITY_MISMATCH"}
    # Substituída por reserva, a recusa do primário continua no estado da execução.
    assert result["status"] == "COMPLETED_WITH_REJECTIONS"
    results = unseal(Path("data/run-1/results.json"))
    assert results["targets"][0]["document"] is None
    assert [p["target_id"] for p in results["processed"]] == ["R1"]


def test_reserves_stay_unused_without_primary_failure(exclusions):
    replay = Replay().record("T1", "910000001[uid]", "910000001", article("910000001")).write()
    value = profile(target("T1", pmid="910000001"), target("R1", pmid="910000003", role="RESERVE"))
    result = execute(value, exclusions, replay)
    assert decisions(result)["R1"] == ("NOT_ACTIVATED", "NO_PRIMARY_FAILURE")
    assert result["status"] == "COMPLETED"  # reserva não usada não é recusa
    assert result["counts"]["requests"] == 2


def test_duplicates_against_e23_s51a_and_within_the_pilot(exclusions):
    replay = (
        Replay()
        .record(
            "T3", "10.0000/hidden-e23[doi]", "910000099", article("910000099", "10.0000/hidden-e23")
        )
        .record("T4", "910000004[uid]", "910000004", article("910000004"))
        .record("T5", "10.0000/t5[doi]", "910000004", article("910000004", "10.0000/t5"))
        .write()
    )
    value = profile(
        target("T1", doi="10.0000/E23.one"),
        target("T2", doi="10.0000/s51a.one"),
        target("T3", doi="10.0000/hidden-e23"),
        target("T4", pmid="910000004"),
        target("T5", doi="10.0000/t5"),
    )
    result = execute(value, exclusions, replay)
    assert decisions(result) == {
        "T1": ("DUPLICATE_E23", "DECLARED_IDENTIFIER"),
        "T2": ("DUPLICATE_S51A_CANDIDATE", "DECLARED_IDENTIFIER"),
        "T3": ("DUPLICATE_E23", "OBSERVED_IDENTIFIER"),
        "T4": ("ADMITTED", None),
        "T5": ("DUPLICATE_IN_PILOT", "OBSERVED_IDENTIFIER"),
    }
    targets = {t["target_id"]: t for t in unseal(Path("data/run-1/results.json"))["targets"]}
    assert targets["T1"]["responses"] == [] and targets["T2"]["responses"] == []
    assert targets["T1"]["matched"] == ["e23:EX-1"]
    assert targets["T3"]["document"] is None and targets["T5"]["document"] is None
    assert result["counts"]["processed"] == 1
    assert result["status"] == "COMPLETED_WITH_REJECTIONS"


def test_declared_identifier_already_admitted_needs_no_request(exclusions):
    replay = (
        Replay()
        .record("T1", "910000001[uid]", "910000001", article("910000001", "10.0000/shared"))
        .write()
    )
    value = profile(target("T1", pmid="910000001"), target("T2", doi="10.0000/shared"))
    result = execute(value, exclusions, replay)
    assert decisions(result)["T2"] == ("DUPLICATE_IN_PILOT", "DECLARED_IDENTIFIER")
    assert result["counts"]["requests"] == 2


def test_profile_refuses_repeated_identifiers_and_limits():
    with pytest.raises(ContractError, match="E3_PROFILE_DUPLICATE_TARGET"):
        load_profile(profile(target("T1", pmid="910000001"), target("T2", pmid="910000001")))
    with pytest.raises(ContractError, match="E3_PROFILE_DUPLICATE_TARGET"):
        load_profile(
            profile(target("T1", doi="10.0000/A"), target("T2", doi="https://doi.org/10.0000/a"))
        )
    with pytest.raises(ContractError, match="E3_PROFILE_LIMIT"):
        load_profile(profile(*[target(f"T{i}", pmid=f"91000000{i}") for i in range(1, 7)]))
    with pytest.raises(ContractError, match="E3_PROFILE_LIMIT"):
        load_profile({**profile(target("T1", pmid="910000001")), "max_documents": 6})
    with pytest.raises(ContractError, match="E3_PROFILE_FIELDS"):
        load_profile({**profile(target("T1", pmid="910000001")), "mode": "LIVE"})
    with pytest.raises(ContractError, match="E3_PROFILE_IDENTIFIER_REQUIRED"):
        load_profile(profile(target("T1")))


# -- respostas ausentes ou incompletas e direitos ----------------------------------------------


def test_missing_and_incomplete_responses_are_typed_per_document(exclusions):
    replay = (
        Replay()
        .add("T1", "esearch", esearch("910000001[uid]"), search("910000001"))
        .add("T2", "esearch", esearch("910000002[uid]"), search("910000002"))
        .add("T2", "efetch", {"id": "910000002"}, fetch())
        .add("T3", "esearch", esearch("910000003[uid]"), search("910000003"))
        .add("T3", "efetch", {"id": "910000003"}, "<PubmedArticleSet><PubmedArt")
        .add("T4", "esearch", esearch("10.0000/none[doi]"), search())
        .record("T5", "910000005[uid]", "910000005", article("910000005", abstract=None))
        .write()
    )
    value = profile(
        target("T1", pmid="910000001"),
        target("T2", pmid="910000002"),
        target("T3", pmid="910000003"),
        target("T4", doi="10.0000/none"),
        target("T5", pmid="910000005"),
    )
    result = execute(value, exclusions, replay)
    assert decisions(result) == {
        "T1": ("ACQUISITION_FAILED", "REPLAY_RESPONSE_MISSING"),
        "T2": ("ACQUISITION_FAILED", "PARTIAL_FETCH_RESPONSE"),
        "T3": ("ACQUISITION_FAILED", "INVALID_XML"),
        "T4": ("NOT_FOUND", "ESEARCH_ZERO_RESULTS"),
        "T5": ("REJECTED_CONTENT_SCOPE", "title_only"),
    }
    assert result["status"] == "NO_DOCUMENT_ADMITTED" and result["counts"]["processed"] == 0


def test_ambiguous_doi_is_not_admitted(exclusions):
    replay = (
        Replay()
        .add("T1", "esearch", esearch("10.0000/twice[doi]"), search("910000001", total=2))
        .add("T1", "efetch", {"id": "910000001"}, fetch(article("910000001", "10.0000/twice")))
        .write()
    )
    result = execute(profile(target("T1", doi="10.0000/twice")), exclusions, replay)
    assert decisions(result) == {"T1": ("AMBIGUOUS_IDENTIFIER", "ESEARCH_2_RESULTS")}


@pytest.mark.parametrize(
    ("rights", "reason"),
    [
        ({**RIGHTS, "purposes": ["STORE", "DISPLAY_INTERNAL"]}, "PURPOSE_NOT_AUTHORIZED"),
        ({**RIGHTS, "fields": ["title", "metadata"]}, "FIELD_NOT_AUTHORIZED:abstract"),
    ],
)
def test_rights_must_cover_the_pubmed_record_before_any_request(exclusions, rights, reason):
    replay = Replay().record("T1", "910000001[uid]", "910000001", article("910000001")).write()
    result = execute(profile(target("T1", pmid="910000001", rights=rights)), exclusions, replay)
    assert decisions(result) == {"T1": ("REJECTED_RIGHTS", reason)}
    assert result["counts"]["requests"] == 0


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"full_text": True}, "E3_FULL_TEXT_NOT_SUPPORTED"),
        ({"redistribute": True}, "E3_REDISTRIBUTION_NOT_SUPPORTED"),
        ({"fields": ["title", "full_text"]}, "E3_PROFILE_RIGHTS_VALUES"),
    ],
)
def test_full_text_and_redistribution_are_never_presumed(change, code):
    with pytest.raises(ContractError, match=code):
        load_profile(profile(target("T1", pmid="910000001", rights={**RIGHTS, **change})))


# -- falhas de etapa, interrupção e idempotência -----------------------------------------------


@pytest.mark.parametrize(
    ("patched", "stage"),
    [
        ("aries.preprocessing.Preprocessor.prepare", "preparation"),
        ("aries.extraction.rules.RuleExtractor.extract", "extraction"),
    ],
)
def test_preparation_and_agent_failures_are_recorded_not_hidden(
    exclusions, monkeypatch, patched, stage
):
    def broken(*args, **kwargs):
        raise RuntimeError("injected")

    monkeypatch.setattr(patched, broken)
    replay = Replay().record("T1", "910000001[uid]", "910000001", article("910000001")).write()
    result = execute(profile(target("T1", pmid="910000001")), exclusions, replay)
    assert result["status"] == "COMPLETED_WITH_STAGE_FAILURES"
    (item,) = unseal(Path("data/run-1/results.json"))["processed"]
    assert item["failed"] is True and item["errors"] == {stage: "RuntimeError"}
    assert item["trace"][-1] == "technical_validation"
    assert item["row"]["analysis"]["stages"]["prioritization"]["result"] is None
    (entry,) = AnalysisLedger(Path("data/state/analyses.sqlite3")).entries()
    assert entry["outcome"] == "STAGE_FAILED"


def test_interruption_confirms_nothing_and_next_run_resumes(exclusions):
    replay = (
        Replay()
        .record("T1", "910000001[uid]", "910000001", article("910000001"))
        .record("T2", "910000002[uid]", "910000002", article("910000002"))
        .write()
    )
    value = profile(target("T1", pmid="910000001"), target("T2", pmid="910000002"))
    seen = []

    def interrupt(item):
        seen.append(item)
        if len(seen) == 2:
            raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        execute(value, exclusions, replay, before_document=interrupt)
    interrupted = unseal(Path("data/run-1/interrupted.json"))
    assert interrupted["error_type"] == "KeyboardInterrupt"
    assert not Path("data/run-1/results.json").exists()
    assert not Path("data/run-1/receipt.json").exists()
    assert AnalysisLedger(Path("data/state/analyses.sqlite3")).entries() == []
    with pytest.raises(ContractError, match="E3_RUN_INCOMPLETE"):
        reopen(Path("data/run-1"), Path("data/state"))
    resumed = execute(value, exclusions, replay, "run-2")
    assert decisions(resumed) == {"T1": ("ADMITTED", None), "T2": ("ADMITTED", None)}
    outcomes = {
        t["target_id"]: t["document"]["ingestion_outcome"]
        for t in unseal(Path("data/run-2/results.json"))["targets"]
    }
    assert outcomes["T1"] == "unchanged"


def test_rerun_is_idempotent_and_never_reanalyzes(exclusions):
    replay = Replay().record("T1", "910000001[uid]", "910000001", article("910000001")).write()
    value = profile(target("T1", pmid="910000001"))
    first = execute(value, exclusions, replay)
    second = execute(value, exclusions, replay, "run-2")
    assert decisions(second) == {"T1": ("ALREADY_ANALYZED", None)}
    assert second["counts"]["processed"] == 0
    one = unseal(Path("data/run-1/results.json"))["targets"][0]["document"]
    two = unseal(Path("data/run-2/results.json"))["targets"][0]["document"]
    assert (one["document_id"], one["document_version"]) == (
        two["document_id"],
        two["document_version"],
    )
    assert two["ingestion_outcome"] == "unchanged"
    assert len(AnalysisLedger(Path("data/state/analyses.sqlite3")).entries()) == 1
    assert reopen(Path("data/run-1"), Path("data/state")) == first
    with pytest.raises(Exception):
        execute(value, exclusions, replay, "run-1")  # saída nunca é reaproveitada


# -- reabertura e adulteração ------------------------------------------------------------------


def _admitted(exclusions):
    replay = Replay().record("T1", "910000001[uid]", "910000001", article("910000001")).write()
    return replay, execute(profile(target("T1", pmid="910000001")), exclusions, replay)


def test_reopen_is_independent_and_matches_the_run(exclusions):
    _, result = _admitted(exclusions)
    assert reopen(Path("data/run-1"), Path("data/state")) == result


def test_tampered_run_files_are_refused(exclusions):
    _admitted(exclusions)
    path = Path("data/run-1/results.json")
    envelope = json.loads(path.read_text())
    envelope["value"]["targets"][0]["decision"] = "REJECTED_RIGHTS"
    path.chmod(0o600)
    path.write_text(json.dumps(envelope))
    with pytest.raises(ContractError):
        reopen(Path("data/run-1"), Path("data/state"))


def test_tampered_raw_response_is_refused_on_reopen_and_on_replay(exclusions):
    replay, _ = _admitted(exclusions)
    response = replay.parent / "responses/002-efetch.xml"
    response.write_bytes(response.read_bytes().replace(b"poultry", b"bovine!"))
    with pytest.raises(ContractError, match="E3_RESPONSE_HASH_MISMATCH"):
        reopen(Path("data/run-1"), Path("data/state"))
    with pytest.raises(ContractError, match="E3_RESPONSE_HASH_MISMATCH"):
        run(
            profile(target("T1", pmid="910000001")),
            exclusions,
            Path("data/state-2"),
            Path("data/run-2"),
            replay=replay,
        )
    assert Path("data/run-2/interrupted.json").is_file()
    assert not Path("data/run-2/receipt.json").exists()


def test_replaced_replay_manifest_is_refused(exclusions):
    replay, _ = _admitted(exclusions)
    manifest, _ = load_manifest(replay)
    replay.unlink()
    save(replay, {**manifest, "attempts": [{"note": "changed"}]})
    with pytest.raises(ContractError, match="E3_REPLAY_MANIFEST_CHANGED"):
        reopen(Path("data/run-1"), Path("data/state"))


@pytest.mark.parametrize("field", ["original_text", "content_sha256"])
def test_rewritten_stored_document_is_detected(exclusions, field):
    _admitted(exclusions)
    connection = sqlite3.connect(Path("data/state/documents.sqlite3"))
    payload, digest = connection.execute(
        "SELECT payload, content_sha256 FROM document_versions"
    ).fetchone()
    values = json.loads(payload)
    if field == "original_text":
        values["original_text"] = values["original_text"].replace("poultry", "bovine")
        connection.execute("UPDATE document_versions SET payload = ?", (json.dumps(values),))
    else:
        connection.execute("UPDATE document_versions SET content_sha256 = ?", ("0" * 64,))
    connection.commit()
    connection.close()
    with pytest.raises((ContractError, PersistenceError)):
        reopen(Path("data/run-1"), Path("data/state"))


# -- LIVE --------------------------------------------------------------------------------------


def _authorization(value, **change):
    now = datetime.now(timezone.utc)
    body = {
        "schema": "e3-pilot-live-authorization-v1",
        "mode": "LIVE",
        "profile_sha256": profile_sha256(load_profile(value)),
        "max_requests": 2 * len(value["targets"]),
        "not_before": (now - timedelta(minutes=5)).isoformat(),
        "not_after": (now + timedelta(minutes=5)).isoformat(),
        "decided_by": "TEST_ONLY",
        "reference": "TEST_ONLY_NOT_A_REAL_AUTHORIZATION",
        **change,
    }
    path = Path("data/authorization.json")
    path.write_text(json.dumps(body))
    return path


class FakeTransport:
    """TEST_ONLY: respostas autorais na fronteira de transporte; nenhuma conexão real."""

    def __init__(self, bodies):
        self.bodies = list(bodies)
        self.calls = []

    def __call__(self, operation, parameters, timeout):
        self.calls.append((operation, dict(parameters)))
        body = self.bodies.pop(0)
        if isinstance(body, Exception):
            raise body
        return HttpResponse(200, body.encode(), None)


def test_live_without_authorization_is_refused_before_any_effect(exclusions):
    value = profile(target("T1", pmid="910000001"))
    transport = FakeTransport([])
    with pytest.raises(ContractError, match="E3_LIVE_NOT_AUTHORIZED"):
        run(
            value,
            exclusions,
            Path("data/state"),
            Path("data/run-1"),
            mode="LIVE",
            transport=transport,
        )
    assert transport.calls == [] and not Path("data/run-1").exists()
    assert not Path("data/state").exists()


def test_default_mode_is_replay_and_never_opens_a_connection(exclusions):
    with pytest.raises(ContractError, match="E3_REPLAY_REQUIRED"):
        run(profile(target("T1", pmid="910000001")), exclusions, Path("data/state"), Path("data/r"))
    replay = Replay().write()
    with pytest.raises(ContractError, match="E3_LIVE_ARGUMENT_IN_REPLAY"):
        execute(
            profile(target("T1", pmid="910000001")), exclusions, replay, transport=FakeTransport([])
        )


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"profile_sha256": "0" * 64}, "E3_LIVE_AUTHORIZATION_PROFILE_MISMATCH"),
        ({"max_requests": 3}, "E3_LIVE_AUTHORIZATION_LIMIT"),
        ({"not_after": "2026-01-01T00:00:00+00:00"}, "E3_LIVE_AUTHORIZATION_WINDOW"),
        ({"mode": "REPLAY"}, "E3_LIVE_AUTHORIZATION_INVALID"),
    ],
)
def test_invalid_live_authorizations_are_refused(exclusions, monkeypatch, change, code):
    monkeypatch.setenv("NCBI_EMAIL", "test@example.org")
    value = profile(target("T1", pmid="910000001"))
    transport = FakeTransport([])
    with pytest.raises(ContractError, match=code):
        run(
            value,
            exclusions,
            Path("data/state"),
            Path("data/run-1"),
            mode="LIVE",
            authorization=_authorization(value, **change),
            transport=transport,
        )
    assert transport.calls == []


def test_live_without_ncbi_identification_consumes_nothing(exclusions):
    value = profile(target("T1", pmid="910000001"))
    transport = FakeTransport([])
    with pytest.raises(ContractError, match="NCBI_EMAIL"):
        run(value, exclusions, Path("data/state"), Path("data/run-1"), mode="LIVE",
            authorization=_authorization(value), transport=transport)  # fmt: skip
    assert transport.calls == [] and not Path("data/run-1").exists()
    assert not Path("data/state/live-authorizations").exists()


def test_authorized_live_records_raw_responses_once_test_only(exclusions, monkeypatch):
    monkeypatch.setenv("NCBI_EMAIL", "test@example.org")
    value = profile(target("T1", pmid="910000001", doi="10.0000/t1"))
    authorization = _authorization(value)
    transport = FakeTransport([search("910000001"), fetch(article("910000001", "10.0000/t1"))])
    result = run(
        value,
        exclusions,
        Path("data/state"),
        Path("data/run-1"),
        mode="LIVE",
        authorization=authorization,
        transport=transport,
    )
    assert result["mode"] == "LIVE" and decisions(result) == {"T1": ("ADMITTED", None)}
    assert [c[0] for c in transport.calls] == ["esearch", "efetch"]
    assert all("email" in c[1] and c[1]["db"] == "pubmed" for c in transport.calls)
    manifest, _ = load_manifest(Path("data/run-1/acquisition.json"))
    assert [e["operation"] for e in manifest["responses"]] == ["esearch", "efetch"]
    assert all("email" not in e["parameters"] for e in manifest["responses"])
    assert reopen(Path("data/run-1"), Path("data/state")) == result
    # Uso único: a mesma autorização nunca abre uma segunda coleta.
    with pytest.raises(ContractError, match="E3_LIVE_AUTHORIZATION_CONSUMED"):
        run(value, exclusions, Path("data/state"), Path("data/run-2"), mode="LIVE",
            authorization=authorization, transport=FakeTransport([]))  # fmt: skip
    # Depois, só replay da resposta gravada: nenhuma nova requisição.
    replayed = run(value, exclusions, Path("data/state-2"), Path("data/run-3"),
                   replay=Path("data/run-1/acquisition.json"))  # fmt: skip
    assert decisions(replayed) == {"T1": ("ADMITTED", None)}


def test_live_network_failure_interrupts_without_retry_or_confirmation(exclusions, monkeypatch):
    monkeypatch.setenv("NCBI_EMAIL", "test@example.org")
    value = profile(target("T1", pmid="910000001"), target("T2", pmid="910000002"))
    transport = FakeTransport(
        [
            search("910000001"),
            fetch(article("910000001")),
            CollectionError("NETWORK_ERROR", retryable=True),
        ]
    )
    with pytest.raises(CollectionError):
        run(value, exclusions, Path("data/state"), Path("data/run-1"), mode="LIVE",
            authorization=_authorization(value), transport=transport)  # fmt: skip
    assert len(transport.calls) == 3  # uma tentativa por requisição; nada é reenviado
    interrupted = unseal(Path("data/run-1/interrupted.json"))
    assert interrupted["error_code"] == "NETWORK_ERROR"
    assert interrupted["completed_targets"] == ["T1"]
    manifest, _ = load_manifest(Path("data/run-1/acquisition.json"))
    assert (
        len(manifest["responses"]) == 2
        and manifest["attempts"][-1]["error_code"] == "NETWORK_ERROR"
    )
    assert not Path("data/run-1/receipt.json").exists()
    assert AnalysisLedger(Path("data/state/analyses.sqlite3")).entries() == []
    # Consumo da autorização auditável no estado privado, mesmo com a execução interrompida.
    (consumed,) = Path("data/state/live-authorizations").glob("*.consumed.json")
    record = json.loads(consumed.read_text())
    assert record["run_id"] == interrupted["run_id"] and record["output"] == "data/run-1"
    assert record["profile_sha256"] == profile_sha256(load_profile(value))
    assert interrupted["authorization_sha256"] == record["authorization_sha256"]
    assert interrupted["requests"] == 2


def test_live_request_ceiling_is_enforced(exclusions, monkeypatch):
    monkeypatch.setenv("NCBI_EMAIL", "test@example.org")
    value = profile(target("T1", pmid="910000001"), target("T2", pmid="910000002"))
    transport = FakeTransport([search("910000001"), fetch(article("910000001"))])
    with pytest.raises(ContractError, match="E3_REQUEST_LIMIT"):
        run(value, exclusions, Path("data/state"), Path("data/run-1"), mode="LIVE",
            authorization=_authorization(value, max_requests=2), transport=transport)  # fmt: skip
    assert len(transport.calls) == 2


# -- perfil versionado, exclusões e CLI --------------------------------------------------------


def test_versioned_profile_is_closed_and_pubmed_record_only():
    value = load_profile(json.loads(REPO_PROFILE.read_text()))
    assert value["profile_id"] == "e3b-pilot-v1" and value["max_documents"] == 5
    roles = [(t["target_id"], t["role"]) for t in value["targets"]]
    assert roles == [
        ("T1", "PRIMARY"),
        ("T2", "PRIMARY"),
        ("T3", "PRIMARY"),
        ("T4", "PRIMARY"),
        ("R1", "RESERVE"),
        ("R2", "RESERVE"),
    ]
    by_id = {t["target_id"]: t for t in value["targets"]}
    assert by_id["T1"]["pmid"] == "42901977" and by_id["T2"]["pmid"] == "42957714"
    assert by_id["T3"]["pmid"] is None and by_id["T3"]["doi"] == "10.1186/s12866-026-05603-6"
    assert by_id["T4"]["pmid"] == "43058118"
    assert by_id["R1"]["pmid"] == "42844352" and by_id["R2"]["doi"] == "10.3389/fvets.2026.1935777"
    assert all(
        t["rights"]["full_text"] is False and t["rights"]["redistribute"] is False
        for t in value["targets"]
    )


def test_exclusions_are_built_from_the_e1_catalog():
    state = Path("data/catalog")
    state.mkdir()
    catalog = Catalog(state / "catalog.sqlite3")
    entities = [
        {"entity_id": f"e23:EX-{i}", "kind": "E23_DOCUMENT", "keys": [f"pmid:9200000{i:02d}"]}
        for i in range(23)
    ] + [
        {"entity_id": f"s51a-candidate:S-{i}", "kind": "S51A_CANDIDATE", "keys": [f"doi:10.0/s{i}"]}
        for i in range(79)
    ]
    catalog.record(
        {
            "import_id": "imp-1",
            "package_sha256": None,
            "checksums_sha256": "c",
            "manifest_sha256": "m",
            "e23_fingerprint": "f",
            "imported_at": "2026-11-19T00:00:00+00:00",
            "report_sha256": "r",
        },
        {"entities": entities, "links": []},
    )
    value = build_exclusions(state)
    assert value["catalog_import_id"] == "imp-1"
    assert len(value["e23"]) == 23 and len(value["s51a"]) == 79
    assert value["s51a"]["s51a-candidate:S-1"] == ["doi:10.0/s1"]


@pytest.mark.parametrize(("e23", "s51a", "code"), [(22, 79, "E23_SIZE"), (23, 78, "S51A_SIZE")])
def test_exclusions_require_the_full_e23_and_s51a_populations(e23, s51a, code):
    state = Path("data/catalog")
    state.mkdir()
    entities = [
        {"entity_id": f"e23:EX-{i}", "kind": "E23_DOCUMENT", "keys": [f"pmid:9200000{i:02d}"]}
        for i in range(e23)
    ] + [
        {"entity_id": f"s51a-candidate:S-{i}", "kind": "S51A_CANDIDATE", "keys": []}
        for i in range(s51a)
    ]
    Catalog(state / "catalog.sqlite3").record(
        {
            "import_id": "imp-1",
            "package_sha256": None,
            "checksums_sha256": "c",
            "manifest_sha256": "m",
            "e23_fingerprint": "f",
            "imported_at": "2026-11-19T00:00:00+00:00",
            "report_sha256": "r",
        },
        {"entities": entities, "links": []},
    )
    with pytest.raises(ContractError, match=code):
        build_exclusions(state)


def test_cli_replays_reopens_and_refuses_live_without_authorization(exclusions, capsys):
    replay = Replay().record("T1", "910000001[uid]", "910000001", article("910000001")).write()
    path = Path("data/profile.json")
    path.write_text(json.dumps(profile(target("T1", pmid="910000001"))))
    common = ["--profile", str(path), "--exclusions", str(exclusions), "--state", "data/state"]
    assert main(["run", *common, "--output", "data/live", "--live"]) == 2
    assert json.loads(capsys.readouterr().err) == {"error": "E3_LIVE_NOT_AUTHORIZED"}
    assert main(["run", *common, "--output", "data/run-1", "--replay", str(replay)]) == 0
    printed = json.loads(capsys.readouterr().out)
    assert printed["status"] == "COMPLETED"
    assert main(["reopen", "--output", "data/run-1", "--state", "data/state"]) == 0
    assert json.loads(capsys.readouterr().out) == printed
    assert main(["profile-hash", "--profile", str(REPO_PROFILE)]) == 0
    assert json.loads(capsys.readouterr().out)["max_requests"] == 12

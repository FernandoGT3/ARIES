"""D4: ciclo de monitoramento LangGraph sobre replay autoral; sem rede, LLM ou GCP."""

import json
import sqlite3
import sys
from hashlib import sha256
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))

from d4_monitoring.__main__ import main
from d4_monitoring.cycle import load_config, reopen, run
from d4_monitoring.ledger import AnalysisLedger
from s39_p.storage import save, unseal
from s42_m.graph import ORDER

from aries.contracts import ContractError
from aries.persistence.sqlite import SQLiteDocumentRepository

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "d4" / "amr-news.xml"
ANALYSIS_TRACE = [*ORDER, "technical_validation"]
CYCLE_TRACE = ["start_cycle", "acquire", "admit", "analyze", "persist"]


def source(source_id, payload, *, digest=None):
    return {
        "source_id": source_id,
        "source_name": f"Authored {source_id}",
        "feed_url": f"https://example.org/{source_id}/feed.xml",
        "replay": str(payload),
        "replay_sha256": digest or sha256(payload.read_bytes()).hexdigest(),
    }


def config(*sources, approved=None, cycles=2, interval=0):
    return {
        "schema": "d4-monitoring-config-v1",
        "mode": "REPLAY",
        "max_cycles": cycles,
        "interval_seconds": interval,
        "max_records": 50,
        "rights": {
            "reference": "D4_RIGHTS_APPROVED_BY_OWNER_2026-11-17",
            "approved_sources": [s["source_id"] for s in sources] if approved is None else approved,
        },
        "sources": list(sources),
    }


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "data").mkdir()
    payload = tmp_path / "feed.xml"
    payload.write_bytes(FIXTURE.read_bytes())
    return tmp_path, payload


def forbid_network(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("D4 tentou rede, modelo ou GCP")

    monkeypatch.setattr("urllib.request.urlopen", forbidden)
    for target in ("s49.executor.LiveExecutor.invoke", "s49.executor.SimulatedExecutor.invoke"):
        try:
            monkeypatch.setattr(target, forbidden)
        except (AttributeError, ImportError):
            pass


def execute(cfg, name="run-1", **kwargs):
    sleeps = []
    result = run(cfg, Path("data/state"), Path("data") / name, sleep=sleeps.append, **kwargs)
    return result, sleeps


def test_two_cycles_process_new_items_once_through_langgraph(workspace, monkeypatch):
    forbid_network(monkeypatch)
    _, payload = workspace
    result, sleeps = execute(config(source("d4_news", payload), interval=5))
    first, second = result["cycles"]
    assert first["counts"]["observed"] == first["counts"]["new"] == first["counts"]["processed"]
    assert first["counts"]["processed"] > 0 and first["status"] == "COMPLETED"
    assert second["counts"]["processed"] == second["counts"]["new"] == 0
    assert (
        second["counts"]["duplicates"]
        == second["counts"]["observed"]
        == first["counts"]["observed"]
    )
    assert first["graph_trace"] == second["graph_trace"] == CYCLE_TRACE
    assert result["run_trace"] == [*CYCLE_TRACE, "wait", *CYCLE_TRACE, "finalize"]
    assert sleeps == [5.0]
    topology = result["graph_topology"]
    assert {"start_cycle", "acquire", "admit", "analyze", "persist", "wait", "finalize"} <= set(
        topology["cycle"]["nodes"]
    )
    assert ["persist", "wait"] in topology["cycle"]["edges"]
    assert ["wait", "start_cycle"] in topology["cycle"]["edges"]
    assert set(ANALYSIS_TRACE) <= set(topology["analysis"]["nodes"])
    rows = unseal(Path("data/run-1/cycle-001/results.json"))["processed"]
    assert all(item["trace"] == ANALYSIS_TRACE for item in rows)
    ledger = AnalysisLedger(Path("data/state/analyses.sqlite3")).entries()
    assert len(ledger) == first["counts"]["processed"]
    assert {e["cycle_id"] for e in ledger} == {"cycle-001"}
    assert reopen(Path("data/run-1"), Path("data/state")) == result


def test_deterministic_agents_keep_states_distinct_and_never_alert(workspace):
    _, payload = workspace
    result, _ = execute(config(source("d4_news", payload), cycles=1))
    counts = result["cycles"][0]["counts"]
    assert counts["a05"] == {"irrelevant": 1, "relevant": 2}
    rows = unseal(Path("data/run-1/cycle-001/results.json"))["processed"]
    for item in rows:
        priority = item["row"]["analysis"]["stages"]["prioritization"]["result"]
        assert priority["alert_authorized"] is False
        assert priority["decision"]["review_priority"] in (0, 1, 2)
    report = unseal(Path("data/run-1/report.json"))
    assert report["alert_authorized"] is False
    assert unseal(Path("data/run-1/run.json"))["notifications"] == 0


def test_independent_runs_share_identity_and_never_reprocess(workspace):
    _, payload = workspace
    cfg = config(source("d4_news", payload), cycles=1)
    first, _ = execute(cfg)
    second, _ = execute(cfg, "run-2")
    assert second["cycles"][0]["counts"]["processed"] == 0
    assert second["cycles"][0]["counts"]["duplicates"] == first["cycles"][0]["counts"]["observed"]
    assert reopen(Path("data/run-1"), Path("data/state")) == first


def test_changed_item_becomes_new_version_without_overwriting(workspace):
    root, payload = workspace
    first, _ = execute(config(source("d4_news", payload), cycles=1))
    changed = root / "feed-v2.xml"
    changed.write_bytes(
        payload.read_bytes().replace(b"in hospital wastewater samples", b"in river water samples")
    )
    second, _ = execute(config(source("d4_news", changed), cycles=1), "run-2")
    counts = second["cycles"][0]["counts"]
    assert counts["new_versions"] == counts["processed"] == 1
    assert counts["duplicates"] == counts["observed"] - 1
    ledger = AnalysisLedger(Path("data/state/analyses.sqlite3")).entries()
    assert len(ledger) == first["cycles"][0]["counts"]["processed"] + 1
    assert reopen(Path("data/run-1"), Path("data/state")) == first


def test_unapproved_source_is_reference_only(workspace):
    _, payload = workspace
    result, _ = execute(config(source("d4_other", payload), approved=[], cycles=1))
    counts = result["cycles"][0]["counts"]
    assert counts["rejected_rights"] == counts["observed"] > 0
    assert counts["processed"] == 0
    results = unseal(Path("data/run-1/cycle-001/results.json"))
    assert {o["ingestion_outcome"] for o in results["observed"]} == {"REFERENCE_ONLY"}
    with SQLiteDocumentRepository(Path("data/state/documents.sqlite3")) as repository:
        external = results["observed"][0]["external_id"]
        assert repository.get_by_external_identity("d4_other", external) is None


def test_acquisition_failure_is_typed_and_other_sources_continue(workspace):
    root, payload = workspace
    other = root / "other.xml"
    other.write_bytes(payload.read_bytes())
    broken = source("d4_broken", payload, digest="0" * 64)
    result, _ = execute(config(broken, source("d4_news", other), cycles=1))
    cycle = unseal(Path("data/run-1/cycle-001/results.json"))
    failed = next(s for s in cycle["sources"] if s["source_id"] == "d4_broken")
    assert failed["status"] == "FAILED" and failed["error_code"] == "REPLAY_HASH_MISMATCH"
    assert result["cycles"][0]["counts"]["acquisition_failures"] == 1
    assert result["cycles"][0]["counts"]["processed"] > 0
    assert result["cycles"][0]["status"] == "COMPLETED"
    only, _ = execute(config(broken, cycles=1), "run-2")
    assert only["cycles"][0]["status"] == "ACQUISITION_FAILED"


def test_stage_failure_follows_the_failure_edge(workspace, monkeypatch):
    _, payload = workspace

    def broken(*args, **kwargs):
        raise RuntimeError("injected")

    monkeypatch.setattr("aries.extraction.rules.RuleExtractor.extract", broken)
    result, _ = execute(config(source("d4_news", payload), cycles=1))
    cycle = result["cycles"][0]
    assert cycle["status"] == "COMPLETED_WITH_STAGE_FAILURES"
    rows = unseal(Path("data/run-1/cycle-001/results.json"))["processed"]
    relevant = [r for r in rows if r["failed"]]
    assert relevant and all(r["trace"][-1] == "technical_validation" for r in relevant)
    assert all(r["row"]["analysis"]["stages"]["prioritization"]["result"] is None for r in relevant)
    outcomes = {e["outcome"] for e in AnalysisLedger(Path("data/state/analyses.sqlite3")).entries()}
    assert "STAGE_FAILED" in outcomes


def test_interruption_keeps_no_partial_analysis_and_next_run_resumes(workspace):
    _, payload = workspace
    seen = []

    def interrupt(entry):
        seen.append(entry)
        if len(seen) == 2:
            raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        execute(config(source("d4_news", payload), cycles=1), before_document=interrupt)
    assert Path("data/run-1/interrupted.json").is_file()
    assert not Path("data/run-1/report.json").exists()
    assert not Path("data/run-1/cycle-001/results.json").exists()
    assert AnalysisLedger(Path("data/state/analyses.sqlite3")).entries() == []
    resumed, _ = execute(config(source("d4_news", payload), cycles=1), "run-2")
    counts = resumed["cycles"][0]["counts"]
    assert counts["pending_resumed"] == counts["processed"] == counts["observed"]


@pytest.mark.parametrize(
    "change",
    [
        {"max_cycles": 0},
        {"max_cycles": 11},
        {"interval_seconds": -1},
        {"interval_seconds": 3601},
        {"max_records": 51},
        {"mode": "PRODUCTION"},
        {"extra": 1},
    ],
)
def test_limits_and_unknown_fields_are_refused(workspace, change):
    _, payload = workspace
    with pytest.raises(ContractError):
        load_config({**config(source("d4_news", payload)), **change})


def test_bounded_cycles_always_terminate(workspace):
    _, payload = workspace
    result, sleeps = execute(config(source("d4_news", payload), cycles=3))
    assert [c["cycle_id"] for c in result["cycles"]] == ["cycle-001", "cycle-002", "cycle-003"]
    assert len(sleeps) == 2 and result["run_trace"][-1] == "finalize"


def test_tampering_and_ledger_rewrites_are_refused(workspace):
    _, payload = workspace
    execute(config(source("d4_news", payload), cycles=1))
    path = Path("data/run-1/cycle-001/results.json")
    value = unseal(path)
    value["counts"]["processed"] += 1
    path.unlink()
    save(path, value)
    with pytest.raises(ContractError):
        reopen(Path("data/run-1"), Path("data/state"))
    database = sqlite3.connect("data/state/analyses.sqlite3")
    for statement in ("UPDATE analyses SET outcome='X'", "DELETE FROM analyses"):
        with pytest.raises(sqlite3.DatabaseError, match="D4_LEDGER_APPEND_ONLY"):
            database.execute(statement)
    database.close()


def test_existing_output_is_never_reused(workspace):
    _, payload = workspace
    cfg = config(source("d4_news", payload), cycles=1)
    execute(cfg)
    with pytest.raises(ContractError):
        execute(cfg)


def test_cli_runs_and_reopens(workspace, capsys):
    root, payload = workspace
    cfg_path = root / "d4.json"
    cfg_path.write_text(json.dumps(config(source("d4_news", payload), cycles=5)))
    assert (
        main(
            [
                "run",
                "--config",
                str(cfg_path),
                "--state",
                "data/state",
                "--output",
                "data/cli",
                "--cycles",
                "2",
                "--interval",
                "0",
            ]
        )
        == 0
    )
    report = json.loads(capsys.readouterr().out)
    assert len(report["cycles"]) == 2
    assert main(["reopen", "--state", "data/state", "--output", "data/cli"]) == 0
    assert json.loads(capsys.readouterr().out) == report


def test_live_collect_mode_uses_the_injected_client_without_replay(workspace, monkeypatch):
    forbid_network(monkeypatch)
    _, payload = workspace
    cfg = config(source("d4_news", payload), cycles=1)
    cfg["mode"] = "LIVE_COLLECT"
    cfg["sources"][0].update(replay=None, replay_sha256=None)
    calls = []

    class Client:
        def fetch(self, url):
            calls.append(url)
            return payload.read_bytes()

    result, _ = execute(cfg, live_client=lambda s: Client())
    assert calls == ["https://example.org/d4_news/feed.xml"]
    assert result["cycles"][0]["counts"]["processed"] > 0
    replay = config(source("d4_news", payload))
    replay["sources"][0]["replay"] = None
    with pytest.raises(ContractError, match="D4_CONFIG_REPLAY_REQUIRED"):
        load_config(replay)


def test_crash_between_receipt_and_ledger_never_confirms_and_reruns(workspace, monkeypatch):
    _, payload = workspace
    cfg = config(source("d4_news", payload), cycles=1)

    def crash(self, entries):
        raise OSError("simulated crash after the cycle receipt")

    with monkeypatch.context() as patched:
        patched.setattr(AnalysisLedger, "record", crash)
        with pytest.raises(OSError):
            execute(cfg)
    # O ciclo ficou selado, mas nada foi confirmado no livro nem no relatório.
    assert Path("data/run-1/cycle-001/receipt.json").is_file()
    assert Path("data/run-1/interrupted.json").is_file()
    assert not Path("data/run-1/report.json").exists()
    assert AnalysisLedger(Path("data/state/analyses.sqlite3")).entries() == []
    # Semântica de ao menos uma vez: a execução seguinte reanalisa os pendentes.
    resumed, _ = execute(cfg, "run-2")
    counts = resumed["cycles"][0]["counts"]
    assert counts["pending_resumed"] == counts["processed"] == counts["observed"]


def test_ledger_batch_is_atomic(workspace):
    ledger = AnalysisLedger(Path("data/ledger.sqlite3"))
    entry = {
        "document_id": "d",
        "document_version": "v",
        "configuration_sha256": "c",
        "run_id": "r",
        "cycle_id": "cycle-001",
        "selection_key": "k",
        "row_sha256": "h",
        "outcome": "ANALYZED",
        "recorded_at": "2026-11-18T00:00:00+00:00",
    }
    with pytest.raises(ContractError, match="D4_LEDGER_DUPLICATE_ANALYSIS"):
        ledger.record([entry, dict(entry)])
    assert ledger.entries() == []
    ledger.record([entry])
    with pytest.raises(ContractError, match="D4_LEDGER_DUPLICATE_ANALYSIS"):
        ledger.record([entry])
    assert len(ledger.entries()) == 1


def test_reference_only_items_store_no_text(workspace):
    _, payload = workspace
    execute(config(source("d4_other", payload), approved=[], cycles=1))
    results = unseal(Path("data/run-1/cycle-001/results.json"))
    assert results["processed"] == []
    for item in results["observed"]:
        assert set(item) == {
            "source_id",
            "external_id",
            "document_id",
            "document_version",
            "content_sha256",
            "ingestion_outcome",
        }
    text = Path("data/run-1/cycle-001/results.json").read_text(encoding="utf-8")
    assert "Carbapenem" not in text and "wastewater" not in text

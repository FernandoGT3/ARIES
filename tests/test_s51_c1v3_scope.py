"""C1-v3 aggregate scope ledger: ceilings, exclusivity, concurrency, audit (offline)."""

from __future__ import annotations

import multiprocessing
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _path in ("extensions", "experimental"):
    if str(ROOT / _path) not in sys.path:
        sys.path.insert(0, str(ROOT / _path))

from s39_p import storage  # noqa: E402
from s51_b_c1v3 import scope as c1v3_scope  # noqa: E402

from aries.contracts import ContractError  # noqa: E402

NOW = datetime(2026, 11, 15, 12, tzinfo=timezone.utc)


@pytest.fixture
def ledger(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "data").mkdir()
    scope = {
        "ledger_directory": str(tmp_path / "data" / "scope-ledger"),
        "limits": c1v3_scope.LIMITS,
        "reference": "TEST_ONLY",
        "authorized_phases": list(c1v3_scope.PHASE_ORDER),
        "authorized_slots": 36,
    }
    return c1v3_scope.ScopeLedger(scope)


def charge(ledger: Any, phase: str, key: str, tokens: int = 2000) -> dict[str, Any]:
    return ledger.charge(
        phase,
        key,
        request_sha256="0" * 64,
        prompt_tokens=tokens,
        output_reserve_tokens=1024,
        session_id="TEST_ONLY",
        at=NOW,
    )


def test_phases_share_one_aggregate_and_each_keeps_its_own_ceiling(ledger):
    for n in range(13):
        charge(ledger, "A06", f"r{n:02d}-A06")
    with pytest.raises(ContractError, match="C1V3_SCOPE_PHASE_EXHAUSTED"):
        charge(ledger, "A06", "r99-A06")  # saved calls are never moved between phases
    for n in range(7):
        charge(ledger, "A08_ISO", f"r{n:02d}-A08ISO")
    used = ledger.usage()
    assert used["calls"] == 20 and used["phase_calls"]["A06"] == 13
    assert used["reserved_tokens"] == 20 * 3024
    with pytest.raises(ContractError, match="C1V3_SCOPE_ITEM_ALREADY_CHARGED"):
        charge(ledger, "A06", "r00-A06")  # zero retry: the same item is never charged twice
    with pytest.raises(ContractError, match="C1V3_SCOPE_PHASE_UNKNOWN"):
        charge(ledger, "R-R2", "x")


def test_the_total_and_token_ceilings_block_before_any_claim(ledger):
    for n in range(13):
        charge(ledger, "A06", f"a{n}")
    for n in range(39):
        charge(ledger, "A08", f"b{n}")
    for n in range(7):
        charge(ledger, "A08_ISO", f"c{n}")
    for n in range(26):
        charge(ledger, "R2", f"d{n}")
    assert ledger.usage()["calls"] == 85
    for phase in ("A06", "A08", "R2"):
        with pytest.raises(ContractError, match="C1V3_SCOPE_CALLS_EXHAUSTED"):
            charge(ledger, phase, "extra")


def test_token_ceiling(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "data").mkdir()
    limits = {**c1v3_scope.LIMITS, "reserved_tokens": 10_000}
    small = c1v3_scope.ScopeLedger(
        {
            "ledger_directory": str(tmp_path / "data" / "l"),
            "limits": limits,
            "authorized_phases": ["A06"],
        }
    )
    charge(small, "A06", "a", tokens=4000)
    with pytest.raises(ContractError, match="C1V3_SCOPE_TOKENS_EXHAUSTED"):
        charge(small, "A06", "b", tokens=6000)
    assert small.usage()["calls"] == 1  # a refused charge leaves no trace


def test_session_slots_include_reserves(ledger):
    ledger.reserve_slots("a06", "A06", 6, NOW)
    ledger.reserve_slots("a08", "A08", 27, NOW)
    with pytest.raises(ContractError, match="C1V3_SCOPE_SLOTS_EXHAUSTED"):
        ledger.reserve_slots("iso", "A08_ISO", 4, NOW)
    ledger.reserve_slots("iso", "A08_ISO", 3, NOW)
    with pytest.raises(ContractError, match="C1V3_SCOPE_CAMPAIGN_ALREADY_RESERVED"):
        ledger.reserve_slots("iso", "A08_ISO", 1, NOW)
    assert ledger.usage()["session_slots"] == 36


def _race(directory: str, key: str, queue: Any) -> None:
    led = c1v3_scope.ScopeLedger(
        {"ledger_directory": directory, "limits": c1v3_scope.LIMITS, "authorized_phases": ["A06"]}
    )
    try:
        charge(led, "A06", key)
        queue.put("OK")
    except ContractError as error:
        queue.put(str(error))


def test_concurrent_sessions_cannot_spend_the_last_call(ledger):
    for n in range(12):
        charge(ledger, "A06", f"r{n:02d}")
    context = multiprocessing.get_context("spawn")
    queue = context.Queue()
    workers = [
        context.Process(target=_race, args=(str(ledger.root), f"last-{n}", queue)) for n in range(6)
    ]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(30)
    results = sorted(queue.get(timeout=5) for _ in workers)
    assert results.count("OK") == 1
    assert results.count("C1V3_SCOPE_PHASE_EXHAUSTED") == 5
    assert ledger.usage()["phase_calls"]["A06"] == 13


def test_the_ledger_is_rebuilt_from_sealed_files_and_tampering_is_refused(ledger):
    charge(ledger, "A06", "r01")
    path = ledger.root / "charges" / "A06--r01.json"
    rebuilt = ledger.usage()["charges"][0]
    assert rebuilt == storage.unseal(path) and rebuilt["key"] == "r01"
    path.chmod(0o600)
    path.write_text(path.read_text().replace('"r01"', '"r02"'))
    with pytest.raises(ContractError):
        ledger.usage()


def test_phases_not_yet_authorized_are_refused(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "data").mkdir()
    only_a06 = c1v3_scope.ScopeLedger(
        {
            "ledger_directory": str(tmp_path / "data" / "l"),
            "limits": c1v3_scope.LIMITS,
            "authorized_phases": ["A06"],
        }
    )
    charge(only_a06, "A06", "a")
    with pytest.raises(ContractError, match="C1V3_SCOPE_PHASE_NOT_AUTHORIZED"):
        charge(only_a06, "A08", "b")


def test_reconciliation_separates_charges_claims_sends_and_failures(ledger):
    from s49.executor import Generation
    from s51_b_c1_diagnostic.registry import Registry

    keys = ["sent", "claimed", "charged", "lost", "unpaid"]
    decision = {
        "phase": "A06",
        "registry_directory": str(ledger.root.parent / "registry-a06"),
        "items": [
            {
                "key": k,
                "request_sha256": "0" * 64,
                "prompt_tokens": 2000,
                "output_reserve_tokens": 1024,
            }
            for k in keys
        ],
        "groups": [keys[:3], keys[3:]],
        "max_total_tokens": 5 * 3024,
    }
    registry = Registry(decision)
    for key in keys[:4]:
        charge(ledger, "A06", key)
    for key in ("sent", "claimed", "lost", "unpaid"):
        registry.claim(
            key,
            session_id="S",
            request_sha256="0" * 64,
            prompt_tokens=2000,
            output_reserve_tokens=1024,
        )
    registry.transport_started("sent", "S")
    generation = Generation(
        final="{}",
        provenance="LIVE",
        request_sha256="0" * 64,
        duration_seconds=1.0,
        usage={"total_tokens": 1},
        endpoint_sent=True,
    )
    digest = registry.retain("sent", generation)
    registry.finish(
        "sent",
        session_id="S",
        status="SUCCEEDED",
        reason=None,
        usage=None,
        response_sha256=digest,
        started=NOW,
    )
    # Transport started, then the connection failed: the model may have run.
    registry.transport_started("lost", "S")
    registry.finish(
        "lost",
        session_id="S",
        status="OPERATIONAL_ERROR",
        reason="Timeout",
        usage=None,
        response_sha256=None,
        started=NOW,
    )
    report = c1v3_scope.reconcile(ledger.scope, [decision])
    states = {r["key"]: r["state"] for r in report["items"]}
    remote = {r["key"]: r["remote_execution"] for r in report["items"]}
    assert states.pop("lost") == "OPERATIONAL_ERROR_REMOTE_UNKNOWN"
    assert remote == {
        "sent": "RESPONSE_RETAINED",
        "claimed": "NOT_SENT",
        "charged": "NOT_SENT",
        "lost": "UNKNOWN",
    }
    assert report["remote_outcome_unknown"] == 1 and report["not_sent"] == 2
    assert states == {
        "sent": "SENT_SUCCEEDED",
        "claimed": "CLAIMED_NO_TRANSPORT",
        "charged": "CHARGED_NOT_CLAIMED",
    }
    assert report["charged"] == 4 and report["claimed"] == 3
    assert report["transport_started"] == 2 and report["inferences_with_retained_response"] == 1
    assert report["anomalies"] == [
        {"phase": "A06", "key": "unpaid", "state": "CLAIMED_NOT_CHARGED"}
    ]
    assert report["refunds"] == 0
    assert ledger.usage()["calls"] == 4  # nothing was returned to the balance


def test_the_initial_a06_authorization_caps_slots_below_the_scope(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "data").mkdir()
    a06_only = c1v3_scope.ScopeLedger(
        {
            "ledger_directory": str(tmp_path / "data" / "l"),
            "limits": c1v3_scope.LIMITS,
            "authorized_phases": ["A06"],
            "authorized_slots": 6,
        }
    )
    with pytest.raises(ContractError, match="C1V3_SCOPE_SLOTS_EXHAUSTED"):
        a06_only.reserve_slots("a06-too-big", "A06", 7, NOW)
    a06_only.reserve_slots("a06", "A06", 6, NOW)  # five groups plus one reserve
    with pytest.raises(ContractError, match="C1V3_SCOPE_SLOTS_EXHAUSTED"):
        a06_only.reserve_slots("a06-again", "A06", 1, NOW)


def test_the_issuance_command_fails_closed_and_writes_nothing(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "data").mkdir()
    missing = str(tmp_path / "data" / "missing")
    args = [
        "--dry-run",
        *("--corpus", missing, "--corpus-sha256", "0" * 64),
        *("--c1-batch", missing, "--c1-ledger", missing),
        *("--gcp-authorization", missing, "--f-authorization", missing),
        *("--stage-a", missing, "--ledger", str(tmp_path / "data" / "ledger")),
        *("--authorized-phases", "A06", "--authorized-slots", "6", "--budget-usd", "1.34"),
        *("--expires-at", "2027-01-06T12:00:00+00:00", "--approved-by", "TEST_ONLY"),
        *("--reference", "TEST_ONLY", "--provenance", "TEST_ONLY"),
        *("--output", str(tmp_path / "data" / "scope.json")),
    ]
    assert c1v3_scope.main(args) == 2
    assert '"status": "FAIL"' in capsys.readouterr().out
    assert sorted(p.name for p in (tmp_path / "data").iterdir()) == []

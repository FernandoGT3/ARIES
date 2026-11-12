"""Session pack: N pre-approved document sessions run in order by the existing driver.

Same boundaries as the driver tests: only cloud, tunnel, watchdog process, tokenizer,
guest probe and HTTP worker are synthetic. S41, S42/S43, the S43 cleanup, the ledger,
the runner, `gcp_resumability` and the pack assembler run the real code.
"""

from __future__ import annotations

import json
import sys
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))

from s39_p import storage
from s42_p import cloud
from s43_p import safety
from s51_b_c1.runner import runner_implementation
from s51_b_c1_operational import driver
from s51_b_c1_operational.assembly import Budget, Environment, Window, assemble_pack
from test_s43_p_rehearsal_operational import instance
from test_s51_a import request_data as request_data
from test_s51_a_v2 import v2 as v2
from test_s51_b_c1_gcp_resumability import authored_corpus as authored_corpus
from test_s51_b_c1_operational_driver import (
    _mutations,
    _next_dossier,
    _recover_scheduling,
    _reopen,
    _replace,
    _sealed_files,
)
from test_s51_b_c1_operational_driver import assembly as assembly

from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint

WINDOW = Window(stop=30, termination=31, finish=35, incident=40)
BUDGET = Budget(1.0, 0.25, 0.25)


@pytest.fixture
def issued(assembly):
    """Rank 1 through a v2 dossier, then a clean readback: where a pack is issued from."""
    result = driver.execute(assembly.inputs)
    assert result["scheduling_cleanup"] == {"status": "NOT_AUTHORIZED", "code": None}
    # A v2 session keeps the historical behaviour: its scheduling stays configured.
    assert assembly.fake.describe(1)["scheduling"].get("terminationTime") is not None
    _recover_scheduling(assembly.fake)
    return assembly


def _environment(ctx: Any, prefix: str = "pack") -> Environment:
    decisions = ctx.root / "decisions"
    decisions.mkdir(exist_ok=True)
    return Environment(
        corpus=str(ctx.root / "corpus"),
        authorization=str(ctx.grants / "authorization"),
        local_authorization=str(ctx.grants / "local_authorization"),
        rights=str(ctx.grants / "rights"),
        decisions=str(decisions),
        known_hosts=str(ctx.known),
        api_key=str(ctx.root / "api-key"),
        ssh_key=str(ctx.root / "ssh"),
        batch=str(ctx.root / "batch"),
        ledger=str(ctx.root / "ledger"),
        output_prefix=str(ctx.root / prefix),
        firewall_sha256=cloud.firewall_fingerprint(ctx.fake.firewall(1)),
        runtime_arguments_sha256="5" * 64,
        ssh_public_key_sha256="2" * 64,
        tunnel_arguments_sha256="4" * 64,
        cost_evidence="TEST_ONLY_COST",
        permissions_evidence="TEST_ONLY_PERMISSIONS",
        guest_history_evidence="TEST_ONLY_GUEST",
        minimum_available_bytes=1024**3,
    )


def _pack(
    assembly: Any,
    *,
    first: int = 2,
    last: int = 4,
    slots: int = 4,
    repeat: int = 1,
    pack_id: str = "p1",
    window: Window = WINDOW,
    readback: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return assemble_pack(
        _environment(assembly.ctx),
        readback=assembly.fake.describe(1) if readback is None else readback,
        token_preflight=assembly.ctx.exact.specification,
        pack_id=pack_id,
        approved_by="TEST_ONLY",
        provenance="TEST_ONLY_PACK",
        label="TEST_ONLY",
        first_rank=first,
        last_rank=last,
        slots=slots,
        t0=driver.utc() + timedelta(seconds=1),
        spacing=timedelta(seconds=1),
        window=window,
        budget=BUDGET,
        repeat_preclaim_abort=repeat,
        preflight=assembly.ctx.exact,
    )


def _run(assembly: Any, summary: dict[str, Any]) -> dict[str, Any]:
    return driver.run_pack(
        Path(summary["pack_directory"]), summary["pack_sha256"], assembly.ctx.exact
    )


def _count(fake: Any, marker: str) -> int:
    return sum(1 for call in fake.commands.calls if any(marker in value for value in call))


def _slot(summary: dict[str, Any], index: int) -> dict[str, Any]:
    result = Path(f"{summary['pack_directory']}-result")
    return storage.unseal(result / f"slot-{index:02d}.json")


def _ignore_clears(fake: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    original = fake.commands.run

    def run(args: list[str], timeout: float) -> dict[str, Any]:
        if "--clear-termination-time" in args:
            fake.commands.calls.append(list(args))
            return {}
        return original(args, timeout)

    monkeypatch.setattr(fake.commands, "run", run)


def test_pack_runs_the_range_with_one_decision_and_no_recovery(issued):
    fake = issued.fake
    sealed = _sealed_files(issued.inputs.path("batch"))
    starts_before = fake.commands.calls.count(["start"])
    summary = _pack(issued)
    readiness = summary["readiness"]
    assert readiness["status"] == "PACK_READINESS_PASS"
    assert readiness["next_rank"] == 2 and readiness["completed_documents"] == 1
    assert readiness["generation_authorized_by_this_command"] is False
    assert fake.commands.calls.count(["start"]) == starts_before  # assembly is offline
    result = _run(issued, summary)
    assert result["status"] == "PACK_COMPLETED"
    assert result["stop_reason"] == "PACK_RANGE_COMPLETED"
    assert result["slots_used"] == 3 and result["documents_completed"] == 3
    assert result["next_rank"] == 5 and result["batch_status"] == "RESUMABLE"
    state = _reopen(issued.inputs)
    assert state["completed_documents"] == 4
    assert all(session["ledger"]["status"] == "TERMINATED" for session in state["sessions"])
    pack = storage.unseal(Path(summary["pack_directory"]) / "pack.json")
    pack_sessions = [slot["session_id"] for slot in pack["slots"]]
    assert [s["ledger"]["session_id"] for s in state["sessions"][1:]] == pack_sessions[:3]
    # Rank-1 evidence is preserved byte for byte; the scientific producer is unchanged.
    after = _sealed_files(issued.inputs.path("batch"))
    assert {name: after[name] for name in sealed} == sealed
    assert state["manifest"]["producer"] == runner_implementation()
    # Per slot: one START, one STOP, one protected scheduling and its own clear.
    assert fake.commands.calls.count(["start"]) == starts_before + 3
    assert fake.commands.calls.count(["stop"]) == starts_before + 3
    assert _count(fake, "--termination-time=") == 1 + 3
    assert _count(fake, "--clear-termination-time") == 3
    assert safety.scheduling_evidence(fake.describe(1)).termination_time is None
    for index in (1, 2, 3):
        slot = _slot(summary, index)
        assert slot["status"] == "DOCUMENT_SESSION_COMPLETED" and slot["rank"] == index + 1
        assert slot["scheduling_cleanup"] == {"status": "CLEARED", "code": None}
    # The spare slot never started: no outputs, decision unused.
    spare = pack["slots"][3]["dossier_directory"]
    assert not Path(f"{spare}-audit").exists() and not Path(f"{spare}-output").exists()
    assert not (Path(spare) / "execution-intent.json").exists()


def test_unconfirmed_cleanup_stops_the_pack_and_keeps_the_next_plan_blocked(issued, monkeypatch):
    fake = issued.fake
    _ignore_clears(fake, monkeypatch)
    summary = _pack(issued)
    result = _run(issued, summary)
    assert result["status"] == "PACK_STOPPED"
    assert result["stop_reason"] == "SLOT_REQUIRES_REVIEW" and result["slots_used"] == 1
    slot = _slot(summary, 1)
    # The document outcome is sealed; only the operational cleanup is unconfirmed.
    assert slot["status"] == "DOCUMENT_SESSION_COMPLETED"
    assert slot["scheduling_cleanup"]["status"] == "UNCONFIRMED"
    assert result["next_rank"] == 3
    assert fake.commands.calls.count(["start"]) == 2  # rank 1 + slot 1, nothing else
    with pytest.raises(ContractError, match="PREEXISTING_SCHEDULING_REVIEW_REQUIRED"):
        safety.prepare_shutdown_plan(
            fake.describe(1),
            prepared_at_utc=driver.utc().isoformat(),
            start_not_before_utc=(driver.utc() + timedelta(minutes=1)).isoformat(),
            termination_time_utc=(driver.utc() + timedelta(minutes=30)).isoformat(),
            shutdown_reserve_seconds=300,
            authorization_reference="TEST_ONLY_NEXT",
        )


@pytest.mark.parametrize("repeat", [1, 0])
def test_abort_before_session_claim_repeats_the_rank_only_if_approved(issued, monkeypatch, repeat):
    fake = issued.fake
    original = driver.DocumentControl.open_tunnel
    failures = {"left": 1}

    def open_tunnel(self, boot_until):
        if failures["left"]:
            failures["left"] -= 1
            raise ContractError("SSH_FAILURE_UNCLASSIFIED")
        return original(self, boot_until)

    monkeypatch.setattr(driver.DocumentControl, "open_tunnel", open_tunnel)
    ledger_before = _reopen(issued.inputs)["ledger"]
    summary = _pack(issued, repeat=repeat)
    result = _run(issued, summary)
    first = _slot(summary, 1)
    assert first["status"] == "ABORTED" and first["calls"] == 0 and first["rank"] == 2
    assert first["shutdown"] == "TERMINATED" and first["next_rank"] == 2
    # Even an aborted slot clears its own scheduling.
    assert first["scheduling_cleanup"]["status"] == "CLEARED"
    if repeat:
        assert result["stop_reason"] == "PACK_RANGE_COMPLETED"
        assert result["repeats"] == {"2": 1} and result["documents_completed"] == 3
        assert _slot(summary, 2)["rank"] == 2 and result["next_rank"] == 5
    else:
        assert result["stop_reason"] == "SLOT_REQUIRES_REVIEW" and result["slots_used"] == 1
        assert _reopen(issued.inputs)["ledger"] == ledger_before
        assert safety.scheduling_evidence(fake.describe(1)).termination_time is None


def test_a_foreign_session_inside_the_range_stops_the_pack_before_mutation(issued):
    fake = issued.fake
    summary = _pack(issued)
    # Someone runs rank 2 outside the pack (a v2 dossier) after the pack was issued.
    foreign = _next_dossier(issued, name="foreign", session_id="s51-c1-foreign-rank2")
    assert driver.execute(foreign)["status"] == "DOCUMENT_SESSION_COMPLETED"
    _recover_scheduling(fake)
    before = _mutations(fake)
    result = _run(issued, summary)
    assert result["stop_reason"] == "SLOT_REJECTED"
    assert _slot(summary, 1)["code"] == "C1_BATCH_ADMISSION_MISMATCH"
    assert _mutations(fake) == before


def test_tampered_or_revoked_pack_is_rejected_without_mutation(issued):
    fake = issued.fake
    summary = _pack(issued)
    directory = Path(summary["pack_directory"])
    pack = storage.unseal(directory / "pack.json")
    before = _mutations(fake)
    with pytest.raises(ContractError, match="C1_PACK_CHANGED"):
        driver.pack_readiness(directory, "0" * 64, issued.ctx.exact)
    for name, change in (
        ("revoked", {"revoked": True}),
        ("foreign-range", {"rank_range": {"first": 2, "last": 6}}),
    ):
        other = issued.ctx.root / f"pack-{name}"
        other.mkdir()
        storage.save(other / "pack.json", {**pack, **change})
        changed = fingerprint({**pack, **change})
        code = "C1_PACK_INVALID" if name == "revoked" else "C1_PACK_SLOT_MISMATCH"
        with pytest.raises(ContractError, match=code):
            driver.pack_readiness(other, changed, issued.ctx.exact)
    assert _mutations(fake) == before
    assert not Path(f"{directory}-result").exists()


def test_late_slot_is_refused_before_any_mutation(issued, monkeypatch):
    fake = issued.fake
    summary = _pack(issued)
    slot = driver.pack_slot(
        storage.unseal(Path(summary["pack_directory"]) / "pack.json"), 1, issued.ctx.exact
    )
    # Boot + whole-document worst case, from the S42 config and S41 limits.
    assert slot.reserve_seconds() == 300 + 180 + 180 + 3 * (30 + 15 + 185) + 60
    assert issued.inputs.reserve_seconds() == (
        issued.inputs.config.boot_seconds + issued.inputs.limits.attempt_seconds
    )
    monkeypatch.setattr(driver.Inputs, "reserve_seconds", lambda self: 10**6)
    before = _mutations(fake)
    result = _run(issued, summary)
    assert result["stop_reason"] == "SLOT_REJECTED"
    assert _slot(summary, 1)["code"] == "SESSION_RESERVE_INSUFFICIENT"
    assert _mutations(fake) == before


def _pack_outputs(ctx: Any) -> list[Path]:
    return sorted(ctx.root.glob("pack-*")) + sorted((ctx.root / "decisions").glob("*"))


@pytest.mark.parametrize(
    ("changes", "code"),
    [
        (
            {"window": Window(stop=20, termination=21, finish=25, incident=30)},
            "PACK_WINDOW_TOO_SHORT",
        ),
        (
            {"window": Window(stop=50, termination=55, finish=59, incident=60)},
            "PACK_PARAMETERS_INVALID",
        ),
        ({"first": 3, "last": 4}, "C1_BATCH_NOT_AT_FIRST_RANK"),
        ({"slots": 2}, "PACK_PARAMETERS_INVALID"),
        ({"pack_id": "bad id"}, "PACK_PARAMETERS_INVALID"),
    ],
)
def test_assembler_refuses_invalid_packs_and_writes_nothing(issued, changes, code):
    with pytest.raises(ContractError, match=code):
        _pack(issued, **changes)
    assert _pack_outputs(issued.ctx) == []


def test_assembler_refuses_a_residual_scheduling_and_writes_nothing(issued):
    residual = instance()
    residual["scheduling"].update(
        terminationTime=(driver.utc() + timedelta(minutes=5)).isoformat(),
        instanceTerminationAction="STOP",
    )
    with pytest.raises(ContractError, match="PREEXISTING_SCHEDULING_REVIEW_REQUIRED"):
        _pack(issued, readback=residual)
    assert _pack_outputs(issued.ctx) == []


def test_assembled_slots_are_concrete_human_decisions_bound_by_hash(issued):
    summary = _pack(issued)
    pack = storage.unseal(Path(summary["pack_directory"]) / "pack.json")
    assert pack["kind"] == "HUMAN_DECISION" and pack["approved_by"] == "TEST_ONLY"
    sessions = [slot["session_id"] for slot in pack["slots"]]
    assert len(set(sessions)) == 4
    leases, plans = set(), set()
    for index, entry in enumerate(pack["slots"], 1):
        inputs = driver.pack_slot(pack, index, issued.ctx.exact)
        assert inputs.slot and inputs.rank == 2 and inputs.plan["pack"]["slot"] == index
        assert inputs.execution["kind"] == "HUMAN_DECISION"
        assert inputs.execution["session_id"] == entry["session_id"]
        assert inputs.cleanup_authorization["shutdown_plan_sha256"] == inputs.shutdown.sha256
        assert inputs.cleanup_authorization["expires_at"] == inputs.shutdown.termination_time_utc
        leases.add(inputs.execution["watchdog_lease_sha256"])
        plans.add(inputs.shutdown.sha256)
    # One lease and one S43 plan per slot: no physical session is shared.
    assert len(leases) == len(plans) == 4


def test_pack_readiness_cli_is_dry(issued, monkeypatch, capsys):
    fake = issued.fake
    summary = _pack(issued)
    monkeypatch.setattr(driver, "LlamaCppTokenCounter", lambda *a: None)
    monkeypatch.setattr(driver, "Preflight", lambda spec, counter: issued.ctx.exact)
    before = _mutations(fake)
    arguments = [
        summary["pack_directory"],
        summary["pack_sha256"],
        "--pack",
        "--tokenizer-runtime",
        "r",
        "--model",
        "m",
    ]
    assert driver.main(arguments) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "PACK_READINESS_PASS" and report["slots"] == 4
    assert driver.main([summary["pack_directory"], "0" * 64, *arguments[2:]]) == 2
    assert json.loads(capsys.readouterr().out) == {"status": "FAIL", "code": "C1_PACK_CHANGED"}
    assert _mutations(fake) == before
    assert not Path(f"{summary['pack_directory']}-result").exists()


def test_pack_code_stays_outside_the_scientific_producer():
    producer = runner_implementation()
    bound = driver.implementation()
    for name in (
        "extensions/s51_b_c1_operational/driver.py",
        "extensions/s51_b_c1_operational/assembly.py",
        "extensions/s43_p/session_cleanup.py",
    ):
        assert name not in producer and name in bound


def test_interruption_between_slots_preserves_work_and_needs_a_new_pack(issued, monkeypatch):
    fake = issued.fake
    summary = _pack(issued)
    calls = {"wait": 0}
    real_wait = driver.wait_until

    def wait_until(instant, sleep=None):
        calls["wait"] += 1
        if calls["wait"] == 2:
            raise KeyboardInterrupt  # operator stops the pack before slot 2
        real_wait(instant)

    monkeypatch.setattr(driver, "wait_until", wait_until)
    with pytest.raises(KeyboardInterrupt):
        _run(issued, summary)
    # Slot 1 is complete, sealed and cleared; nothing of slot 2 was mutated.
    slot = _slot(summary, 1)
    assert slot["status"] == "DOCUMENT_SESSION_COMPLETED"
    assert slot["scheduling_cleanup"]["status"] == "CLEARED"
    state = _reopen(issued.inputs)
    assert state["status"] == "RESUMABLE" and state["next_rank"] == 3
    assert fake.commands.calls.count(["start"]) == 2
    assert not Path(f"{summary['pack_directory']}-result/pack-result.json").exists()
    # The interrupted pack cannot be resumed or run again ...
    monkeypatch.setattr(driver, "wait_until", real_wait)
    before = _mutations(fake)
    with pytest.raises(ContractError, match="C1_PACK_OUTPUT_OVERLAP"):
        _run(issued, summary)
    assert _mutations(fake) == before
    # ... a new pack is issued from the new batch state, with no Recovery A.
    resumed = _pack(issued, first=3, last=4, slots=2, pack_id="p2")
    assert resumed["readiness"]["next_rank"] == 3
    result = _run(issued, resumed)
    assert result["stop_reason"] == "PACK_RANGE_COMPLETED" and result["next_rank"] == 5


def test_a_completed_pack_cannot_run_again(issued):
    fake = issued.fake
    summary = _pack(issued)
    assert _run(issued, summary)["stop_reason"] == "PACK_RANGE_COMPLETED"
    before = _mutations(fake)
    ledger = _reopen(issued.inputs)["ledger"]
    with pytest.raises(ContractError):
        _run(issued, summary)
    assert _mutations(fake) == before and _reopen(issued.inputs)["ledger"] == ledger


@pytest.mark.parametrize(
    ("slot", "artifact", "change", "code"),
    [
        (2, "execution", {"revoked": True}, "S51_C1_GCP_EXECUTION_NOT_AUTHORIZED"),
        (1, "cleanup", {"reference": "OTHER"}, "C1_CLEANUP_AUTHORIZATION_CHANGED"),
        (3, "shutdown", {"revoked": True}, "SHUTDOWN_AUTHORIZATION_INVALID"),
    ],
)
def test_any_invalid_slot_authorization_blocks_the_whole_pack_before_mutation(
    issued, slot, artifact, change, code
):
    fake = issued.fake
    summary = _pack(issued)
    pack = storage.unseal(Path(summary["pack_directory"]) / "pack.json")
    directory = Path(pack["slots"][slot - 1]["dossier_directory"])
    dossier = storage.unseal(directory / "dossier.json")
    path = {
        "execution": Path(dossier["paths"]["execution_authorization"]),
        "cleanup": directory / driver.CLEANUP_AUTHORIZATION,
        "shutdown": directory / "shutdown-authorization.json",
    }[artifact]
    _replace(path, **change)
    before = _mutations(fake)
    with pytest.raises(ContractError, match=code):
        driver.pack_readiness(
            Path(summary["pack_directory"]), summary["pack_sha256"], issued.ctx.exact
        )
    with pytest.raises(ContractError, match=code):
        _run(issued, summary)
    assert _mutations(fake) == before
    assert not Path(f"{summary['pack_directory']}-result").exists()


def test_admission_mismatch_is_a_contract_error_even_without_checkpoints(issued, monkeypatch):
    summary = _pack(issued)
    slot = driver.pack_slot(
        storage.unseal(Path(summary["pack_directory"]) / "pack.json"), 1, issued.ctx.exact
    )
    v2 = _next_dossier(issued)
    empty = {
        "status": "RESUMABLE",
        "next_rank": 1,
        "completed_documents": 0,
        "checkpoints": [],
        "sessions": [],
        "manifest": {},
    }
    monkeypatch.setattr(driver, "_reopen_batch", lambda inputs: empty)
    for inputs in (v2, slot):
        with pytest.raises(ContractError, match="C1_BATCH_ADMISSION_MISMATCH"):
            driver.admit_batch(inputs)


def test_a_pack_slot_never_runs_alone_from_the_cli(issued, monkeypatch, capsys):
    fake = issued.fake
    summary = _pack(issued)
    entry = storage.unseal(Path(summary["pack_directory"]) / "pack.json")["slots"][0]
    monkeypatch.setattr(driver, "LlamaCppTokenCounter", lambda *a: None)
    monkeypatch.setattr(driver, "Preflight", lambda spec, counter: issued.ctx.exact)
    before = _mutations(fake)
    arguments = [entry["dossier_directory"], entry["dossier_sha256"], "--execute-live"]
    assert driver.main([*arguments, "--tokenizer-runtime", "r", "--model", "m"]) == 2
    assert json.loads(capsys.readouterr().out) == {
        "status": "FAIL",
        "code": "C1_SLOT_REQUIRES_PACK",
    }
    assert _mutations(fake) == before

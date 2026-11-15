"""C1-v3 operational part of E2: decision, session executor, campaigns, entrypoint.

Offline only: an authored sealed C1-v2 batch, the C1/F fake GCP boundaries and a
synthetic HTTP worker (guard, counters, registry, S41/S42/S43 lifecycle are real).
No network, model, GCP or real E23 document is used.
"""

from __future__ import annotations

import stat
import sys
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _path in ("extensions", "experimental"):
    if str(ROOT / _path) not in sys.path:
        sys.path.insert(0, str(ROOT / _path))

from s39_p import storage  # noqa: E402
from s49.protocol import http_payload  # noqa: E402
from s51_b_c1.gcp_resumability import reopen_gcp_live_resumable  # noqa: E402
from s51_b_c1.runner import runner_implementation  # noqa: E402
from s51_b_c1_diagnostic import binding as f_binding  # noqa: E402
from s51_b_c1_diagnostic.registry import Registry  # noqa: E402
from s51_b_c1_operational import driver  # noqa: E402
from s51_b_c1v3 import binding, phases, prompts  # noqa: E402
from s51_b_c1v3 import campaign as c1v3_campaign  # noqa: E402
from s51_b_c1v3 import decision as c1v3_decision  # noqa: E402
from s51_b_c1v3 import driver as c1v3_driver  # noqa: E402
from s51_b_c1v3 import scope as c1v3_scope  # noqa: E402
from s51_b_c1v3 import session as c1v3_session  # noqa: E402
from test_s51_a import request_data as request_data  # noqa: E402
from test_s51_a_v2 import v2 as v2  # noqa: E402
from test_s51_b_c1 import _gcp_runtime_evidence  # noqa: E402
from test_s51_b_c1 import authored_corpus as authored_corpus  # noqa: E402
from test_s51_b_c1_diagnostic import BUDGET, WINDOW, InjectedExecutor, _seal_c1_batch  # noqa: E402
from test_s51_b_c1_operational_driver import _sealed_files  # noqa: E402
from test_s51_b_c1_operational_driver import assembly as assembly  # noqa: E402
from test_s51_b_c1_pack import _count, _environment  # noqa: E402

from aries.contracts import ContractError  # noqa: E402
from aries.extraction.workflow import file_hash  # noqa: E402
from aries.preprocessing.contracts import fingerprint  # noqa: E402

C1_SESSION_SHA256 = "4ace3c45dbfab9d7896022138f55cac5bf43a2aff9a0b754fe4c992054c95df2"
F_SHA256 = "db2b775a787d96203459aea0e4ae1994eb606028d7a9b1ff79bfcc3b71b50867"


class SizedPreflight:
    """Exact-preflight fixture: fixed counts, A08 requests optionally oversized."""

    specification = {"test_only": True}

    def __init__(self, prompt: int = 2000, summary: int | None = None) -> None:
        self.prompt, self.summary, self.calls = prompt, summary, 0

    def check(self, payload: dict[str, Any], consumed: int) -> dict[str, Any]:
        del consumed
        self.calls += 1
        is_summary = "C1-v3 summarization guidance" in payload["messages"][0]["content"]
        prompt = self.summary if is_summary and self.summary is not None else self.prompt
        return {"prompt_tokens": prompt, "output_reserve_tokens": 1024}


@pytest.fixture
def c1v3(assembly, monkeypatch):
    """A sealed authored C1-v2 batch, its populations, and the C1-v3 boundaries."""
    ctx = assembly.ctx
    batch, ledger, _ = _seal_c1_batch(ctx.frozen, driver.utc(), ctx.root)
    c1 = reopen_gcp_live_resumable(batch, ledger, ctx.frozen)
    stages = [cp["result"]["stages"] for cp in c1["checkpoints"]]
    p13 = tuple(
        r
        for r, s in enumerate(stages, 1)
        if s["A05"]["status"] == "SUCCEEDED" and s["A05"]["result"]["label"] == "relevant"
    )
    p13 = p13[:13]  # E1 fixes 13 documents; the authored batch may route more
    p7 = tuple(r for r in p13 if stages[r - 1]["A06"]["status"] == "SUCCEEDED")[:7]
    # The authored batch has its own routing; the real P13/P7 are pinned in phases.
    monkeypatch.setattr(phases, "P13", p13)
    monkeypatch.setattr(phases, "P7", p7)
    exact = SizedPreflight()
    monkeypatch.setattr(c1v3_session, "require_versioned_live_entrypoint", lambda: None)
    monkeypatch.setattr(c1v3_campaign, "require_versioned_live_entrypoint", lambda: None)
    runtimes: dict[str, dict[str, Any]] = {}

    def runtime_for(execution: dict[str, Any], *args: Any, **kwargs: Any) -> dict[str, Any]:
        return runtimes.setdefault(execution["session_id"], _gcp_runtime_evidence(execution))

    monkeypatch.setattr(c1v3_session, "verify_gcp_runtime", runtime_for)
    by_request: dict[str, str] = {}
    sent: list[str] = []
    behaviour: dict[str, str] = {}

    class SyntheticExecutor:
        """Only the HTTP worker is synthetic; guard, counters and registry are real."""

        mode = "LIVE"

        def __init__(self, key, guard, **kwargs):
            self.calls, self.guard = 0, guard

        def invoke(self, request, doc):
            self.guard()
            self.calls += 1
            key = by_request[fingerprint(http_payload(request, doc))]
            sent.append(key)
            return InjectedExecutor(request["agent"], behaviour.get(key)).invoke(request, doc)

    monkeypatch.setattr(c1v3_session, "LiveExecutor", SyntheticExecutor)
    environment = replace(_environment(ctx, "c1v3"), batch=str(batch), ledger=str(ledger))
    scope, scope_path = _scope(ctx)
    return SimpleNamespace(
        assembly=assembly,
        ctx=ctx,
        c1=c1,
        exact=exact,
        scope=scope,
        scope_path=scope_path,
        environment=environment,
        sent=sent,
        behaviour=behaviour,
        by_request=by_request,
        files=(batch, ledger),
    )


def _stage_a(root: Path) -> Path:
    """An authored stand-in for the sealed Q-v2 stage A (only its two files are bound)."""
    directory = root / "qv2-private" / "A"
    if not directory.exists():
        directory.mkdir(parents=True)
        (directory / "seal.json").write_text('{"stage": "A", "test": true}')
        (directory / "inventory.json").write_text('{"documents": {}}')
    return directory


def _scope(ctx: Any, name: str = "scope", **changes: Any) -> tuple[dict[str, Any], Path]:
    now = driver.utc()
    value = c1v3_scope.build(
        ctx.frozen,
        ctx.authorization,
        stage_a=_stage_a(ctx.root),
        predecessor={
            "reference": ctx.authorization["reference"],
            "sha256": fingerprint(ctx.authorization),
            "c1_ledger_attempts": 43,
            "c1_ledger_cap": 69,
            "f3_registry_attempts": 12,
            "historical_attempts_total": 55,
            "status": "PRESERVED_NOT_RESET",
        },
        ledger=ctx.root / f"c1v3-{name}-ledger",
        approved_by="TEST_ONLY",
        reference="S51-C1V3-SCOPE-TEST-ONLY",
        provenance="TEST_ONLY_C1V3_SCOPE",
        received_at=now - timedelta(seconds=1),
        expires_at=driver.instant_from_json(ctx.authorization["expires_at"]),
        authorized_phases=["A06", "A08", "A08_ISO"],
        authorized_slots=36,
        budget_usd=8.0,
    )
    value.update(changes)
    path = ctx.root / "c1v3-scope" / f"{name}.json"
    path.parent.mkdir(exist_ok=True)
    storage.save(path, value)
    return value, path


def _decide(t: Any, phase: str, name: str, **kwargs: Any) -> tuple[dict[str, Any], Path]:
    preflight = kwargs.pop("preflight", t.exact)
    kwargs.setdefault("scope", t.scope)
    value = c1v3_decision.build(
        phase,
        t.ctx.frozen,
        t.c1,
        t.ctx.authorization,
        preflight,
        registry=t.ctx.root / f"c1v3-registry-{name}",
        approved_by="TEST_ONLY",
        reference=f"S51-C1V3-TEST-ONLY-{name}",
        provenance="TEST_ONLY_C1V3_DECISION",
        expires_at=driver.instant_from_json(t.ctx.authorization["expires_at"]),
        **kwargs,
    )
    path = t.ctx.root / "c1v3-decisions" / f"{name}.json"
    path.parent.mkdir(exist_ok=True)
    storage.save(path, value)
    t.by_request.update({i["request_sha256"]: i["key"] for i in value["items"]})
    return value, path


def _campaign(t: Any, path: Path, campaign_id: str, a06: Path | None = None, repeat: int = 1):
    return c1v3_campaign.assemble_campaign(
        t.environment,
        readback=t.assembly.fake.describe(1),
        decision=path,
        a06_decision=a06,
        scope=t.scope_path,
        campaign_id=campaign_id,
        approved_by="TEST_ONLY",
        provenance="TEST_ONLY_C1V3_CAMPAIGN",
        label="TEST_ONLY",
        t0=driver.utc() + timedelta(seconds=1),
        spacing=timedelta(seconds=1),
        window=WINDOW,
        budget=BUDGET,
        repeat_preclaim_abort=repeat,
        preflight=t.exact,
    )


def _run(t: Any, summary: dict[str, Any]) -> dict[str, Any]:
    return c1v3_campaign.run_campaign(
        Path(summary["campaign_directory"]), summary["campaign_sha256"], t.exact
    )


def _slot(summary: dict[str, Any], index: int) -> dict[str, Any]:
    return storage.unseal(
        Path(f"{summary['campaign_directory']}-result") / f"slot-{index:02d}.json"
    )


def _c1_files(batch: Path, ledger: Path) -> dict[str, str]:
    return {**_sealed_files(batch), "ledger": file_hash(ledger)}


def test_both_phases_run_once_per_item_with_private_retention(c1v3):
    t = c1v3
    before = _c1_files(*t.files)
    a06, a06_path = _decide(t, "A06", "a06")
    assert [i["rank"] for i in a06["items"]] == list(phases.P13)
    assert all(len(g) <= 3 for g in a06["groups"]) and a06["blocked"] == []
    assert a06["e1_sha256"] == binding.E1_SHA256
    assert a06["producer_sha256"] == fingerprint(binding.implementation())
    first = a06["items"][0]["key"]
    t.behaviour[first] = "INVALID"  # rejected by P: no A08 pair for that document
    summary = _campaign(t, a06_path, "a06x")
    assert summary["readiness"]["status"] == "C1V3_CAMPAIGN_READINESS_PASS"
    assert summary["readiness"]["generation_authorized_by_this_command"] is False
    assert t.assembly.fake.commands.calls.count(["start"]) == 0  # assembly is offline
    result = _run(t, summary)
    assert result["status"] == "C1V3_CAMPAIGN_COMPLETED", result
    keys = [k for g in a06["groups"] for k in g]
    assert t.sent == keys and len(set(t.sent)) == len(keys)
    assert result["sessions_completed"] == len(a06["groups"])
    registry = Registry(a06)
    for key in keys:
        response = registry.root / "items" / key / "response.json"
        assert stat.S_IMODE(response.stat().st_mode) == 0o600
        outcome = storage.unseal(registry.root / "items" / key / "outcome.json")
        assert outcome["response_sha256"] == file_hash(response)
        assert outcome["retry"] == 0 and outcome["fallback"] is False
    assert result["items"][first] == "INVALID_RESPONSE"
    starts = t.assembly.fake.commands.calls.count(["start"])
    assert starts == t.assembly.fake.commands.calls.count(["stop"]) == len(a06["groups"])
    assert _count(t.assembly.fake, "--clear-termination-time") == len(a06["groups"])
    with pytest.raises(ContractError, match="F_ITEM_ALREADY_CLAIMED"):
        item = a06["items"][0]
        registry.claim(
            item["key"],
            session_id="TEST_ONLY",
            request_sha256=item["request_sha256"],
            prompt_tokens=2000,
            output_reserve_tokens=1024,
        )
    with pytest.raises(ContractError, match="C1V3_NO_PENDING_GROUP"):
        _campaign(t, a06_path, "a06y")
    # A08: one call per distinct (document, request hash) from the retained responses.
    a08, a08_path = _decide(t, "A08", "a08", a06_decision=a06)
    accepted = [i["rank"] for i in a06["items"] if i["key"] != first]
    assert [i["rank"] for i in a08["items"]] == accepted
    assert all(i["variants"] == ["P", "P+V2", "P+V1", "P+V1+V2"] for i in a08["items"])
    assert a08["a06_phase"]["a06_decision_sha256"] == fingerprint(a06)
    assert a08["ineligible_variants"] == [] and a08["blocked"] == []
    sent_before = len(t.sent)
    result = _run(t, _campaign(t, a08_path, "a08x", a06=a06_path))
    assert result["status"] == "C1V3_CAMPAIGN_COMPLETED", result
    assert t.sent[sent_before:] == [i["key"] for i in a08["items"]]
    # A08-iso: the sealed C1-v2 A06 of P7.
    iso, iso_path = _decide(t, "A08_ISO", "iso")
    assert [i["rank"] for i in iso["items"]] == list(phases.P7)
    assert _run(t, _campaign(t, iso_path, "isox"))["status"] == "C1V3_CAMPAIGN_COMPLETED"
    # Q-v2 condition rows from the retained responses, with the H0 gates (E4).
    sys.path.insert(0, str(ROOT / "scripts"))
    import s51_c1v3_analysis as analysis

    rows, gates = analysis.c1v3_conditions(t.ctx.frozen, t.c1, a06, a08, iso)
    assert gates == {v: True for v in ("P", "P+V2", "P+V1", "P+V1+V2")}
    p = rows["P·r1:P"]
    rejected = a06["items"][0]["rank"]
    assert p[rejected]["a06_status"] == "REJECTED"
    assert p[rejected]["a08_status"] == phases.NOT_APPLICABLE
    accepted = [r for r in phases.P13 if r != rejected]
    assert all(
        p[r]["a06_status"] == "ACCEPTED" and p[r]["a08_status"] == "ACCEPTED" for r in accepted
    )
    assert set(rows["A08-iso"]) == set(phases.P7)
    assert all(r["a08_status"] == "ACCEPTED" for r in rows["A08-iso"].values())
    assert _c1_files(*t.files) == before  # the sealed C1-v2 batch is read only
    # One aggregate scope across the phases: every send charged once, before its claim.
    usage = c1v3_scope.ScopeLedger(t.scope).usage()
    assert usage["calls"] == len(t.sent)
    assert usage["phase_calls"] == {
        "A06": len(a06["items"]),
        "A08": len(a08["items"]),
        "A08_ISO": len(iso["items"]),
        "R2": 0,
    }
    assert usage["reserved_tokens"] == len(t.sent) * (2000 + 1024)
    slots = [len(a06["groups"]) + 1, len(a08["groups"]) + 1, len(iso["groups"]) + 1]
    assert usage["session_slots"] == sum(slots)  # reserves included
    report = c1v3_scope.reconcile(t.scope, [a06, a08, iso])
    assert report["charged"] == report["claimed"] == report["transport_started"] == len(t.sent)
    assert report["inferences_with_retained_response"] == len(t.sent)
    assert report["anomalies"] == [] and report["refunds"] == 0
    assert set(report["states"]) <= {"SENT_SUCCEEDED", "SENT_INVALID_RESPONSE"}


def test_oversized_a08_pairs_are_blocked_before_any_claim(c1v3):
    t = c1v3
    a06, a06_path = _decide(t, "A06", "a06")
    _run(t, _campaign(t, a06_path, "a06x"))
    a06_registry = Registry(a06).root
    a06_files = {
        str(f.relative_to(a06_registry)): file_hash(f)
        for f in a06_registry.rglob("*")
        if f.is_file()
    }
    big = SizedPreflight(summary=4097)
    a08, _ = _decide(t, "A08", "a08", a06_decision=a06, preflight=big)
    # Decided before any claim: the A08 registry was never created, nothing was sent.
    assert not Registry(a08).root.exists()
    # The A06 evidence is untouched and the measured request is the full one, untrimmed.
    assert {
        str(f.relative_to(a06_registry)): file_hash(f)
        for f in a06_registry.rglob("*")
        if f.is_file()
    } == a06_files
    entries = {e["rank"]: e for e in c1v3_decision.a08_entries(t.ctx.frozen, t.c1, a06)}
    for record in a08["blocked"]:
        result = entries[record["rank"]]["variants"]["P"]["result"]
        upstream = {
            "classification": entries[record["rank"]]["classification"],
            "extraction": result,
        }
        full = prompts.request("summarization", entries[record["rank"]]["document"], upstream)
        assert record["characters"] == sum(len(m["content"]) for m in full["messages"])
        assert record["upstream_sha256"] == fingerprint(upstream)
        assert record["status"] != "REJECTED" and "reason" not in record
    assert a08["items"] == []
    blocked = a08["blocked"]
    assert len(blocked) == len(a06["items"])
    entry = blocked[0]
    assert entry["status"] == c1v3_decision.BLOCKED_INPUT
    assert entry["prompt_tokens"] == 4097 and entry["characters"] > 0
    assert entry["violated"] == [{"limit": "PROMPT_TOKENS", "maximum": 4096}]
    assert entry["variants"] == ["P", "P+V2", "P+V1", "P+V1+V2"]
    assert a08["ineligible_variants"] == ["P", "P+V2", "P+V1", "P+V1+V2"]
    assert set(t.sent) <= {i["key"] for i in a06["items"]}  # nothing A08 was sent


def test_budget_cut_pairs_are_named_and_make_their_variants_ineligible(c1v3):
    t = c1v3
    a06, a06_path = _decide(t, "A06", "a06")
    _run(t, _campaign(t, a06_path, "a06x"))
    a08, _ = _decide(t, "A08", "a08", a06_decision=a06, max_pairs=2)
    assert len(a08["items"]) == 2
    assert [n["status"] for n in a08["not_evaluated"]] == [phases.NOT_EVALUATED_BUDGET] * (
        len(a06["items"]) - 2
    )
    assert a08["ineligible_variants"] == ["P", "P+V2", "P+V1", "P+V1+V2"]
    assert a08["max_total_tokens"] == 2 * (2000 + 1024)


def test_a06_and_a08_iso_above_the_ceiling_stop_the_whole_decision(c1v3):
    t = c1v3
    with pytest.raises(ContractError, match="C1V3_A06_INPUT_LIMIT"):
        _decide(t, "A06", "a06", preflight=SizedPreflight(prompt=4097))
    with pytest.raises(ContractError, match="C1V3_A08_ISO_INPUT_LIMIT"):
        _decide(t, "A08_ISO", "iso", preflight=SizedPreflight(summary=5000))


def test_a08_needs_a_finished_a06_phase_and_the_derived_ceiling(c1v3, monkeypatch):
    t = c1v3
    a06, a06_path = _decide(t, "A06", "a06")
    with pytest.raises(ContractError, match="C1V3_A06_PHASE_NOT_FINISHED"):
        _decide(t, "A08", "a08", a06_decision=a06)
    _run(t, _campaign(t, a06_path, "a06x"))
    monkeypatch.setattr(c1v3_decision, "DERIVED_PAIRS_PER_DOCUMENT", 0)
    with pytest.raises(ContractError, match="C1V3_DERIVED_CEILING_DIVERGENCE"):
        _decide(t, "A08", "a08", a06_decision=a06)


def test_invalid_expired_or_tampered_decisions_are_refused(c1v3, monkeypatch):
    t = c1v3
    value, _ = _decide(t, "A06", "a06")
    now = driver.utc()

    def refused(code: str, **changes: Any) -> None:
        with pytest.raises(ContractError, match=code):
            c1v3_decision.validate(
                {**value, **changes},
                t.ctx.frozen,
                t.c1,
                t.ctx.authorization,
                now,
                t.exact,
                scope=t.scope,
            )

    items = value["items"]
    refused("C1V3_ITEMS_MISMATCH", items=items[1:])
    refused("C1V3_ITEMS_MISMATCH", items=[{**items[0], "request_sha256": "0" * 64}, *items[1:]])
    refused("C1V3_ITEMS_MISMATCH", items=[{**items[0], "prompt_tokens": 1}, *items[1:]])
    refused("C1V3_GROUPS_INVALID", groups=list(reversed(value["groups"])))
    refused("C1V3_DECISION_OUTSIDE_SCOPE", scope_sha256="0" * 64)
    refused("C1V3_DECISION_INVALID", retry=1)
    refused("C1V3_DECISION_INVALID", revoked=True)
    refused("C1V3_DECISION_INVALID", population=[1])
    late = driver.instant_from_json(t.ctx.authorization["expires_at"]) + timedelta(seconds=1)
    refused("C1V3_DECISION_INVALID", expires_at=late.isoformat())
    refused("C1V3_DECISION_INVALID", received_at=(now + timedelta(hours=1)).isoformat())
    refused("C1V3_PRODUCER_CHANGED", producer_sha256="0" * 64)
    refused("C1V3_DECISION_BINDING_MISMATCH", token_preflight={"other": True})
    refused("C1V3_DECISION_BINDING_MISMATCH", c1_batch={**value["c1_batch"], "documents": 22})
    monkeypatch.setattr(binding, "E1_SHA256", "0" * 64)
    with pytest.raises(ContractError, match="C1V3_PREREGISTRATION_CHANGED"):
        c1v3_decision.validate(
            value, t.ctx.frozen, t.c1, t.ctx.authorization, now, t.exact, scope=t.scope
        )


def test_preclaim_abort_repeats_only_if_approved_and_transport_failure_is_final(c1v3, monkeypatch):
    t = c1v3
    a06, a06_path = _decide(t, "A06", "a06")
    original = driver.DocumentControl.open_tunnel
    failures = {"left": 1}

    def open_tunnel(self, boot_until):
        if failures["left"]:
            failures["left"] -= 1
            raise ContractError("SSH_FAILURE_UNCLASSIFIED")
        return original(self, boot_until)

    monkeypatch.setattr(driver.DocumentControl, "open_tunnel", open_tunnel)
    first, second, *_ = a06["groups"][0]
    t.behaviour[second] = "OPERATIONAL"
    summary = _campaign(t, a06_path, "a06x", repeat=1)
    result = _run(t, summary)
    aborted = _slot(summary, 1)
    assert aborted["status"] == "ABORTED" and aborted["calls"] == 0
    assert set(aborted["items"].values()) == {"NOT_CLAIMED"}
    assert aborted["scheduling_cleanup"]["status"] == "CLEARED"
    assert result["repeats"] == {"0": 1}
    # The repeated group sends the first item, loses the second in transport, stops.
    assert t.sent == [first, second]
    assert result["items"][second] == "OPERATIONAL_ERROR"
    assert result["stop_reason"] == "SLOT_REQUIRES_REVIEW"
    assert result["status"] == "C1V3_CAMPAIGN_STOPPED"
    # Never retried: a new campaign continues the interrupted group with its never-claimed
    # item only (E1 section 14); the sent and the failed items are never selected again.
    third = a06["groups"][0][2]
    later = _campaign(t, a06_path, "a06y", repeat=0)
    assert later["pending_groups"] == list(range(len(a06["groups"])))
    assert later["readiness"]["next_group"] == [third]
    t.behaviour.pop(second)
    finished = _run(t, later)
    assert t.sent.count(first) == t.sent.count(second) == 1
    assert t.sent[2] == third and len(t.sent) == len(set(t.sent)) == len(a06["items"])
    assert finished["items"][second] == "OPERATIONAL_ERROR"
    assert finished["stop_reason"] == "CAMPAIGN_ITEMS_EXHAUSTED"
    with pytest.raises(ContractError, match="C1V3_NO_PENDING_GROUP"):
        _campaign(t, a06_path, "a06z", repeat=0)


def test_changed_token_count_is_refused_before_any_mutation(c1v3, monkeypatch):
    t = c1v3
    _, a06_path = _decide(t, "A06", "a06")
    summary = _campaign(t, a06_path, "a06x")
    monkeypatch.setattr(t.exact, "prompt", 2001)
    # Every slot re-derives its decision before anything else: the whole campaign is
    # refused before the first slot, so nothing is scheduled, started or sent.
    with pytest.raises(ContractError, match="C1V3_ITEMS_MISMATCH"):
        _run(t, summary)
    assert t.sent == [] and t.assembly.fake.commands.calls.count(["start"]) == 0
    assert not Path(f"{summary['campaign_directory']}-result").exists()


def test_interrupted_states_count_as_operational_failures_downstream(c1v3, monkeypatch):
    """CLAIMED, UNCERTAIN and RESPONSE_RETAINED without outcome: consumed, no A08 pair."""
    t = c1v3
    a06, _ = _decide(t, "A06", "a06")
    registry = Registry(a06)
    items = a06["items"]
    states = ["CLAIMED", "UNCERTAIN", "RESPONSE_RETAINED"]
    ledger = c1v3_scope.ScopeLedger(t.scope)
    for item in items:  # conservative: every item charged before its claim
        ledger.charge(
            "A06",
            item["key"],
            request_sha256=item["request_sha256"],
            prompt_tokens=2000,
            output_reserve_tokens=1024,
            session_id="TEST_ONLY",
            at=driver.utc(),
        )
    for item, state in zip(items, states, strict=False):
        registry.claim(
            item["key"],
            session_id="TEST_ONLY",
            request_sha256=item["request_sha256"],
            prompt_tokens=2000,
            output_reserve_tokens=1024,
        )
        if state == "CLAIMED":
            continue
        registry.transport_started(item["key"], "TEST_ONLY")
        if state == "RESPONSE_RETAINED":
            stage_request, document, payload, _ = c1v3_decision.rebuild(
                a06, t.ctx.frozen, t.c1, item
            )
            registry.retain(
                item["key"], InjectedExecutor("extraction", None).invoke(stage_request, document)
            )
    for item in items[len(states) :]:
        registry.claim(
            item["key"],
            session_id="TEST_ONLY",
            request_sha256=item["request_sha256"],
            prompt_tokens=2000,
            output_reserve_tokens=1024,
        )
        registry.finish(
            item["key"],
            session_id="TEST_ONLY",
            status="OPERATIONAL_ERROR",
            reason="TEST_ONLY",
            usage=None,
            response_sha256=None,
            started=driver.utc(),
        )
    assert [registry.state(i["key"]) for i in items[:3]] == states
    report = c1v3_scope.reconcile(t.scope, [a06])
    assert [r["state"] for r in report["items"][:3]] == [
        "CLAIMED_NO_TRANSPORT",
        "UNCERTAIN",
        "RESPONSE_RETAINED_NO_OUTCOME",
    ]
    assert report["inferences_with_retained_response"] == 1  # charges are not inferences
    # Finished as OPERATIONAL_ERROR before any transport mark: never sent.
    assert report["states"]["OPERATIONAL_ERROR_NOT_SENT"] == len(items) - 3
    assert [r["remote_execution"] for r in report["items"][:3]] == [
        "NOT_SENT",
        "UNKNOWN",
        "RESPONSE_RETAINED",
    ]
    assert report["remote_outcome_unknown"] == 1 and report["not_sent"] == len(items) - 2
    assert report["refunds"] == 0
    with pytest.raises(ContractError, match="C1V3_SCOPE_ITEM_ALREADY_CHARGED"):
        ledger.charge(
            "A06",
            items[0]["key"],
            request_sha256=items[0]["request_sha256"],
            prompt_tokens=2000,
            output_reserve_tokens=1024,
            session_id="RETRY",
            at=driver.utc(),
        )
    entries = c1v3_decision.a08_entries(t.ctx.frozen, t.c1, a06)
    assert {e["variants"]["P"]["status"] for e in entries} == {phases.OPERATIONAL_FAILURE}
    assert phases.incomplete({e["rank"]: e["variants"] for e in entries}, 0)
    with pytest.raises(ContractError, match="F_ITEM_ALREADY_CLAIMED"):
        registry.claim(
            items[0]["key"],
            session_id="TEST_ONLY",
            request_sha256=items[0]["request_sha256"],
            prompt_tokens=2000,
            output_reserve_tokens=1024,
        )


def test_readiness_cli_is_dry_and_entrypoint_is_versioned(c1v3, monkeypatch, capsys):
    t = c1v3
    _, a06_path = _decide(t, "A06", "a06")
    summary = _campaign(t, a06_path, "a06x")
    monkeypatch.setattr(c1v3_driver, "LlamaCppTokenCounter", lambda *args: None)
    monkeypatch.setattr(c1v3_driver, "Preflight", lambda *args: t.exact)
    argv = [summary["campaign_directory"], summary["campaign_sha256"]]
    code = c1v3_driver.main(argv + ["--tokenizer-runtime", "x", "--model", "y"])
    assert code == 0 and "C1V3_CAMPAIGN_READINESS_PASS" in capsys.readouterr().out
    assert t.assembly.fake.commands.calls.count(["start"]) == 0
    code = c1v3_driver.main(
        [summary["campaign_directory"], "0" * 64, "--tokenizer-runtime", "x", "--model", "y"]
    )
    assert code == 2 and "C1V3_CAMPAIGN_CHANGED" in capsys.readouterr().out
    monkeypatch.undo()
    with pytest.raises(ContractError, match="VERSIONED_ENTRYPOINT_REQUIRED"):
        c1v3_session.require_versioned_live_entrypoint("s51_b_c1_diagnostic.driver")
    c1v3_session.require_versioned_live_entrypoint("s51_b_c1v3.driver")


def test_operational_modules_stay_outside_every_earlier_signature():
    assert fingerprint(runner_implementation()) == binding.C1V2_PRODUCER_SHA256
    assert fingerprint(driver.implementation()) == C1_SESSION_SHA256
    assert fingerprint(f_binding.implementation()) == F_SHA256
    bound = binding.implementation()
    for name in ("decision", "session", "campaign", "driver"):
        assert f"extensions/s51_b_c1v3/{name}.py" in bound


def test_short_groups_pad_only_the_s42_slots_never_the_items(c1v3, monkeypatch):
    """A group of one item: S42 sees three slots, the model sees exactly one request."""
    t = c1v3
    monkeypatch.setattr(phases, "P13", phases.P13[:4])
    t.scope, t.scope_path = _scope(t.ctx, "scope-short")
    a06, a06_path = _decide(t, "A06", "a06")
    assert [len(g) for g in a06["groups"]] == [3, 1]
    summary = _campaign(t, a06_path, "a06x")
    result = _run(t, summary)
    assert result["status"] == "C1V3_CAMPAIGN_COMPLETED", result
    keys = [i["key"] for i in a06["items"]]
    assert t.sent == keys  # one transmission per authorized item, none for padding
    registry = Registry(a06)
    assert sorted(p.name for p in (registry.root / "items").iterdir()) == sorted(keys)
    assert registry.reserved_tokens() == len(keys) * (2000 + 1024)
    assert [_slot(summary, k)["calls"] for k in (1, 2)] == [3, 1]
    assert _slot(summary, 2)["items"] == {keys[3]: "SUCCEEDED"}
    for key in keys:
        files = {p.name for p in (registry.root / "items" / key).iterdir()}
        assert files == {"claim.json", "transport.json", "response.json", "outcome.json"}


def test_the_execution_scope_is_bound_valid_and_unchanged(c1v3, monkeypatch):
    t = c1v3
    now = driver.utc()
    assert c1v3_scope.validate(t.scope, t.ctx.frozen, t.ctx.authorization, now)
    assert t.scope["limits"] == {
        "total_calls": 85,
        "phase_calls": {"A06": 13, "A08": 39, "A08_ISO": 7, "R2": 26},
        "session_slots": 36,
        "reserved_tokens": 435_200,
    }
    assert t.scope["predecessor_scope"]["status"] == "PRESERVED_NOT_RESET"

    def refused(code: str, **changes: Any) -> None:
        with pytest.raises(ContractError, match=code):
            c1v3_scope.validate({**t.scope, **changes}, t.ctx.frozen, t.ctx.authorization, now)

    refused("C1V3_SCOPE_INVALID", revoked=True)
    refused("C1V3_SCOPE_INVALID", authorized_phases=[])
    refused("C1V3_SCOPE_INVALID", authorized_slots=37)
    refused("C1V3_SCOPE_INVALID", authorized_slots=0)
    refused("C1V3_SCOPE_INVALID", budget={**t.scope["budget"], "billing_cutoff": True})
    refused(
        "C1V3_SCOPE_INVALID",
        predecessor_scope={**t.scope["predecessor_scope"], "historical_attempts_total": 0},
    )
    refused(
        "C1V3_SCOPE_INVALID",
        gcp_relation={**t.scope["gcp_relation"], "not_reused": []},
    )
    refused("C1V3_SCOPE_INVALID", expires_at=(now - timedelta(seconds=1)).isoformat())
    refused("C1V3_SCOPE_INVALID", limits={**t.scope["limits"], "total_calls": 86})
    refused(
        "C1V3_SCOPE_INVALID", predecessor_scope={**t.scope["predecessor_scope"], "status": "RESET"}
    )
    refused("C1V3_PRODUCER_CHANGED", producer_sha256="0" * 64)
    refused("C1V3_SCOPE_BINDING_MISMATCH", corpus_sha256="0" * 64)
    seal = Path(t.scope["stage_a"]["directory"]) / "seal.json"
    seal.chmod(0o600)
    seal.write_text(seal.read_text() + " ")
    with pytest.raises(ContractError, match="C1V3_SCOPE_STAGE_A_CHANGED"):
        c1v3_scope.validate(t.scope, t.ctx.frozen, t.ctx.authorization, now)

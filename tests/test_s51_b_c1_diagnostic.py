"""F diagnostic: sealed failed C1-v2 requests resent once, through the real lifecycle.

Same boundaries as the C1 driver and pack tests: only cloud, tunnel, watchdog process,
tokenizer, guest probe and HTTP worker are synthetic. S41, S42/S43, the S43 cleanup,
the C1 producer's request builder and parser, the canonical C1 reopening, the F
authorization, registry, session and campaign run the real code. The C1 batch is built
by the real `run_gcp_live_increment` with authored failures injected at the executor.
"""

from __future__ import annotations

import stat
import sys
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))

from s39_p import storage
from s43_p import safety
from s49.protocol import http_payload
from s51_b_c1.gcp_resumability import reopen_gcp_live_resumable, run_gcp_live_increment
from s51_b_c1.runner import runner_implementation
from s51_b_c1_diagnostic import authorization as f_authorization
from s51_b_c1_diagnostic import binding, campaign, session
from s51_b_c1_diagnostic import driver as f_driver
from s51_b_c1_diagnostic.registry import Registry
from s51_b_c1_operational import driver
from s51_b_c1_operational.assembly import Budget, Window
from test_s51_a import request_data as request_data
from test_s51_a_v2 import v2 as v2
from test_s51_b_c1 import FixedPreflight, _gcp_runtime_evidence
from test_s51_b_c1_gcp_resumability import AuthoredLiveExecutor, _finalize, _session_material
from test_s51_b_c1_gcp_resumability import authored_corpus as authored_corpus
from test_s51_b_c1_operational_driver import _sealed_files
from test_s51_b_c1_operational_driver import assembly as assembly
from test_s51_b_c1_pack import _count, _environment

from aries.contracts import ContractError
from aries.extraction.workflow import file_hash
from aries.preprocessing.contracts import fingerprint

WINDOW = Window(stop=30, termination=31, finish=35, incident=40)
BUDGET = Budget(1.0, 0.25, 0.25)
STAGE_OF = {"classification": "A05", "extraction": "A06", "summarization": "A08"}


class InjectedExecutor:
    """Authored C1-v2 replies, with an authored failure for the chosen stages."""

    mode = "LIVE"

    def __init__(self, agent: str, kind: str | None) -> None:
        self.agent, self.kind = agent, kind

    def invoke(self, request: dict[str, Any], document: Any) -> Any:
        if self.kind == "OPERATIONAL":
            raise ContractError("SESSION_FAILED")
        value = AuthoredLiveExecutor(self.agent).invoke(request, document)
        return replace(value, final="{}") if self.kind == "INVALID" else value


def _seal_c1_batch(frozen: dict[str, Any], now: Any, root: Path) -> tuple[Path, Path, list]:
    """23 documents: A05 of rank 2 fails operationally, the first two relevant documents
    fail A06 and the next three fail A08 (INVALID_RESPONSE), as an E23-like batch."""
    batch, ledger, material = root / "c1-batch", root / "c1-ledger.db", root / "c1-material"
    material.mkdir()
    need = {"A06": 2, "A08": 3}
    failures: list[tuple[int, str]] = []
    for rank in range(1, 24):

        def factory(agent: str, rank: int = rank) -> InjectedExecutor:
            stage, kind = STAGE_OF[agent], None
            if rank == 2 and stage == "A05":
                kind = "OPERATIONAL"
            elif (
                rank > 2 and stage in need and need[stage] and not (stage == "A08" and need["A06"])
            ):
                need[stage] -= 1
                kind = "INVALID"
            if kind is not None:
                failures.append((rank, stage))
            return InjectedExecutor(agent, kind)

        authorization, execution, runtime, paths = _session_material(frozen, now, material, rank)
        with (
            patch("s51_b_c1.gcp_resumability._operational_preflight"),
            patch("s51_b_c1.runner._operational_preflight"),
            patch("s51_b_c1.gcp_resumability.verify_gcp_runtime", return_value=runtime),
            patch("s51_b_c1.runner.verify_gcp_runtime", return_value=runtime),
        ):
            run_gcp_live_increment(
                frozen,
                authorization,
                batch,
                ledger,
                FixedPreflight(),
                executor_factory=factory,
                execution_authorization_path=paths["execution"],
                local_authorization_path=paths["local"],
                gcp_rights_path=paths["rights"],
                gcp_session_path=paths["session"],
                clock=lambda: now,
            )
        _finalize(frozen, batch, ledger, execution, paths, now)
    assert need == {"A06": 0, "A08": 0} and len(failures) == 6
    return batch, ledger, failures


@pytest.fixture
def ready(assembly, monkeypatch):
    """A sealed C1 batch with failures, the F authorization and the F boundaries."""
    ctx = assembly.ctx
    batch, ledger, failures = _seal_c1_batch(ctx.frozen, driver.utc(), ctx.root)
    c1 = reopen_gcp_live_resumable(batch, ledger, ctx.frozen)
    keys = [f_authorization.item_key(rank, stage) for rank, stage in failures]
    authorization = f_authorization.build(
        ctx.frozen,
        c1,
        ctx.authorization,
        ctx.exact,
        groups=[keys[:3], keys[3:]],
        registry=ctx.root / "f-registry",
        approved_by="TEST_ONLY",
        reference="S51-C1V2-F-TEST-ONLY",
        provenance="TEST_ONLY_F_AUTHORIZATION",
        expires_at=driver.instant_from_json(ctx.authorization["expires_at"]),
    )
    path = ctx.root / "f-decisions" / "diagnostic-authorization.json"
    path.parent.mkdir()
    storage.save(path, authorization)
    monkeypatch.setattr(session, "require_versioned_live_entrypoint", lambda: None)
    monkeypatch.setattr(campaign, "require_versioned_live_entrypoint", lambda: None)
    runtimes: dict[str, dict[str, Any]] = {}

    def runtime_for(execution: dict[str, Any], *args: Any, **kwargs: Any) -> dict[str, Any]:
        return runtimes.setdefault(execution["session_id"], _gcp_runtime_evidence(execution))

    monkeypatch.setattr(session, "verify_gcp_runtime", runtime_for)
    by_request = {item["request_sha256"]: item["key"] for item in authorization["items"]}
    sent: list[str] = []
    behaviour: dict[str, str] = {}

    class SyntheticExecutor:
        """Only the HTTP worker is synthetic; guard, counters and sharing are real."""

        mode = "LIVE"

        def __init__(self, key, guard, **kwargs):
            self.calls, self.guard = 0, guard

        def invoke(self, request, doc):
            self.guard()
            self.calls += 1
            key = by_request[fingerprint(http_payload(request, doc))]
            sent.append(key)
            kind = behaviour.get(key)
            agent = request["agent"]
            return InjectedExecutor(agent, kind).invoke(request, doc)

    monkeypatch.setattr(session, "LiveExecutor", SyntheticExecutor)
    environment = replace(_environment(ctx, "fcamp"), batch=str(batch), ledger=str(ledger))
    return assembly, authorization, path, environment, sent, behaviour, (batch, ledger)


def _campaign(ready: Any, *, repeat: int = 1, campaign_id: str = "f1") -> dict[str, Any]:
    assembly, _, path, environment, *_ = ready
    return campaign.assemble_campaign(
        environment,
        readback=assembly.fake.describe(1),
        token_preflight=assembly.ctx.exact.specification,
        diagnostic_authorization=path,
        campaign_id=campaign_id,
        approved_by="TEST_ONLY",
        provenance="TEST_ONLY_F_CAMPAIGN",
        label="TEST_ONLY",
        t0=driver.utc() + timedelta(seconds=1),
        spacing=timedelta(seconds=1),
        window=WINDOW,
        budget=BUDGET,
        repeat_preclaim_abort=repeat,
        preflight=assembly.ctx.exact,
    )


def _run(ready: Any, summary: dict[str, Any]) -> dict[str, Any]:
    return campaign.run_campaign(
        Path(summary["campaign_directory"]), summary["campaign_sha256"], ready[0].ctx.exact
    )


def _slot(summary: dict[str, Any], index: int) -> dict[str, Any]:
    return storage.unseal(
        Path(f"{summary['campaign_directory']}-result") / f"slot-{index:02d}.json"
    )


def _c1_files(batch: Path, ledger: Path) -> dict[str, str]:
    return {**_sealed_files(batch), "ledger": file_hash(ledger)}


def test_authorization_names_exactly_the_sealed_failures(ready):
    assembly, authorization, *_, (batch, ledger) = ready
    ctx = assembly.ctx
    c1 = reopen_gcp_live_resumable(batch, ledger, ctx.frozen)
    items = authorization["items"]
    assert [i["sealed_status"] for i in items].count("OPERATIONAL_ERROR") == 1
    assert items[0]["key"] == "r02-A05"
    assert [i["stage"] for i in items[1:]] == ["A06", "A06", "A08", "A08", "A08"]
    assert authorization["producer_sha256"] == fingerprint(runner_implementation())
    assert authorization["max_total_tokens"] == 6 * (10 + 10)
    now = driver.utc()
    assert f_authorization.validate(authorization, ctx.frozen, c1, ctx.authorization, now)

    def refused(code: str, **changes: Any) -> None:
        with pytest.raises(ContractError, match=code):
            f_authorization.validate(
                {**authorization, **changes}, ctx.frozen, c1, ctx.authorization, now
            )

    refused("F_ITEMS_MISMATCH", items=items[1:])
    extra = {**items[0], "key": "r01-A05", "rank": 1}
    refused("F_ITEMS_MISMATCH", items=[extra, *items])
    refused("F_ITEMS_MISMATCH", items=[{**items[0], "request_sha256": "0" * 64}, *items[1:]])
    groups = authorization["groups"]
    refused("F_GROUPS_INVALID", groups=[groups[0], groups[1][:2]])
    refused("F_GROUPS_INVALID", groups=[groups[0], groups[0]])
    refused("F_AUTHORIZATION_INVALID", retry=1)
    refused("F_AUTHORIZATION_INVALID", retention={**f_authorization.RETENTION, "git": "OK"})
    late = driver.instant_from_json(ctx.authorization["expires_at"]) + timedelta(seconds=1)
    refused("F_AUTHORIZATION_INVALID", expires_at=late.isoformat())
    refused("F_PRODUCER_CHANGED", producer_sha256="0" * 64)
    refused(
        "F_AUTHORIZATION_BINDING_MISMATCH", c1_batch={**authorization["c1_batch"], "documents": 22}
    )


def test_campaign_sends_each_item_once_and_retains_raw_responses(ready):
    assembly, authorization, _, _, sent, behaviour, (batch, ledger) = ready
    fake = assembly.fake
    before = _c1_files(batch, ledger)
    behaviour["r02-A05"] = "INVALID"  # one reproduced failure, the others diverge
    summary = _campaign(ready)
    readiness = summary["readiness"]
    assert readiness["status"] == "F_CAMPAIGN_READINESS_PASS"
    assert readiness["next_group"] == authorization["groups"][0]
    assert readiness["generation_authorized_by_this_command"] is False
    assert fake.commands.calls.count(["start"]) == 0  # assembly and readiness are offline
    result = _run(ready, summary)
    assert result["status"] == "F_CAMPAIGN_COMPLETED", result
    assert result["stop_reason"] == "CAMPAIGN_ITEMS_EXHAUSTED"
    assert result["slots_used"] == 2 and result["sessions_completed"] == 2
    keys = [key for group in authorization["groups"] for key in group]
    assert sent == keys  # each authorized request exactly once, in group order
    assert result["items"] == {
        key: "INVALID_RESPONSE" if key == "r02-A05" else "SUCCEEDED" for key in keys
    }
    registry = Registry(authorization)
    for key in keys:
        response = registry.root / "items" / key / "response.json"
        assert stat.S_IMODE(response.stat().st_mode) == 0o600
        outcome = storage.unseal(registry.root / "items" / key / "outcome.json")
        assert outcome["response_sha256"] == file_hash(response)
        assert outcome["retry"] == 0 and outcome["fallback"] is False
    raw = storage.unseal(registry.root / "items" / "r02-A05" / "response.json")
    assert raw["final"] == "{}" and raw["endpoint_sent"] is True
    assert (
        "S51_C1_V2_A05_REJECTED"
        in storage.unseal(registry.root / "items" / "r02-A05" / "outcome.json")["reason"]
    )
    for index in (1, 2):
        slot = _slot(summary, index)
        assert slot["status"] == "DIAGNOSTIC_SESSION_COMPLETED" and slot["calls"] == 3
        assert slot["scheduling_cleanup"] == {"status": "CLEARED", "code": None}
    # One START/STOP per session; the scheduling is clear; C1 is byte-identical.
    assert fake.commands.calls.count(["start"]) == fake.commands.calls.count(["stop"]) == 2
    assert _count(fake, "--clear-termination-time") == 2
    assert safety.scheduling_evidence(fake.describe(1)).termination_time is None
    assert _c1_files(batch, ledger) == before
    # The spare slot never started.
    spare = storage.unseal(Path(summary["campaign_directory"]) / "campaign.json")["slots"][2]
    assert not Path(f"{spare['dossier_directory']}-output").exists()
    # A finished authorization admits no new campaign and no second claim.
    with pytest.raises(ContractError, match="F_NO_PENDING_GROUP"):
        _campaign(ready, campaign_id="f2")
    with pytest.raises(ContractError, match="F_ITEM_ALREADY_CLAIMED"):
        item = authorization["items"][0]
        registry.claim(
            item["key"],
            session_id="TEST_ONLY",
            request_sha256=item["request_sha256"],
            prompt_tokens=10,
            output_reserve_tokens=10,
        )


@pytest.mark.parametrize("repeat", [1, 0])
def test_abort_before_the_first_claim_repeats_the_group_only_if_approved(
    ready, monkeypatch, repeat
):
    assembly, authorization, *_, sent, _, _ = ready
    original = driver.DocumentControl.open_tunnel
    failures = {"left": 1}

    def open_tunnel(self, boot_until):
        if failures["left"]:
            failures["left"] -= 1
            raise ContractError("SSH_FAILURE_UNCLASSIFIED")
        return original(self, boot_until)

    monkeypatch.setattr(driver.DocumentControl, "open_tunnel", open_tunnel)
    summary = _campaign(ready, repeat=repeat)
    result = _run(ready, summary)
    first = _slot(summary, 1)
    assert first["status"] == "ABORTED" and first["calls"] == 0
    assert set(first["items"].values()) == {"NOT_CLAIMED"}
    assert first["shutdown"] == "TERMINATED"
    assert first["scheduling_cleanup"]["status"] == "CLEARED"
    if repeat:
        assert result["status"] == "F_CAMPAIGN_COMPLETED" and result["repeats"] == {"0": 1}
        assert _slot(summary, 2)["group"] == authorization["groups"][0]
        assert len(sent) == len(set(sent)) == 6
    else:
        assert result["stop_reason"] == "SLOT_REQUIRES_REVIEW" and sent == []
        assert set(result["items"].values()) == {"NOT_CLAIMED"}


def test_transport_failure_consumes_only_that_item_and_stops_for_review(ready):
    _, authorization, *_, sent, behaviour, _ = ready
    first, second, third = authorization["groups"][0]
    behaviour[second] = "OPERATIONAL"
    result = _run(ready, _campaign(ready))
    assert result["status"] == "F_CAMPAIGN_STOPPED"
    assert result["stop_reason"] == "SLOT_REQUIRES_REVIEW" and result["slots_used"] == 1
    assert sent == [first, second]  # never retried
    items = result["items"]
    assert (items[first], items[second], items[third]) == (
        "SUCCEEDED",
        "OPERATIONAL_ERROR",
        "NOT_CLAIMED",
    )
    assert {items[key] for key in authorization["groups"][1]} == {"NOT_CLAIMED"}


def test_remote_failure_before_a_claim_leaves_that_item_unsent(ready, monkeypatch):
    _, authorization, *_, sent, _, _ = ready
    original = driver.DocumentControl.observe_before_claim
    calls = {"n": 0}

    def observe_before_claim(self):
        calls["n"] += 1
        original(self)
        if calls["n"] == 1:
            self.deferred_failure = "GCE_DESCRIBE_TIMEOUT"

    monkeypatch.setattr(driver.DocumentControl, "observe_before_claim", observe_before_claim)
    summary = _campaign(ready)
    result = _run(ready, summary)
    first, second, third = authorization["groups"][0]
    assert sent == [first]
    assert (result["items"][second], result["items"][third]) == ("NOT_CLAIMED", "NOT_CLAIMED")
    slot = _slot(summary, 1)
    assert slot["status"] == "ABORTED" and slot["shutdown"] == "TERMINATED"
    assert result["stop_reason"] == "SLOT_REQUIRES_REVIEW"


def test_changed_token_count_or_batch_is_refused_before_any_mutation(ready, monkeypatch):
    assembly, *_, sent, _, (batch, ledger) = ready
    summary = _campaign(ready)
    monkeypatch.setattr(assembly.ctx.exact, "prompt", 11)
    result = _run(ready, summary)
    assert _slot(summary, 1) == {
        "slot": 1,
        "session_id": _slot(summary, 1)["session_id"],
        "status": "SLOT_NOT_COMPLETED",
        "code": "F_TOKEN_COUNT_CHANGED",
    }
    assert result["stop_reason"] == "SLOT_REJECTED" and sent == []
    assert assembly.fake.commands.calls.count(["start"]) == 0
    assert _mutation_free(assembly.fake)


def _mutation_free(fake: Any) -> bool:
    return not any("--termination-time" in " ".join(call) for call in fake.commands.calls)


def test_f_package_stays_outside_the_c1_bindings():
    producer = runner_implementation()
    assert binding.producer_sha256() == fingerprint(producer)
    assert not any("s51_b_c1_diagnostic" in path for path in producer)
    assert not any("s51_b_c1_diagnostic" in path for path in driver.implementation())
    bound = binding.implementation()
    assert all(bound[path] == digest for path, digest in producer.items())
    assert any(path.startswith("extensions/s51_b_c1_diagnostic/") for path in bound)
    with pytest.raises(ContractError, match="VERSIONED_ENTRYPOINT_REQUIRED"):
        binding.require_versioned_live_entrypoint("s51_b_c1_operational.driver")
    binding.require_versioned_live_entrypoint("s51_b_c1_diagnostic.driver")


def test_readiness_cli_is_dry(ready, monkeypatch, capsys):
    assembly, *_ = ready
    summary = _campaign(ready)
    monkeypatch.setattr(f_driver, "LlamaCppTokenCounter", lambda *args: None)
    monkeypatch.setattr(f_driver, "Preflight", lambda *args: assembly.ctx.exact)
    code = f_driver.main(
        [summary["campaign_directory"], summary["campaign_sha256"]]
        + ["--tokenizer-runtime", "x", "--model", "y"]
    )
    out = capsys.readouterr().out
    assert code == 0 and "F_CAMPAIGN_READINESS_PASS" in out
    assert assembly.fake.commands.calls.count(["start"]) == 0
    code = f_driver.main(
        [summary["campaign_directory"], "0" * 64, "--tokenizer-runtime", "x", "--model", "y"]
    )
    assert code == 2 and "F_CAMPAIGN_CHANGED" in capsys.readouterr().out


def test_authorization_cli_derives_items_and_never_overwrites(ready, monkeypatch, capsys):
    assembly, authorization, *_, (batch, ledger) = ready
    ctx = assembly.ctx
    counter = SimpleNamespace(identity="TEST_ONLY_TOKENIZER")
    monkeypatch.setattr("s49.generative_tokens.LlamaCppTokenCounter", lambda *args: counter)
    monkeypatch.setattr("s49.token_preflight.contract", lambda *args, **kwargs: None)
    monkeypatch.setattr(f_authorization, "Preflight", lambda *args: ctx.exact)
    output = ctx.root / "f-decisions" / "cli-authorization.json"
    groups = ";".join(",".join(group) for group in authorization["groups"])
    argv = [
        "--corpus", str(ctx.root / "corpus"),
        "--corpus-sha256", fingerprint(ctx.frozen),
        "--c1-batch", str(batch),
        "--c1-ledger", str(ledger),
        "--gcp-authorization", str(ctx.grants / "authorization"),
        "--groups", groups,
        "--registry", str(ctx.root / "f-registry-cli"),
        "--expires-at", ctx.authorization["expires_at"],
        "--approved-by", "TEST_ONLY",
        "--reference", "S51-C1V2-F-TEST-ONLY-CLI",
        "--provenance", "TEST_ONLY_F_CLI",
        "--output", str(output),
        "--tokenizer-runtime", "x",
        "--model", "y",
    ]  # fmt: skip
    assert f_authorization.main(argv) == 0
    printed = capsys.readouterr().out
    assert '"generation_authorized_by_this_command": false' in printed
    written = storage.unseal(output)
    assert written["items"] == authorization["items"]
    assert written["groups"] == authorization["groups"]
    # Exclusive output; a wrong grouping or corpus hash writes nothing.
    assert f_authorization.main(argv) == 2
    swapped = argv.copy()
    swapped[swapped.index(groups)] = groups.replace(";", ",", 1)
    swapped[swapped.index(str(output))] = str(output.with_name("other.json"))
    assert f_authorization.main(swapped) == 2
    assert "F_GROUPS_INVALID" in capsys.readouterr().out
    assert not output.with_name("other.json").exists()


def test_interrupted_items_stay_consumed_and_auditable(tmp_path, monkeypatch):
    """Each interruption point leaves a distinct, never-resendable state."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "data").mkdir()
    items = [
        {"key": f"r0{n}-A06", "request_sha256": str(n) * 64, "prompt_tokens": 10,
         "output_reserve_tokens": 10}
        for n in range(1, 5)
    ]  # fmt: skip
    registry = Registry(
        {
            "registry_directory": str(tmp_path / "data" / "registry"),
            "items": items,
            "groups": [[i["key"] for i in items[:3]], [items[3]["key"]]],
            "max_total_tokens": 80,
        }
    )
    claim = {"session_id": "TEST_ONLY", "prompt_tokens": 10, "output_reserve_tokens": 10}
    generation = SimpleNamespace(
        request_sha256="2" * 64,
        provenance="LIVE",
        endpoint_sent=True,
        final="{}",
        usage={"prompt_tokens": 10, "completion_tokens": 1, "total_tokens": 11},
        duration_seconds=1.0,
    )
    first, second, third, fourth = (i["key"] for i in items)
    registry.claim(first, request_sha256=items[0]["request_sha256"], **claim)
    registry.claim(second, request_sha256=items[1]["request_sha256"], **claim)
    registry.transport_started(second, "TEST_ONLY")
    registry.claim(third, request_sha256=items[2]["request_sha256"], **claim)
    registry.transport_started(third, "TEST_ONLY")
    registry.retain(third, generation)  # type: ignore[arg-type]
    assert [registry.state(k) for k in (first, second, third, fourth)] == [
        "CLAIMED",
        "UNCERTAIN",
        "RESPONSE_RETAINED",
        "NOT_CLAIMED",
    ]
    # The partially consumed group is never pending again; nothing is resendable.
    assert registry.pending_group() == 1
    for item in items[:3]:
        with pytest.raises(ContractError, match="F_ITEM_ALREADY_CLAIMED"):
            registry.claim(item["key"], request_sha256=item["request_sha256"], **claim)
    with pytest.raises(ContractError, match="F_REQUEST_NOT_AUTHORIZED"):
        registry.claim(fourth, request_sha256="0" * 64, **claim)
    with pytest.raises(ContractError, match="F_TOKEN_COUNT_CHANGED"):
        registry.claim(
            fourth, request_sha256=items[3]["request_sha256"], **{**claim, "prompt_tokens": 11}
        )

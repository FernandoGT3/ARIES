"""S41 tests only: authored fixtures, fake observations, no credentials or cloud."""

import copy
import json
import multiprocessing
import sys
import time
from dataclasses import asdict, replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Event, Timer
from unittest.mock import Mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))

from s37_gcp.config import MODEL_SHA256, RUNTIME_COMMIT, Settings
from s37_gcp.transport import HttpTransport
from s37_gcp_v2.protocol import configuration_id
from s39_p import inputs, methods, storage
from s39_p import plan as old_plan
from s39_p import workflow as old_workflow
from s41_p import plan, supervision, verification, workflow
from s41_p.contracts import BINARY_SHA256, ENVIRONMENT, PURPOSE, Approval, Limits, Observation

from aries.contracts import ContractError
from aries.extraction.workflow import file_hash


def seal_again(path, value):
    path.write_text(json.dumps(storage.seal(value)))


class Control:
    mode = "SIMULATED"

    def __init__(self):
        self.value = Observation(
            self.mode,
            ENVIRONMENT,
            MODEL_SHA256,
            RUNTIME_COMMIT,
            BINARY_SHA256,
            configuration_id(Settings()),
            32768,
            (1500, 1500, 1500),
            0.2,
            True,
            True,
            "TEST_FIXTURE_NOT_GUEST_EVIDENCE",
        )
        self.opens = self.closes = self.reads = 0
        self.final_state = "TERMINATED"
        self.on_open = lambda: None
        self.on_observe = lambda: None

    def preflight(self):
        return self.value

    def open(self, deadline):
        self.opens += 1
        self.on_open()

    def observe(self):
        self.reads += 1
        self.on_observe()
        return self.value

    def close(self, deadline):
        self.closes += 1
        return self.final_state


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    root = tmp_path / "data"
    root.mkdir()
    inputs.admit(root / "admission")
    for name in ("grant", "approval"):
        (root / name).mkdir()
    historical_rights = storage.read(root / "admission/rights.json")
    new_rights = copy.deepcopy(historical_rights["items"])
    for pair in new_rights:
        for record in pair:
            record["terms_reference"] = "urn:aries:test-only:s41"
            record["rights_notes"] = "TEST FIXTURE: offline simulation only, not actual consent."
    storage.save(
        root / "grant/grant.json",
        {
            "schema": "s41-processing-grant-v1",
            "mode": "SIMULATED",
            "purpose": PURPOSE,
            "reference": "TEST_ONLY",
            "predecessor_rights_sha256": file_hash(root / "admission/rights.json"),
            "items": new_rights,
            "environment": ENVIRONMENT,
            "processing_allowed": True,
        },
    )
    return root


def build(root, *, mode="SIMULATED", **overrides):
    limits = Limits(
        3,
        30,
        3,
        3,
        1.0,
        0.1,
        8000,
        (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat(),
        True,
    )
    limits = replace(limits, **overrides)
    if mode != "SIMULATED":
        value = storage.unseal(root / "grant/grant.json")
        value["mode"] = mode
        seal_again(root / "grant/grant.json", value)
    sha = plan.build(
        root / "admission", root / "grant/grant.json", root / "plan", mode=mode, limits=limits
    )
    auth = Approval(
        "TEST_APPROVAL", "TEST_OPERATOR", sha, mode, PURPOSE, limits.deadline_utc, False
    )
    storage.save(root / "approval/authorization.json", asdict(auth))
    return sha


def run(root, sha, control=None, **kwargs):
    return workflow.run(
        root / "plan",
        root / "output",
        expected_plan_sha256=sha,
        authorization=root / "approval/authorization.json",
        control=control or Control(),
        **kwargs,
    )


def test_complete_reopen_without_analysis_or_network(env, monkeypatch):
    old_hashes = storage.hashes(env / "admission", ("inputs.json", "rights.json"))
    old_software = storage.software()
    sha = build(env)
    monkeypatch.setattr(HttpTransport, "__init__", Mock(side_effect=AssertionError("NO HTTP")))
    control = Control()
    receipt = run(env, sha, control)
    assert receipt["status"] == "COMPLETE"
    assert receipt["mode"] == "SIMULATED" and receipt["calls"] == 3
    assert control.opens == control.closes == 1
    with monkeypatch.context() as m:
        m.setattr(workflow, "execute", Mock(side_effect=AssertionError("NO ANALYSIS")))
        m.setattr(supervision, "attempt", Mock(side_effect=AssertionError("NO WORKER")))
        report = verification.inspect(env / "output")
    assert report["comparison"] == ["AGREE", "DISAGREE", "AGREE"]
    assert report["rows"][-1]["result"]["decision"] == "abstained"
    assert all(r["telemetry"] is None for r in report["rows"][3:])
    assert storage.hashes(env / "admission", ("inputs.json", "rights.json")) == old_hashes
    assert storage.software() == old_software
    assert not multiprocessing.active_children()


@pytest.mark.parametrize("failure", ["absent", "hash", "revoked", "expired", "mode", "purpose"])
def test_auth_failure_never_opens_or_transmits(env, monkeypatch, failure):
    sha = build(env)
    path = env / "approval/authorization.json"
    value = storage.unseal(path)
    if failure == "absent":
        path.unlink()
    else:
        key, new = {
            "hash": ("plan_sha256", "0" * 64),
            "revoked": ("revoked", True),
            "expired": ("expires_at", "2000-01-01T00:00:00+00:00"),
            "mode": ("mode", "LIVE"),
            "purpose": ("purpose", "OTHER"),
        }[failure]
        value[key] = new
        seal_again(path, value)
    spy = Mock(side_effect=AssertionError("TRANSMISSION"))
    monkeypatch.setattr(supervision, "attempt", spy)
    control = Control()
    with pytest.raises((ContractError, OSError)):
        run(env, sha, control)
    assert control.opens == 0 and not spy.called
    assert not (env / "output").exists()


def test_default_live_block_and_separate_simulation_authority(env, monkeypatch):
    sha = build(env, mode="LIVE")
    spy = Mock(side_effect=AssertionError("NO LIVE"))
    monkeypatch.setattr(HttpTransport, "__init__", spy)
    with pytest.raises(ContractError, match="LIVE_DISABLED"):
        run(env, sha)
    with pytest.raises(ContractError, match="CONTROL_PORT_REQUIRED"):
        run(env, sha, enable_live=True)
    assert not spy.called


@pytest.mark.parametrize(
    "field,new",
    [
        ("model_sha256", "0" * 64),
        ("runtime_commit", "other"),
        ("binary_sha256", "0" * 64),
        ("configuration_sha256", "0" * 64),
        ("environment", "other"),
        ("safe", False),
        ("watchdog_armed", False),
        ("session_cost_bound_usd", 1.0),
        ("prompt_tokens", (32000,) * 3),
    ],
)
def test_preflight_fail_closed(env, field, new):
    sha = build(env)
    control = Control()
    control.value = replace(control.value, **{field: new})
    with pytest.raises(ContractError):
        run(env, sha, control)
    assert control.opens == control.closes == 0


@pytest.mark.parametrize("target", ["input", "right", "grant", "config", "hash"])
def test_change_before_transport(env, target):
    sha = build(env)
    if target == "input":
        path = env / "admission/inputs.json"
        value = storage.unseal(path)
        value["items"][0]["prepared"]["prepared_text"] = "changed"
        seal_again(path, value)
    elif target == "right":
        path = env / "admission/rights.json"
        value = storage.read(path)
        value["items"][0][0]["may_store_internal"] = False
        path.write_text(json.dumps(value))
    elif target == "grant":
        path = env / "grant/grant.json"
        value = storage.unseal(path)
        value["processing_allowed"] = False
        seal_again(path, value)
    elif target == "config":
        path = env / "plan/plan.json"
        value = storage.unseal(path)
        value["methods"][1]["configuration"]["seed"] = 999
        seal_again(path, value)
    else:
        sha = "0" * 64
    with pytest.raises(ContractError):
        run(env, sha)


@pytest.mark.parametrize(
    "scenario,status,calls",
    [
        ("invalid", "COMPLETE", 3),
        ("timeout", "ABORTED", 1),
        ("unexpected", "ABORTED", 1),
        ("hang", "ABORTED", 1),
    ],
)
def test_failure_preserves_baseline_and_shuts_down(env, scenario, status, calls):
    sha = build(env, attempt_seconds=0.3 if scenario == "hang" else 3)
    control = Control()
    receipt = run(env, sha, control, scenario=scenario)
    assert receipt["status"] == status and receipt["calls"] == calls
    assert control.closes == 1 and receipt["shutdown"] == "TERMINATED"
    report = verification.inspect(env / "output")
    assert all(r["result"] is not None for r in report["rows"][:3])
    assert report["comparison"] == ["NOT_COMPARABLE"] * 3
    assert not multiprocessing.active_children()


def test_invalid_stop_policy(env):
    sha = build(env, continue_invalid=False)
    receipt = run(env, sha, scenario="invalid")
    assert receipt["calls"] == 1 and receipt["reason"] == "INVALID_RESPONSE_STOP_POLICY"
    verification.inspect(env / "output")


@pytest.mark.parametrize("failure", ["cancel", "revoke", "rights"])
def test_cancel_during_simulated_generation(env, failure):
    sha = build(env, attempt_seconds=4)
    cancel = Event()
    control = Control()

    def interrupt():
        if failure == "cancel":
            cancel.set()
        elif failure == "revoke":
            path = env / "approval/authorization.json"
            value = storage.unseal(path)
            value["revoked"] = True
            seal_again(path, value)
        else:
            path = env / "grant/grant.json"
            value = storage.unseal(path)
            value["items"][0][0]["may_display_internal"] = False
            seal_again(path, value)

    timer = Timer(0.3, interrupt)
    control.on_open = timer.start
    began = time.monotonic()
    try:
        receipt = run(env, sha, control, cancel=cancel, scenario="hang")
    finally:
        timer.cancel()
        timer.join()
    assert receipt["status"] == "ABORTED" and receipt["calls"] == 1
    assert time.monotonic() - began < 4 and control.closes == 1
    assert not multiprocessing.active_children()
    if failure != "cancel":
        with pytest.raises(ContractError):
            verification.inspect(env / "output")


@pytest.mark.parametrize("change", ["budget", "stop", "raise", "open", "interrupt", "calls"])
def test_session_and_shutdown_failures(env, change):
    sha = build(env, max_calls=1 if change == "calls" else 3)
    control = Control()
    if change == "budget":

        def budget():
            control.value = replace(control.value, session_cost_bound_usd=2)

        control.on_observe = budget
    elif change == "stop":
        control.final_state = "STOPPING"
    elif change == "raise":
        control.close = Mock(side_effect=RuntimeError("SECRET_NOT_LOGGED"))
    elif change in {"open", "interrupt"}:
        control.on_open = Mock(
            side_effect=KeyboardInterrupt()
            if change == "interrupt"
            else RuntimeError("SECRET_NOT_LOGGED")
        )
    receipt = run(env, sha, control)
    assert receipt["status"] != "COMPLETE"
    assert "SECRET_NOT_LOGGED" not in json.dumps(receipt)
    if change in {"stop", "raise"}:
        assert receipt["status"] == "SHUTDOWN_UNCONFIRMED"
    else:
        assert control.closes == 1
    verification.inspect(env / "output")


def test_approval_single_use(env):
    sha = build(env)
    run(env, sha)
    control = Control()
    with pytest.raises((ContractError, FileExistsError)):
        workflow.run(
            env / "plan",
            env / "second",
            expected_plan_sha256=sha,
            authorization=env / "approval/authorization.json",
            control=control,
        )
    assert control.opens == 0


@pytest.mark.parametrize("tamper", ["result", "state", "membership", "shutdown", "provenance"])
def test_receipt_reopening_detects_tampering(env, tamper):
    sha = build(env)
    run(env, sha)
    path = env / "output/receipt.json"
    receipt = storage.unseal(path)
    if tamper == "result":
        rowpath = env / "output/llm-0.json"
        row = storage.unseal(rowpath)
        row["final_content"] = "{}"
        seal_again(rowpath, row)
        receipt["attempt_files"][rowpath.name] = file_hash(rowpath)
    elif tamper == "state":
        receipt["status"] = "OTHER"
    elif tamper == "shutdown":
        receipt["shutdown"] = "STOPPING"
    elif tamper == "provenance":
        receipt["simulation_scenario"] = None
    else:
        receipt["attempt_files"].pop("llm-2.json")
    seal_again(path, receipt)
    with pytest.raises(ContractError):
        verification.inspect(env / "output")


def test_s39_results_remain_reopenable(env):
    old_sha = old_plan.build(
        env / "admission",
        env / "old-plan",
        (
            methods.Method("RULE_BASELINE", "EXECUTE"),
            methods.Method("LLM_EXPERIMENTAL", "SIMULATED"),
        ),
    )
    old_workflow.run(env / "old-plan", env / "old-result", expected_plan_sha256=old_sha)
    before = {p.name: file_hash(p) for p in (env / "old-result").iterdir()}
    report = old_workflow.inspect(env / "old-result")
    sha = build(env)
    run(env, sha)
    assert old_workflow.inspect(env / "old-result") == report
    assert {p.name: file_hash(p) for p in (env / "old-result").iterdir()} == before
    with pytest.raises(ContractError):
        methods.Method("LLM_EXPERIMENTAL", "LIVE")


@pytest.mark.parametrize(
    "field,value",
    [
        ("budget_usd", float("nan")),
        ("margin_usd", -1),
        ("max_calls", True),
        ("max_calls", 4),
        ("session_seconds", 3),
        ("max_total_tokens", 0),
    ],
)
def test_limits_not_defaults_or_nonfinite(env, field, value):
    with pytest.raises(ContractError):
        build(env, **{field: value})


def test_original_rights_not_automatically_upgraded(env):
    path = env / "grant/grant.json"
    value = storage.unseal(path)
    value["items"] = storage.read(env / "admission/rights.json")["items"]
    seal_again(path, value)
    with pytest.raises(ContractError, match="PROCESSING_RIGHT"):
        build(env)


def test_no_fourth_fixture_admission(env):
    inputs.admit(env / "extra", include_extra=True)
    with pytest.raises(ContractError, match="EXACT_ORIGINAL"):
        plan.eligible(env / "extra")


def test_live_worker_wiring_with_fake_transport_only(env, monkeypatch):
    # Unit boundary test, not a session/receipt and not an observation of live inference.
    channel = Mock()
    fake = Mock(return_value=methods.SyntheticTransport("standard"))
    monkeypatch.setattr(supervision, "HttpTransport", fake)
    _, docs = plan.eligible(env / "admission")
    supervision._worker(channel, docs[0], "LIVE", Path("TEST_ONLY_NO_KEY"), "standard")
    fake.assert_called_once_with(Settings(), Path("TEST_ONLY_NO_KEY"))
    value = channel.send.call_args.args[0]
    assert value["state"] == "SUCCEEDED" and value["result"]["label"] == "relevant"
    assert channel.close.called


def test_explicit_authorization_argument_required(env):
    sha = build(env)
    control = Control()
    with pytest.raises(ContractError, match="AUTHORIZATION_REQUIRED"):
        workflow.run(env / "plan", env / "output", expected_plan_sha256=sha, control=control)
    assert control.opens == 0


def test_deadline_before_open(env):
    sha = build(env, deadline_utc="2000-01-01T00:00:00+00:00")
    path = env / "approval/authorization.json"
    value = storage.unseal(path)
    value["expires_at"] = (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat()
    seal_again(path, value)
    control = Control()
    with pytest.raises(ContractError, match="DEADLINE"):
        run(env, sha, control)
    assert control.opens == 0


@pytest.mark.parametrize("failure", ["budget", "deadline"])
def test_limit_change_during_worker(env, monkeypatch, failure):
    sha = build(env, attempt_seconds=5)
    control = Control()
    shifted = Event()

    class Clock:
        @staticmethod
        def now(zone):
            return datetime.now(zone) + timedelta(seconds=60 if shifted.is_set() else 0)

    monkeypatch.setattr(workflow, "datetime", Clock)

    def change():
        if failure == "deadline":
            shifted.set()
        else:
            control.value = replace(control.value, session_cost_bound_usd=2)

    timer = Timer(0.4, change)
    control.on_open = timer.start
    try:
        receipt = run(env, sha, control, scenario="hang")
    finally:
        timer.cancel()
        timer.join()
    assert receipt["status"] == "ABORTED" and receipt["calls"] == 1
    assert receipt["reason"] in {"BUDGET_LIMIT", "SESSION_DEADLINE_EXCEEDED"}
    assert control.closes == 1 and not multiprocessing.active_children()
    verification.inspect(env / "output")

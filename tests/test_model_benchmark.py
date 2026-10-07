"""S28 tests use only synthetic outputs and mocked processes; never local models."""

import copy
import json
import subprocess
from pathlib import Path
from unittest.mock import Mock, patch

import pytest
from test_machine_executor import candidate, rehash, spec

from aries.candidate_provisioning.method import create_method_plan, select_method
from aries.candidate_provisioning.profile import configuration
from aries.contracts import ContractError
from aries.machine_executor.benchmark import assess, benchmark
from aries.machine_executor.selection import schedule
from aries.model_benchmark.control import canonical, directory, escalation_policy, read, write
from aries.model_benchmark.driver import attempt, rendered
from aries.model_benchmark.transport import ISOLATION, command_arguments, observations, run_process
from aries.model_benchmark.verification import parse_score, verify_record, verify_result
from aries.preprocessing.contracts import fingerprint


def model_candidate(name="synthetic"):
    c = candidate(name)
    c["configuration"] = configuration()
    d = c["descriptor"]
    d.update(synthetic_only=False, context_window=8192)
    d["capabilities"] = {
        k: "SUPPORTED" if v is not None else "NOT_APPLICABLE" for k, v in c["configuration"].items()
    }
    rehash(d, "descriptor_sha256")
    c["candidate_id"] = fingerprint({"descriptor": d, "configuration": c["configuration"]})
    return c


def process(raw, seed=11):
    resources = {
        "exit_code": 0,
        "peak_ram_bytes": 1024,
        "peak_vram_bytes": None,
        "vram_measurement": "UNKNOWN",
        "cpu_user_seconds": 0.5,
        "cpu_system_seconds": 0.1,
        "wall_time_ms": 1000.0,
    }
    return {
        "started_at": "2026-01-01T00:00:00+00:00",
        "finished_at": "2026-01-01T00:00:01+00:00",
        "wall_time_ms": 1000.0,
        "stdout": raw + " [end of text]\n",
        "stderr": "ARIES_ISOLATION="
        + json.dumps(ISOLATION)
        + "\nARIES_RESOURCES="
        + json.dumps(resources),
        "exit_code": 0,
        "error_code": None,
        "argv": command_arguments(seed),
    }


@pytest.fixture
def bundle():
    method = create_method_plan(spec([model_candidate()]))
    b = {"method": method, "binding_sha256": "a" * 64, "software": {"fixture": True}}
    records = []
    cases = {c["case_id"]: c for c in benchmark()["cases"]}
    c = method["s26_plan"]["candidates"][0]
    with (
        patch("aries.model_benchmark.driver.verify_binding"),
        patch(
            "aries.model_benchmark.driver.adapter",
            return_value=Mock(runtime=Path("/fake-runtime"), model=Path("/fake-model")),
        ),
        patch("aries.model_benchmark.driver.source_snapshot", return_value=b["software"]),
    ):
        for case, seed, repeat in schedule(c):
            with patch(
                "aries.model_benchmark.driver.run_process",
                return_value=process(json.dumps(cases[case]["expected"]), seed),
            ):
                records.append(attempt(b, b["binding_sha256"], {}, c, case, seed, repeat))
    return b, records


def test_independent_reopen_and_reversed_replay(bundle):
    b, records = bundle
    result = select_method(b["method"], [r["row"] for r in records], b["method"]["plan_sha256"])
    assert result["status"] == "NO_ELIGIBLE_WINNER"
    assert result["assessments"][0]["metrics"]["failures"] == 120  # UNKNOWN is not zero.
    with (
        patch("aries.candidate_provisioning.method.select_method", side_effect=AssertionError),
        patch("aries.candidate_provisioning.method.accepts", side_effect=AssertionError),
        patch("aries.machine_executor.verification.evaluate_runs", side_effect=AssertionError),
        patch("aries.model_benchmark.driver.attempt", side_effect=AssertionError),
        patch("aries.machine_executor.benchmark.assess", side_effect=AssertionError),
    ):
        verify_result(result, b, records)
        verify_result(result, b, list(reversed(records)))


@pytest.mark.parametrize("field", ["candidate_id", "case_id", "seed", "repeat", "raw_response"])
def test_wrong_row_identity(bundle, field):
    b, records = bundle
    r = copy.deepcopy(records[0])
    r["row"][field] = 99 if field in ("seed", "repeat") else "CHANGED"
    with pytest.raises(ContractError):
        verify_record(r, b, b["method"]["s26_plan"]["candidates"][0])


@pytest.mark.parametrize(
    "field",
    [
        "model_sha256",
        "runtime_sha256",
        "prompt_sha256",
        "wire_schema_sha256",
        "binding_sha256",
        "stdout_sha256",
        "stderr_sha256",
        "retry_count",
        "repair_count",
        "s21_access",
        "vram_measurement",
    ],
)
def test_corrupted_process_evidence(bundle, field):
    b, records = bundle
    r = copy.deepcopy(records[0])
    r[field] = "CHANGED"
    with pytest.raises(ContractError):
        verify_record(r, b, b["method"]["s26_plan"]["candidates"][0])


@pytest.mark.parametrize(
    "field",
    [
        "binding",
        "effective_parameters",
        "hardware",
        "input_sha256",
        "network_used",
        "human_data_seen",
        "truncated",
        "peak_vram_bytes",
        "parsed_response_sha256",
        "raw_response_sha256",
    ],
)
def test_wrong_or_missing_provenance(bundle, field):
    b, records = bundle
    r = copy.deepcopy(records[0])
    del r["row"]["provenance"][field]
    with pytest.raises((ContractError, KeyError)):
        verify_record(r, b, b["method"]["s26_plan"]["candidates"][0])


@pytest.mark.parametrize("change", ["missing", "duplicate", "rehash"])
def test_corruption_cannot_be_fixed_by_outer_hash(bundle, change):
    b, records = bundle
    result = select_method(b["method"], [r["row"] for r in records], b["method"]["plan_sha256"])
    if change == "missing":
        records.pop()
    elif change == "duplicate":
        records.append(records[0])
    else:
        result["assessments"][0]["metrics"]["failures"] = 0
        rehash(result, "result_sha256")
    with pytest.raises(ContractError):
        verify_result(result, b, records)


@pytest.mark.parametrize("case", benchmark()["cases"], ids=lambda c: c["case_id"])
def test_independent_oracle_same_semantics(case):
    for raw in (
        json.dumps(case["expected"]),
        "not json",
        '{"label":NaN}',
        "{}",
        json.dumps({**case["expected"], "evidence": []}),
        json.dumps(
            {
                **case["expected"],
                "needs_review": not case["expected"]["needs_review"],
                "label": "relevant" if case["expected"]["needs_review"] else None,
            }
        ),
    ):
        original = assess(raw, case)
        independent = parse_score(raw, case)
        for key in (
            "critical",
            "malformed",
            "classification_errors",
            "evidence_errors",
            "rationale_errors",
        ):
            assert original[key] == independent[key]
        assert original["review_errors"] == independent["needs_review_mismatch_count"]
        assert original["parsed_sha256"] == independent["parsed"]


def test_canonical_bytes_receipts_and_private_exclusive_io(tmp_path):
    out = tmp_path / "private"
    directory(out)
    value = {"z": "ação", "a": {"y": 2, "x": 1}}
    write(out / "one.json", value)
    write(out / "two.json", {"a": {"x": 1, "y": 2}, "z": "ação"})
    assert (out / "one.json").read_bytes() == (out / "two.json").read_bytes() == canonical(value)
    assert read(out / "one.json") == value
    with pytest.raises(FileExistsError):
        write(out / "one.json", value)
    (out / "one.json").write_text(json.dumps(value, indent=2))
    with pytest.raises(ContractError):
        read(out / "one.json")
    link = out / "link"
    link.symlink_to(out / "two.json")
    with pytest.raises(ContractError):
        write(link, value)


@pytest.mark.parametrize("failure", ["timeout", "crash", "missing", "cancel"])
def test_subprocess_failures_and_no_retry(failure):
    with (
        patch("aries.model_benchmark.transport.subprocess.Popen") as popen,
        patch("aries.model_benchmark.transport.os.killpg") as kill,
    ):
        proc = popen.return_value
        proc.pid = 123
        proc.returncode = 1
        if failure == "missing":
            popen.side_effect = OSError("test")
        elif failure == "timeout":
            proc.communicate.side_effect = [
                subprocess.TimeoutExpired("test", 300),
                ("partial", "error"),
            ]
        elif failure == "cancel":
            proc.communicate.side_effect = [KeyboardInterrupt, ("partial", "error")]
        else:
            proc.communicate.return_value = ("", "error")
        if failure == "cancel":
            with pytest.raises(KeyboardInterrupt):
                run_process(Path("/runtime"), Path("/model"), "synthetic", {}, 11)
        else:
            result = run_process(Path("/runtime"), Path("/model"), "synthetic", {}, 11)
            assert (
                result["error_code"]
                == {"timeout": "TIMEOUT", "crash": None, "missing": "EXECUTOR_UNAVAILABLE"}[failure]
            )
        assert popen.call_count == 1
        assert kill.called == (failure in ("timeout", "cancel"))


@pytest.mark.parametrize(
    "change",
    [
        "network",
        "mount",
        "duplicate_marker",
        "missing_eog",
        "crash",
        "timeout",
        "malformed",
        "success",
    ],
)
def test_process_observations(change):
    p = process("{}")
    if change == "network":
        p["stderr"] = p["stderr"].replace('"lo"', '"eth0"')
    elif change == "mount":
        p["stderr"] = p["stderr"].replace(
            '"private_workspace_visible": false', '"private_workspace_visible": true'
        )
    elif change == "duplicate_marker":
        p["stderr"] += "\nARIES_ISOLATION={}"
    elif change == "missing_eog":
        p["stdout"] = "{}"
    elif change == "crash":
        p["exit_code"] = 1
    elif change == "timeout":
        p["error_code"] = "TIMEOUT"
    elif change == "malformed":
        p["stdout"] = "bad [end of text]\n"
    if change in ("network", "mount", "duplicate_marker"):
        with pytest.raises(ContractError):
            observations(p)
    else:
        raw, error, _, resources = observations(p)
        assert (error is None) == (change in ("success", "malformed"))
        assert resources["peak_vram_bytes"] is None
        if change == "malformed":
            assert raw == "bad"


def test_frozen_render_no_expected_or_human_corpus():
    case = benchmark()["cases"][0]
    text = rendered(case)
    assert canonical(case["input"]).decode() in text
    assert '"expected"' not in text
    assert "--no-context-shift" in command_arguments(11)
    from aries.candidate_provisioning.local import sandbox_command

    cmd = sandbox_command(
        Path("/runtime"), Path("/model"), Path("/finite-input"), command_arguments(11)
    )
    assert "--unshare-all" in cmd
    assert "/home" not in cmd and not any("s21" in arg for arg in cmd)


def test_prospective_escalation_no_posthoc_criterion():
    p = escalation_policy()
    assert p["trigger"] == "NO_ELIGIBLE_WINNER"
    assert p["other_insufficiency_criterion"] is None
    assert p["posthoc_tuning"] is False
    assert "NEW_CANDIDATE_SET_PLAN_VERSION_EXTERNAL_ANCHOR" in p["second_phase"]
    p["trigger"] = "winner"
    assert escalation_policy()["trigger"] == "NO_ELIGIBLE_WINNER"


@pytest.fixture
def binding_fixture(monkeypatch):
    from aries.candidate_provisioning.profile import benchmark_transport
    from aries.model_benchmark import control

    cs = [model_candidate("A"), model_candidate("B")]
    method = create_method_plan(spec(cs))
    p = {"method": method, "plan_sha256": control.S27_ANCHOR, "transport": benchmark_transport()}
    sw = {"commit": control.BASELINE, "tree_sha256": "f" * 64, "files": {}, "scripts": {}}
    monkeypatch.setattr(control, "source_snapshot", lambda: sw)
    h = method["s26_plan"]["hardware"]
    monkeypatch.setattr(
        control,
        "read_private",
        lambda _: {
            "memory_bytes": {"MemAvailable": h["ram_available_bytes"]},
            "disk_bytes": {"free": h["disk_available_bytes"]},
            "os": {"PRETTY_NAME": h["os"]},
            "cpu": {"model name": h["cpu"]},
            "architecture": h["architecture"],
            "gpus": [],
        },
    )
    monkeypatch.setattr(control, "file_digest", lambda _: "f" * 64)
    probes = {}
    receipts = {}
    from aries.model_benchmark.transport import observations

    for c in cs:
        name = "data/s28-probes-v1/" + c["candidate_id"] + ".json"
        probes[name] = "f" * 64
        proc = process('{"status":"ok","count":2}')
        raw, _, isolation, resources = observations(proc)
        receipts[name] = {
            "purpose": "S28_TECHNICAL_PROBE",
            "probe_passed": True,
            "software": sw,
            "candidate_id": c["candidate_id"],
            "descriptor_sha256": c["descriptor"]["descriptor_sha256"],
            "configuration_sha256": fingerprint(c["configuration"]),
            "process": proc,
            "raw_response": raw,
            "isolation": isolation,
            "resources": resources,
            "benchmark_executed": False,
            "human_data_seen": False,
        }
    monkeypatch.setattr(control, "read", lambda path: receipts[str(path.relative_to(control.ROOT))])
    b = control.build_binding(p, method["s26_plan"]["hardware"], probes)
    return p, b, receipts


def test_binding_canonical_replay_and_new_software(binding_fixture):
    from aries.model_benchmark.control import build_binding, verify_binding

    p, b, _ = binding_fixture
    verify_binding(b, b["binding_sha256"], p)
    replay = build_binding(
        p, b["method"]["s26_plan"]["hardware"], dict(reversed(list(b["probes"].items())))
    )
    assert canonical(b) == canonical(replay)
    assert b["method"]["s26_plan"]["candidates"] == p["method"]["s26_plan"]["candidates"]
    assert (
        b["method"]["s26_plan"]["executor_code_sha256"]
        != p["method"]["s26_plan"]["executor_code_sha256"]
    )


@pytest.mark.parametrize(
    "field",
    [
        "s27_plan_sha256",
        "s27_plan_file_sha256",
        "s27_external_anchor_file_sha256",
        "host_inventory_sha256",
        "software",
        "runner_sha256",
        "transport",
        "command_profile",
        "escalation",
        "context_gate_60",
        "real_pass_authorized",
        "serialization",
        "resource_policy",
    ],
)
def test_rehashed_binding_corruption(binding_fixture, field):
    from aries.model_benchmark.control import verify_binding

    p, b, _ = binding_fixture
    anchor = b["binding_sha256"]
    b[field] = "CHANGED"
    rehash(b, "binding_sha256")
    with pytest.raises((ContractError, TypeError)):
        verify_binding(b, anchor, p)
    with pytest.raises((ContractError, TypeError)):
        verify_binding(b, b["binding_sha256"], p)


@pytest.mark.parametrize(
    "field",
    [
        "probe_passed",
        "software",
        "descriptor_sha256",
        "configuration_sha256",
        "raw_response",
        "benchmark_executed",
        "human_data_seen",
    ],
)
def test_bad_probe_blocks_freeze(binding_fixture, field):
    from aries.model_benchmark.control import verify_binding

    p, b, receipts = binding_fixture
    next(iter(receipts.values()))[field] = "CHANGED"
    with pytest.raises(ContractError):
        verify_binding(b, b["binding_sha256"], p)


@pytest.mark.parametrize("winner", [True, False])
def test_escalation_trigger_matches_decision(winner):
    from aries.annotation.checkpoint import seal
    from aries.model_benchmark.control import escalation_state

    result = seal(
        {
            "status": "DECISION_RECORDED" if winner else "NO_ELIGIBLE_WINNER",
            "winner": "candidate" if winner else None,
            "ordered_candidates": ["candidate"] if winner else [],
        },
        "result_sha256",
    )
    assert escalation_state(result) == (
        "NOT_TRIGGERED_ELIGIBLE_WINNER" if winner else "ESCALATION_REQUIRED_NEW_PROSPECTIVE_PLAN"
    )


@pytest.mark.parametrize("failed", [False, True])
def test_independent_aggregate_lexicographic_tie_and_acceptance(failed):
    """Pure aggregation canary; measured-cost fixture is never an S28 process receipt."""
    from test_machine_executor import change_output, runs

    from aries.machine_executor.benchmark import case_by_id
    from aries.model_benchmark.verification import recompute

    method = create_method_plan(spec([candidate("A"), candidate("B")]))
    rows = runs(method["s26_plan"])
    first = method["s26_plan"]["candidates"][0]["candidate_id"]
    if failed:
        for row in rows:
            if row["candidate_id"] == first:
                change_output(row, rationale_rule="WRONG")
    expected = select_method(method, rows, method["plan_sha256"])
    records = [{"row": row} for row in rows]
    with patch(
        "aries.model_benchmark.verification.verify_record",
        side_effect=lambda r, _b, _c: parse_score(
            r["row"]["raw_response"], case_by_id(r["row"]["case_id"])
        ),
    ):
        actual = recompute({"method": method}, records)
    assert actual == expected
    assert (actual["winner"] == first) is not failed
    assert len(actual["ordered_candidates"]) == (1 if failed else 2)


@pytest.mark.parametrize(
    "field", ["configuration", "descriptor", "procedure", "artifacts", "hardware"]
)
def test_frozen_inner_method_corruption(binding_fixture, field):
    from aries.model_benchmark.control import verify_binding

    p, b, _ = binding_fixture
    inner = b["method"]["s26_plan"]
    if field == "configuration":
        inner["candidates"][0][field]["seed"] = 47
    elif field == "descriptor":
        inner["candidates"][0][field]["backend"]["version"] = "changed"
        rehash(inner["candidates"][0][field], "descriptor_sha256")
    elif field == "hardware":
        inner[field]["ram_available_bytes"] += 1
    else:
        inner[field] = {}
    rehash(inner, "plan_sha256")
    rehash(b["method"], "plan_sha256")
    rehash(b, "binding_sha256")
    with pytest.raises(ContractError):
        verify_binding(b, b["binding_sha256"], p)


def test_changed_benchmark_rejected_before_inference(tmp_path, monkeypatch):
    import aries.machine_executor.benchmark as module

    contents = copy.deepcopy(benchmark())
    contents["cases"][0]["input"]["prepared_text"] += " CHANGED"
    file = tmp_path / "changed.json"
    file.write_text(json.dumps(contents))
    monkeypatch.setattr(module, "BENCHMARK_FILE", file)
    with patch("aries.model_benchmark.transport.run_process", side_effect=AssertionError):
        with pytest.raises(ContractError):
            module.benchmark()


def test_new_candidate_requires_new_plan_and_external_anchor(binding_fixture):
    from aries.model_benchmark.control import verify_binding

    p, b, _ = binding_fixture
    anchor = b["binding_sha256"]
    b["method"]["s26_plan"]["candidates"].append(model_candidate("LARGER-PROSPECTIVE-ONLY"))
    rehash(b["method"]["s26_plan"], "plan_sha256")
    rehash(b["method"], "plan_sha256")
    rehash(b, "binding_sha256")
    for retained in (anchor, b["binding_sha256"]):
        with pytest.raises(ContractError):
            verify_binding(b, retained, p)

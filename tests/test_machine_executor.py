"""S26 SYNTHETIC / ENGINEERING ONLY; no model, real selected document or human output."""

import copy
import json
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from unittest.mock import patch

import pytest

from aries.annotation.checkpoint import seal
from aries.annotation.response_io import read_private, write_bundle
from aries.annotation.workflow import write_artifact
from aries.contracts import ContractError
from aries.machine_executor.__main__ import main
from aries.machine_executor.benchmark import assess, benchmark, prompt_text
from aries.machine_executor.contracts import (
    GATES,
    LOCAL_POLICY,
    PARAMETERS,
    gate_failures,
    validate_candidate,
    validate_configuration,
    validate_descriptor,
)
from aries.machine_executor.executor import (
    MachineInferenceRequest,
    RawMachineResponse,
    execute_synthetic,
    unavailable_preflight,
    validate_preflight,
)
from aries.machine_executor.provenance import binding
from aries.machine_executor.selection import create_plan, schedule, select, verify_plan
from aries.machine_executor.verification import verify_result
from aries.machine_executor.workflow import freeze_plan, inspect_plan, inspect_result
from aries.preprocessing.contracts import fingerprint

HARDWARE = {
    "host_id": "SYNTHETIC-HOST",
    "os": "SYNTHETIC-OS",
    "architecture": "SYNTHETIC",
    "cpu": "SYNTHETIC-CPU",
    "ram_available_bytes": 1000,
    "gpus": [],
    "vram_bytes": 0,
    "disk_available_bytes": 10000,
}


def descriptor(name="test-a", seed=True):
    return seal(
        {
            "schema_version": "machine-executor-descriptor-v1",
            "backend": {
                "kind": "SYNTHETIC",
                "name": "TEST-ONLY",
                "version": "1",
                "artifact_sha256": "a" * 64,
            },
            "model": {
                "family": None,
                "name": name,
                "revision": "1",
                "artifact": "SYNTHETIC-NOT-WEIGHTS",
                "sha256": fingerprint(name),
                "size_bytes": 1,
            },
            "tokenizer": {
                "status": "NOT_APPLICABLE",
                "name": None,
                "revision": None,
                "sha256": None,
            },
            "license": {
                "identifier": "SYNTHETIC",
                "reference": "ENGINEERING-ONLY",
                "evidence_sha256": "b" * 64,
            },
            "policy": copy.deepcopy(LOCAL_POLICY),
            "endpoint_class": "IN_PROCESS",
            "context_window": 4096,
            "structured_output_support": "VALIDATED_JSON",
            "capabilities": {
                k: ("SUPPORTED" if k == "seed" and seed else "NOT_APPLICABLE")
                for k in (*PARAMETERS, "backend_options", "model_options")
            },
            "provenance_capabilities": {
                k: True
                for k in (
                    "effective_parameters",
                    "isolation",
                    "network_evidence",
                    "runtime_identity",
                )
            },
            "runtime_requirements": {
                "ram_bytes": None,
                "vram_bytes": None,
                "disk_bytes": None,
                "notes": "SYNTHETIC ONLY",
            },
            "synthetic_only": True,
        },
        "descriptor_sha256",
    )


def candidate(name="test-a", seed=True):
    d = descriptor(name, seed)
    c = {
        k: (11 if k == "seed" and seed else None)
        for k in (*PARAMETERS, "backend_options", "model_options")
    }
    return {
        "candidate_id": fingerprint({"descriptor": d, "configuration": c}),
        "origin": "SYNTHETIC_TEST_CODE",
        "descriptor": d,
        "configuration": c,
        "gates": {
            g: {"status": "PASS", "evidence_sha256": "e" * 64, "reason": "SYNTHETIC TEST ONLY"}
            for g in GATES
        },
    }


def spec(candidates=None):
    return {
        "plan_version": "synthetic-plan-v1",
        "candidates": [candidate()] if candidates is None else candidates,
        "hardware": copy.deepcopy(HARDWARE),
        "aries_commit": "a" * 40,
        "executor_code_sha256": "b" * 64,
    }


def disk_spec(candidates=None):
    from aries.historical_cli import software_snapshot

    s = spec(candidates)
    software = software_snapshot()
    s.update(aries_commit=software["commit"], executor_code_sha256=software["tree_sha256"])
    return s


def rehash(value, key):
    value[key] = fingerprint({k: v for k, v in value.items() if k != key})


def runs(plan):
    rows = []
    cases = {c["case_id"]: c for c in benchmark()["cases"]}
    now = datetime.now(timezone.utc) - timedelta(seconds=2)
    for c in plan["candidates"]:
        if gate_failures(c):
            continue
        for id_, seed, repeat in schedule(c):
            case = cases[id_]
            raw = json.dumps(case["expected"])
            parsed = assess(raw, case)["parsed_sha256"]
            config = {**c["configuration"], "seed": seed}
            p = {
                "schema_version": "machine-run-provenance-v1",
                "binding": binding(plan, c),
                "input_sha256": fingerprint(case["input"]),
                "pass_id": f"benchmark-{id_}-{seed}-{repeat}",
                "seed": seed,
                "effective_parameters": config,
                "hardware": copy.deepcopy(HARDWARE),
                "hardware_sha256": fingerprint(HARDWARE),
                "started_at": now.isoformat(),
                "finished_at": (now + timedelta(milliseconds=10)).isoformat(),
                "wall_time_ms": 10,
                "input_tokens": None,
                "output_tokens": None,
                "peak_ram_bytes": 10,
                "peak_vram_bytes": 0,
                "raw_response_sha256": sha256(raw.encode()).hexdigest(),
                "parsed_response_sha256": parsed,
                "status": "SUCCEEDED",
                "error_code": None,
                "network_used": False,
                "truncated": False,
                "human_data_seen": False,
                "isolation_evidence_sha256": "c" * 64,
                "network_evidence_sha256": "d" * 64,
                "attestation": "SYNTHETIC_ENGINEERING_ONLY",
            }
            rows.append(
                {
                    "candidate_id": c["candidate_id"],
                    "case_id": id_,
                    "seed": seed,
                    "repeat": repeat,
                    "raw_response": raw,
                    "provenance": p,
                }
            )
    return rows


def change_output(row, **changes):
    obj = json.loads(row["raw_response"])
    obj.update(changes)
    raw = json.dumps(obj)
    case = next(c for c in benchmark()["cases"] if c["case_id"] == row["case_id"])
    row["raw_response"] = raw
    row["provenance"]["raw_response_sha256"] = sha256(raw.encode()).hexdigest()
    row["provenance"]["parsed_response_sha256"] = assess(raw, case)["parsed_sha256"]


def test_descriptor_and_configuration_identity():
    c = candidate()
    assert validate_candidate(c) == c
    assert validate_descriptor(c["descriptor"]) == c["descriptor"]
    assert candidate("other")["candidate_id"] != c["candidate_id"]
    assert candidate(seed=False)["configuration"]["seed"] is None


@pytest.mark.parametrize(
    "kind",
    [
        "version",
        "extra",
        "local",
        "fallback",
        "remote",
        "identity",
        "missing_digest",
        "capability",
        "unknown_support",
        "seed",
        "context",
        "tokenizer",
    ],
)
def test_descriptor_invalid(kind):
    c = candidate()
    d = c["descriptor"]
    if kind == "version":
        d["schema_version"] = "v2"
    if kind == "extra":
        d["secret"] = "PRIVATE"
    if kind == "local":
        d["policy"]["local_only"] = False
    if kind == "fallback":
        d["policy"]["cloud_fallback"] = "ALLOWED"
    if kind == "remote":
        d["endpoint_class"] = "PUBLIC_REMOTE"
    if kind == "identity":
        c["candidate_id"] = "f" * 64
    if kind == "missing_digest":
        d["model"]["sha256"] = None
    if kind == "capability":
        c["configuration"]["temperature"] = 1
    if kind == "unknown_support":
        d["capabilities"]["seed"] = "MAYBE"
    if kind == "seed":
        c["configuration"]["seed"] = True
    if kind == "context":
        d["context_window"] = 0
    if kind == "tokenizer":
        d["tokenizer"]["name"] = "not applicable but populated"
    rehash(d, "descriptor_sha256")
    if kind != "identity":
        c["candidate_id"] = fingerprint({"descriptor": d, "configuration": c["configuration"]})
    with pytest.raises(ContractError):
        validate_candidate(c)


@pytest.mark.parametrize("parameter", PARAMETERS)
def test_unsupported_parameters_not_silently_ignored(parameter):
    d = descriptor(seed=False)
    c = candidate(seed=False)["configuration"]
    c[parameter] = "unsupported"
    with pytest.raises(ContractError):
        validate_configuration(c, d)


@pytest.mark.parametrize("gate", list(GATES))
@pytest.mark.parametrize("status", ["FAIL", "UNKNOWN"])
def test_each_hard_gate_is_noncompensable(gate, status):
    c = candidate()
    c["gates"][gate]["status"] = status
    assert gate_failures(c) == [gate]
    p = create_plan(spec([c]))
    r = select(p, [], p["plan_sha256"])
    assert r["winner"] is None and r["assessments"][0]["metrics"] is None
    assert verify_result(r, p, [], p["plan_sha256"])["eligible_count"] == 0


def test_multiple_and_capability_gates():
    c = candidate()
    c["gates"]["G1"]["status"] = "FAIL"
    c["gates"]["G4"]["status"] = "UNKNOWN"
    c["descriptor"]["structured_output_support"] = "NONE"
    rehash(c["descriptor"], "descriptor_sha256")
    c["candidate_id"] = fingerprint(
        {"descriptor": c["descriptor"], "configuration": c["configuration"]}
    )
    assert gate_failures(c) == ["G1", "G4", "G7"]


def test_plan_canonical_replay_no_builder_used_by_verifier():
    a, b = candidate(), candidate("test-b")
    p = create_plan(spec([a, b]))
    q = create_plan(spec([b, a]))
    assert p == q
    with patch("aries.machine_executor.selection.create_plan", side_effect=AssertionError):
        assert verify_plan(p, p["plan_sha256"]) == p
    with pytest.raises(ContractError):
        create_plan(spec([a, a]))


@pytest.mark.parametrize(
    "kind",
    [
        "ranking",
        "benchmark",
        "candidates",
        "parameters",
        "hardware",
        "prompt",
        "version",
        "seed",
        "code",
    ],
)
def test_rehashed_plan_mutation_external_anchor(kind):
    p = create_plan(spec())
    anchor = p["plan_sha256"]
    q = copy.deepcopy(p)
    if kind == "ranking":
        q["procedure"]["ranking"].reverse()
    if kind == "benchmark":
        q["procedure"]["benchmark_sha256"] = "e" * 64
    if kind == "candidates":
        q["candidates"] = []
    if kind == "parameters":
        q["candidates"][0]["configuration"]["seed"] = 100
    if kind == "hardware":
        q["hardware"]["cpu"] = "other"
    if kind == "prompt":
        q["artifacts"]["prompt"]["sha256"] = "f" * 64
    if kind == "version":
        q["plan_version"] = "new-version"
    if kind == "seed":
        q["procedure"]["seeds"] = [1]
    if kind == "code":
        q["executor_code_sha256"] = "d" * 64
    rehash(q, "plan_sha256")
    with pytest.raises(ContractError):
        verify_plan(q, anchor)


def test_benchmark_fixture_expectations_and_coverage():
    b = benchmark()
    assert len(b["cases"]) == 20
    assert b["purpose"] == "SYNTHETIC_ENGINEERING_ONLY"
    for case in b["cases"]:
        assert case["provenance"] == "SYNTHETIC_ENGINEERING_ONLY"
        assert case["guide_rule"] in b["rules"]
        score = assess(json.dumps(case["expected"]), case)
        assert all(
            score[k] == 0
            for k in (
                "critical",
                "classification_errors",
                "review_errors",
                "evidence_errors",
                "rationale_errors",
            )
        )
    assert sum(c["expected"]["needs_review"] for c in b["cases"]) == 2


@pytest.mark.parametrize(
    "output",
    ["not JSON", "{}", '{"label":null,"label":null}', '{"label":NaN}', '{"human_annotation":true}'],
)
def test_malformed_and_leakage_are_critical(output):
    assert assess(output, benchmark()["cases"][0])["critical"] == 1


def test_wrong_evidence_rationale_and_review_diagnostics():
    case = benchmark()["cases"][0]
    x = copy.deepcopy(case["expected"])
    x["evidence"][0]["end"] = 1
    x["rationale_rule"] = "UNSUPPORTED_INFECTION_CLAIM"
    score = assess(json.dumps(x), case)
    assert score["critical"] == 0 and score["evidence_errors"] == score["rationale_errors"] == 1
    x["evidence"][0]["end"] = 999999
    assert assess(json.dumps(x), case)["critical"] == 1
    case = next(c for c in benchmark()["cases"] if c["case_id"] == "insufficient")
    x = copy.deepcopy(case["expected"])
    x.update(label="irrelevant", needs_review=False)
    assert assess(json.dumps(x), case)["review_errors"] == 1


def test_quality_precedes_cost_and_order_independent():
    p = create_plan(spec([candidate(), candidate("b")]))
    rows = runs(p)
    first = p["candidates"][0]["candidate_id"]
    bad = next(r for r in rows if r["candidate_id"] == first)
    change_output(bad, label="irrelevant")
    for row in rows:
        if row["candidate_id"] != first:
            row["provenance"]["peak_ram_bytes"] = 999999
    r = select(p, rows, p["plan_sha256"])
    assert r["winner"] != first
    assert select(p, list(reversed(rows)), p["plan_sha256"]) == r
    with patch("aries.machine_executor.selection.select", side_effect=AssertionError):
        assert verify_result(r, p, rows, p["plan_sha256"])["eligible_count"] == 2


def test_exact_tie_uses_canonical_identity_and_crossseed_policy():
    p = create_plan(spec([candidate(), candidate("b")]))
    r = select(p, runs(p), p["plan_sha256"])
    assert r["winner"] == min(c["candidate_id"] for c in p["candidates"])
    q = create_plan(spec([candidate(), candidate("b", False)]))
    assert q["cross_seed_rank"] is False
    assert (
        verify_result(select(q, runs(q), q["plan_sha256"]), q, runs(q), q["plan_sha256"])[
            "eligible_count"
        ]
        == 2
    )


@pytest.mark.parametrize(
    "damage",
    [
        "binding",
        "runtime",
        "model",
        "prompt",
        "guide",
        "schema",
        "input",
        "hardware",
        "network",
        "truncated",
        "human",
        "effective",
        "missing",
        "response",
        "time",
    ],
)
def test_provenance_corruption_excludes_candidate(damage):
    p = create_plan(spec())
    rows = runs(p)
    v = rows[0]["provenance"]
    if damage == "binding":
        v["binding"]["plan_sha256"] = "f" * 64
    if damage == "runtime":
        v["binding"]["descriptor_sha256"] = "f" * 64
    if damage == "model":
        v["binding"]["candidate_id"] = "f" * 64
    if damage in ("prompt", "guide", "schema"):
        v["binding"] = copy.deepcopy(v["binding"])
        v["binding"]["artifacts"][damage]["sha256"] = "f" * 64
    if damage == "input":
        v["input_sha256"] = "f" * 64
    if damage == "hardware":
        v["hardware"]["cpu"] = "other"
        v["hardware_sha256"] = fingerprint(v["hardware"])
    if damage == "network":
        v["network_used"] = True
    if damage == "truncated":
        v["truncated"] = True
    if damage == "human":
        v["human_data_seen"] = True
    if damage == "effective":
        v["effective_parameters"]["seed"] = 400
    if damage == "missing":
        del v["isolation_evidence_sha256"]
    if damage == "response":
        v["raw_response_sha256"] = "f" * 64
    if damage == "time":
        v["finished_at"] = v["started_at"]
    r = select(p, rows, p["plan_sha256"])
    assert r["winner"] is None
    assert r["assessments"][0]["metrics"]["critical"] >= 1


def test_missing_duplicate_wrong_plan_and_rehashed_result():
    p = create_plan(spec())
    rows = runs(p)
    r = select(p, rows, p["plan_sha256"])
    for broken in (rows[:-1], rows + [rows[0]]):
        with pytest.raises(ContractError):
            select(p, broken, p["plan_sha256"])
    r["winner"] = None
    rehash(r, "result_sha256")
    with pytest.raises(ContractError):
        verify_result(r, p, rows, p["plan_sha256"])
    q = create_plan(spec([candidate("other")]))
    with pytest.raises(ContractError):
        verify_result(select(p, rows, p["plan_sha256"]), q, rows, q["plan_sha256"])


def test_operational_failure_and_unknown_memory_never_win():
    p = create_plan(spec())
    rows = runs(p)
    rows[0]["provenance"]["peak_vram_bytes"] = None
    assert select(p, rows, p["plan_sha256"])["winner"] is None
    rows = runs(p)
    v = rows[0]["provenance"]
    rows[0]["raw_response"] = None
    v.update(
        status="ERROR", error_code="TIMEOUT", raw_response_sha256=None, parsed_response_sha256=None
    )
    assert select(p, rows, p["plan_sha256"])["assessments"][0]["metrics"]["failures"] == 1


def test_output_stability_is_observed_not_guaranteed():
    p = create_plan(spec())
    rows = runs(p)
    change_output(rows[1], rationale_rule="INCIDENTAL")
    m = select(p, rows, p["plan_sha256"])["assessments"][0]["metrics"]
    assert m["same_seed_divergences"] == 1
    change_output(rows[2], rationale_rule="INCIDENTAL")
    assert (
        select(p, rows, p["plan_sha256"])["assessments"][0]["metrics"]["cross_seed_divergences"]
        == 1
    )


class FixtureExecutor:
    """Test-only finite oracle, CANNOT PROCESS REAL S21 DATA."""

    def __init__(self, c):
        self.plan = create_plan(spec([c]))
        self.c = c
        self.calls = 0

    def describe(self):
        return self.c["descriptor"]

    def preflight(self):
        return {
            **unavailable_preflight(),
            "status": "AVAILABLE",
            "runtime_version": "1",
            "artifact_loaded": True,
            "configured_context": 100,
            "synthetic_smoke": "PASSED",
            "structured_conformance": True,
            "wall_time_ms": 1,
            "peak_ram_bytes": 1,
            "peak_vram_bytes": 0,
            "output_sha256": "a" * 64,
            "error_code": None,
            "limitations": [],
        }

    def infer(self, request):
        assert request.purpose == "SYNTHETIC_ENGINEERING_ONLY"
        case = next(c for c in benchmark()["cases"] if c["case_id"] == request.case_id)
        assert request.input == case["input"]
        self.calls += 1
        row = next(
            r
            for r in runs(self.plan)
            if r["case_id"] == request.case_id
            and r["seed"] == request.seed
            and r["repeat"] == request.repetition
        )
        return RawMachineResponse(row["raw_response"], row["provenance"])


def test_executor_scope_and_unavailable_without_fallback():
    c = candidate()
    e = FixtureExecutor(c)
    case = benchmark()["cases"][0]
    req = MachineInferenceRequest(
        "SYNTHETIC_ENGINEERING_ONLY",
        case["case_id"],
        case["input"],
        fingerprint(case["input"]),
        prompt_text(),
        c["configuration"],
        binding(e.plan, c),
        11,
        0,
    )
    assert execute_synthetic(e, c, req, e.plan, e.plan["plan_sha256"]).raw_response and e.calls == 1
    for bad in (
        replace(req, purpose="REAL_S21"),
        replace(req, input={"prepared_text": "PRIVATE"}),
        replace(req, prompt="PRIVATE"),
    ):
        with pytest.raises(ContractError):
            execute_synthetic(e, c, bad, e.plan, e.plan["plan_sha256"])
    assert e.calls == 1
    with pytest.raises(ContractError, match="EXECUTOR_UNAVAILABLE"):
        execute_synthetic(None, c, req, e.plan, e.plan["plan_sha256"])


@pytest.mark.parametrize(
    "status", ["NOT_TESTED", "AVAILABLE", "AVAILABLE_WITH_LIMITATIONS", "UNAVAILABLE", "INCOMPLETE"]
)
def test_preflight_states_and_no_gpu_semantics(status):
    e = FixtureExecutor(candidate())
    p = e.preflight()
    p["status"] = status
    if status == "AVAILABLE_WITH_LIMITATIONS":
        p["limitations"] = ["GPU_NOT_PROBED"]
    assert validate_preflight(p, e.describe())["status"] == status
    assert unavailable_preflight()["hardware"]["vram_bytes"] is None
    if status == "AVAILABLE":
        p["artifact_loaded"] = None
        with pytest.raises(ContractError):
            validate_preflight(p, e.describe())


def test_cli_privacy_and_no_inference_command(tmp_path, capsys):
    assert main(["describe"]) == 0
    assert "NOT_SELECTED" in capsys.readouterr().out
    assert main(["preflight"]) == 0
    assert "UNAVAILABLE" in capsys.readouterr().out
    p = tmp_path / "secret.json"
    write_artifact(p, {"PRIVATE_SELECTED_TEXT": "PRIVATE_SELECTED_ID"})
    assert main(["validate-descriptor", "--input", str(p)]) == 1
    captured = capsys.readouterr()
    assert "PRIVATE" not in captured.err + captured.out
    with pytest.raises(SystemExit):
        main(["infer"])


def test_private_plan_replay_receipts_and_independent_disk_verify(tmp_path):
    s = disk_spec([])
    a = tmp_path / "a"
    b = tmp_path / "b"
    left = freeze_plan(a, s, confirm=True)
    right = freeze_plan(b, s, confirm=True)
    assert left == right and (a / "plan.json").read_bytes() == (b / "plan.json").read_bytes()
    assert (a / "execution.json").read_bytes() != (b / "execution.json").read_bytes()
    assert a.stat().st_mode & 0o777 == 0o700
    assert all(p.stat().st_mode & 0o777 == 0o600 for p in a.iterdir())
    with patch("aries.machine_executor.selection.create_plan", side_effect=AssertionError):
        assert inspect_plan(a, left["plan_sha256"]) == left
    with pytest.raises(FileExistsError):
        freeze_plan(a, s, confirm=True)
    with pytest.raises(ContractError):
        freeze_plan(tmp_path / "no", s)
    link = tmp_path / "link"
    link.symlink_to(a, target_is_directory=True)
    with pytest.raises(ContractError):
        inspect_plan(link, left["plan_sha256"])
    (a / "plan.json").chmod(0o644)
    with pytest.raises(ContractError):
        inspect_plan(a, left["plan_sha256"])


def test_freeze_precedes_results_on_disk(tmp_path):
    directory = tmp_path / "plan"
    freeze_plan(directory, disk_spec(), confirm=True)
    p = read_private(directory / "plan.json")
    rows = runs(p)
    result = select(p, rows, p["plan_sha256"])
    out = tmp_path / "result"
    write_bundle(out, {"runs.json": {"attempts": rows}, "result.json": result})
    # Synthetic runs deliberately timestamped before the freeze; reject despite valid hashes.
    with pytest.raises(ContractError, match="FROZEN_WINDOW"):
        inspect_result(out, directory, p["plan_sha256"])


def test_successful_independent_result_bundle_and_tamper(tmp_path):
    # Explicit synthetic chronology; no wall-clock sleeps or external services.
    from aries.machine_executor import workflow

    plan_dir = tmp_path / "plan"
    with patch("aries.annotation.response_io.datetime") as clock:
        clock.now.return_value = datetime(2026, 1, 1, tzinfo=timezone.utc)
        freeze_plan(plan_dir, disk_spec(), confirm=True)
    p = read_private(plan_dir / "plan.json")
    rows = runs(p)
    result = select(p, rows, p["plan_sha256"])
    out = tmp_path / "result"
    write_bundle(out, {"runs.json": {"attempts": rows}, "result.json": result})
    with patch("aries.machine_executor.selection.select", side_effect=AssertionError):
        assert workflow.inspect_result(out, plan_dir, p["plan_sha256"])["eligible_count"] == 1
    result["assessments"][0]["metrics"]["classification_errors"] = 100
    rehash(result, "result_sha256")
    with pytest.raises(ContractError):
        verify_result(result, p, rows, p["plan_sha256"])


def test_core_seed_capability_options_are_fingerprinted():
    c = candidate()
    d = c["descriptor"]
    d["capabilities"]["backend_options"] = "SUPPORTED"
    c["configuration"]["backend_options"] = {"synthetic_setting": {"value": 1}}
    rehash(d, "descriptor_sha256")
    c["candidate_id"] = fingerprint({"descriptor": d, "configuration": c["configuration"]})
    assert validate_candidate(c)
    c["configuration"]["backend_options"]["synthetic_setting"]["value"] = 2
    with pytest.raises(ContractError):
        validate_candidate(c)


def test_critical_leakage_cannot_be_compensated_by_performance():
    p = create_plan(spec([candidate(), candidate("b")]))
    rows = runs(p)
    id_ = p["candidates"][0]["candidate_id"]
    row = next(r for r in rows if r["candidate_id"] == id_)
    change_output(row, human_annotation=True)
    result = select(p, rows, p["plan_sha256"])
    assert result["winner"] != id_
    assert result["assessments"][0]["metrics"]["critical"] > 0


def test_run_enumeration_with_fractional_costs_is_canonical():
    p = create_plan(spec())
    rows = runs(p)
    for i, row in enumerate(rows):
        duration = 0.1 + (i % 3) / 10
        start = datetime.fromisoformat(row["provenance"]["started_at"])
        row["provenance"]["wall_time_ms"] = duration
        row["provenance"]["finished_at"] = (start + timedelta(milliseconds=duration)).isoformat()
    assert select(p, rows, p["plan_sha256"]) == select(p, list(reversed(rows)), p["plan_sha256"])


def test_source_rights_guard_reuses_s22_and_s25_without_new_rights():
    from aries.machine_executor.executor import check_real_rights

    sentinel = object()
    # Unit boundary contract: rejection must propagate; cannot turn unknown into permission.
    with (
        patch("aries.machine_executor.executor.verify_request") as verify,
        patch(
            "aries.machine_executor.executor.require_internal_permissions",
            side_effect=ContractError("BLOCKED"),
        ) as rights,
    ):
        from types import SimpleNamespace

        source = SimpleNamespace(context=SimpleNamespace(selection=sentinel, view=sentinel))
        with pytest.raises(ContractError, match="BLOCKED"):
            check_real_rights(source, {}, "machine-pass-A")
        verify.assert_called_once_with({}, source, "machine-pass-A")
        rights.assert_called_once_with(sentinel, sentinel)


def test_real_candidate_denied_before_infer():
    c = candidate()
    c["descriptor"]["synthetic_only"] = False
    rehash(c["descriptor"], "descriptor_sha256")
    c["candidate_id"] = fingerprint(
        {"descriptor": c["descriptor"], "configuration": c["configuration"]}
    )
    e = FixtureExecutor(c)
    case = benchmark()["cases"][0]
    req = MachineInferenceRequest(
        "SYNTHETIC_ENGINEERING_ONLY",
        case["case_id"],
        case["input"],
        fingerprint(case["input"]),
        prompt_text(),
        c["configuration"],
        binding(e.plan, c),
        11,
        0,
    )
    with pytest.raises(ContractError, match="REAL_CANDIDATE_BENCHMARK_NOT_AUTHORIZED"):
        execute_synthetic(e, c, req, e.plan, e.plan["plan_sha256"])
    assert e.calls == 0

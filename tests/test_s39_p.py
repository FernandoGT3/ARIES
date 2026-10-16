"""Engenharia sintética S39-P; nenhum corpus privado, rede ou modelo real."""

import copy
import json
import sys
from dataclasses import FrozenInstanceError, replace
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))

from s37_gcp.config import InferenceError, Settings
from s37_gcp.transport import HttpTransport, Reply
from s37_gcp_v2.adapter import LlamaClassifier
from s37_gcp_v2.smoke import plan as gcp_plan
from s37_gcp_v2.smoke import run as gcp_run
from s39_p import history, inputs, methods, plan, storage, workflow
from s39_p.__main__ import main

from aries.classification import RuleBaselineClassifier
from aries.contracts import ContractError
from aries.preprocessing import Preprocessor
from aries.preprocessing.contracts import fingerprint

BASELINE = methods.Method("RULE_BASELINE", "EXECUTE")
SIMULATED = methods.Method("LLM_EXPERIMENTAL", "SIMULATED")


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    root = tmp_path / "data"
    root.mkdir(mode=0o700)
    inputs.admit(root / "admission")
    return root


def experiment(root, selected=(BASELINE, SIMULATED), *, origin=None, name="plan"):
    digest = plan.build(root / "admission", root / name, selected, historical=origin)
    return root / name, digest


def perform(root, selected=(BASELINE, SIMULATED), *, origin=None):
    directory, digest = experiment(root, selected, origin=origin)
    report = workflow.run(directory, root / "result", expected_plan_sha256=digest)
    return report


def rewrite(path, value):
    path.write_text(json.dumps(value, ensure_ascii=True))


def reseal(path, value):
    rewrite(path, storage.seal(value))


def test_registry_frozen_and_versioned():
    with pytest.raises(FrozenInstanceError):
        BASELINE.mode = "LIVE"
    for name, mode in (
        ("arbitrary", "EXECUTE"),
        ("RULE_BASELINE", "SIMULATED"),
        ("LLM_EXPERIMENTAL", "LIVE"),
    ):
        with pytest.raises(ContractError):
            methods.Method(name, mode)
    for key in (
        "classifier_version",
        "configuration_version",
        "registry_version",
        "prompt_version",
        "output_contract",
    ):
        value = SIMULATED.descriptor()
        value[key] = "changed"
        with pytest.raises(ContractError):
            methods.Method.from_mapping(value)
    with pytest.raises(ContractError):
        methods.method_list([BASELINE.descriptor()] * 2)
    with pytest.raises(ContractError):
        methods.method_list([])


def test_same_snapshot_results_and_no_analytical_query(env, monkeypatch):
    result = perform(env)
    assert [i["comparison"] for i in result["items"]] == ["AGREE", "DISAGREE", "AGREE"]
    assert result["scientific_evaluation"] == "NOT_PERFORMED"
    for item in result["items"]:
        baseline, llm = item["methods"]
        assert baseline["input"] == llm["input"]
        assert baseline["result"]["prepared"] == llm["result"]["prepared"]
        assert baseline["method"]["mode"] == "EXECUTE"
        assert llm["method"]["mode"] == "SIMULATED"
        assert llm["tokens"] is None and llm["model_runtime_observed"] is None
        assert baseline["result"]["result_id"] != llm["result"]["result_id"]
    with (
        patch.object(Preprocessor, "prepare", side_effect=AssertionError("analysis")),
        patch.object(RuleBaselineClassifier, "classify", side_effect=AssertionError("analysis")),
        patch.object(LlamaClassifier, "classify", side_effect=AssertionError("analysis")),
        patch.object(HttpTransport, "__init__", side_effect=AssertionError("network")),
        patch.object(workflow, "execute", side_effect=AssertionError("execute")),
    ):
        assert workflow.inspect(env / "result") == result
    assert result["items"][2]["methods"][1]["result"]["decision"] == "abstained"
    assert result["items"][2]["methods"][1]["state"] == "SUCCEEDED"


@pytest.mark.parametrize(
    "scenario,state", [("invalid", "INVALID_RESPONSE"), ("timeout", "OPERATIONAL_ERROR")]
)
def test_expected_partial_failure_preserves_baseline(env, scenario, state):
    report = perform(env, (BASELINE, methods.Method("LLM_EXPERIMENTAL", "SIMULATED", scenario)))
    for item in report["items"]:
        first, second = item["methods"]
        assert first["result"] is not None
        assert second["result"] is None and second["state"] == state
        assert item["comparison"] == "NOT_COMPARABLE"
    assert workflow.inspect(env / "result") == report


@pytest.mark.parametrize(
    "mode,state", [("LIVE_BLOCKED", "BLOCKED_AUTHORIZATION"), ("NOT_EXECUTED", "NOT_EXECUTED")]
)
def test_passive_modes_no_transport(env, mode, state):
    with (
        patch.object(methods, "LlamaClassifier", side_effect=AssertionError("LLM")),
        patch.object(HttpTransport, "__init__", side_effect=AssertionError("network")),
    ):
        report = perform(env, (BASELINE, methods.Method("LLM_EXPERIMENTAL", mode)))
        for item in report["items"]:
            row = item["methods"][1]
            assert row["state"] == state
            assert row["result"] is None and row["duration_seconds"] is None
        assert workflow.inspect(env / "result") == report


def test_only_one_method_and_extra_irrelevant_case(env):
    inputs.admit(env / "four", include_extra=True)
    digest = plan.build(env / "four", env / "plan", (BASELINE,))
    report = workflow.run(env / "plan", env / "result", expected_plan_sha256=digest)
    assert report["documents"] == 4
    assert all(
        len(i["methods"]) == 1 and i["comparison"] == "NOT_COMPARABLE" for i in report["items"]
    )
    assert report["items"][3]["methods"][0]["result"]["label"] == "irrelevant"


def test_llm_only_no_baseline(env):
    with patch.object(
        RuleBaselineClassifier, "classify", side_effect=AssertionError("not selected")
    ):
        report = perform(env, (SIMULATED,))
    assert all(len(i["methods"]) == 1 for i in report["items"])


def test_fourth_case_not_added_to_gcp_allowlist(env):
    inputs.admit(env / "four", include_extra=True)
    digest = plan.build(env / "four", env / "plan", (BASELINE, SIMULATED))
    report = workflow.run(env / "plan", env / "result", expected_plan_sha256=digest)
    item = report["items"][3]
    assert item["methods"][0]["result"]["label"] == "irrelevant"
    assert item["methods"][1]["state"] == "BLOCKED_AUTHORIZATION"
    assert item["methods"][1]["error_code"] == "INPUT_NOT_AUTHORIZED"


def test_unexpected_failure_invalidates_batch_preserves_first_attempt(env):
    directory, digest = experiment(
        env, (BASELINE, methods.Method("LLM_EXPERIMENTAL", "SIMULATED", "unexpected"))
    )
    with pytest.raises(RuntimeError):
        workflow.run(directory, env / "result", expected_plan_sha256=digest)
    assert storage.unseal(env / "result" / "attempt-1-1.json")["state"] == "SUCCEEDED"
    assert storage.unseal(env / "result" / "invalid.json")["status"] == "INVALID_BATCH"
    assert not (env / "result" / "receipt.json").exists()
    with pytest.raises(ContractError, match="INVALID_BATCH"):
        workflow.inspect(env / "result")


@pytest.mark.parametrize("grant", [False, None])
@pytest.mark.parametrize("phase", ["plan", "run", "query"])
def test_rights_missing_or_revoked(env, grant, phase):
    if phase != "plan":
        directory, digest = experiment(env)
    if phase == "query":
        workflow.run(directory, env / "result", expected_plan_sha256=digest)
    path = env / "admission" / "rights.json"
    value = storage.read(path)
    value["items"][0][1]["may_display_internal"] = grant
    rewrite(path, value)
    with pytest.raises(ContractError):
        if phase == "plan":
            experiment(env)
        elif phase == "run":
            workflow.run(directory, env / "result", expected_plan_sha256=digest)
        else:
            workflow.inspect(env / "result")


@pytest.mark.parametrize(
    "mutation", ["text", "version", "timestamp", "input_hash", "duplicate", "rights_hash"]
)
def test_input_corruption_and_identity(env, mutation):
    path = env / "admission" / "inputs.json"
    value = storage.unseal(path)
    if mutation == "text":
        value["items"][0]["prepared"]["prepared_text"] += "tampered"
    if mutation == "version":
        value["items"][0]["raw"]["document_version"] = "2"
    if mutation == "timestamp":
        value["items"][0]["prepared"]["created_at"] = "2026-10-10T00:00:00+00:00"
    if mutation == "input_hash":
        value["items"][0]["prepared"]["input_sha256"] = "0" * 64
    if mutation == "duplicate":
        value["items"][1] = copy.deepcopy(value["items"][0])
    if mutation == "rights_hash":
        rights = storage.read(env / "admission" / "rights.json")
        rights["items"][0][0]["artifact_sha256"] = "0" * 64
        rewrite(env / "admission" / "rights.json", rights)
    reseal(path, value)
    with pytest.raises(ContractError):
        experiment(env)


def test_plan_immutable_external_hash_and_policy(env):
    directory, digest = experiment(env)
    path = directory / "plan.json"
    value = storage.unseal(path)
    value["experiment_id"] = "00000000-0000-4000-8000-000000000000"
    reseal(path, value)
    with pytest.raises(ContractError, match="EXPECTED_PLAN_HASH"):
        workflow.run(directory, env / "result", expected_plan_sha256=digest)
    assert not (env / "result").exists()
    value["policy"]["live_authorized"] = True
    reseal(path, value)
    with pytest.raises(ContractError, match="POLICY"):
        plan.reopen(directory)


def test_software_change_blocks_plan_and_query(env, monkeypatch):
    perform(env)
    old = storage.software()
    monkeypatch.setattr(plan, "software", lambda: {**old, "different.py": "0" * 64})
    with pytest.raises(ContractError, match="SOFTWARE"):
        plan.reopen(env / "plan")
    with pytest.raises(ContractError, match="SOFTWARE"):
        workflow.inspect(env / "result")


def test_revocation_during_run_invalidates(env, monkeypatch):
    directory, digest = experiment(env)
    original = workflow.execute

    def changed(document, method, previous):
        row = original(document, method, previous)
        rights = storage.read(env / "admission" / "rights.json")
        rights["items"][0][0]["may_store_internal"] = False
        rewrite(env / "admission" / "rights.json", rights)
        return row

    monkeypatch.setattr(workflow, "execute", changed)
    with pytest.raises(ContractError):
        workflow.run(directory, env / "result", expected_plan_sha256=digest)
    assert (env / "result" / "invalid.json").exists()
    assert (env / "result" / "attempt-1-1.json").exists()


def test_plan_change_during_run_invalidates(env, monkeypatch):
    directory, digest = experiment(env)
    original = workflow.execute

    def changed(*args):
        row = original(*args)
        value = storage.unseal(directory / "plan.json")
        value["experiment_id"] = "00000000-0000-4000-8000-000000000000"
        reseal(directory / "plan.json", value)
        return row

    monkeypatch.setattr(workflow, "execute", changed)
    with pytest.raises(ContractError):
        workflow.run(directory, env / "result", expected_plan_sha256=digest)
    assert (env / "result" / "invalid.json").exists()


def test_wrong_result_snapshot_invalidates_batch(env, monkeypatch):
    class Wrong:
        def classify(self, document):
            return RuleBaselineClassifier().classify(inputs.fixtures()[1][1])

    directory, digest = experiment(env)
    monkeypatch.setattr(workflow, "instantiate", lambda method: Wrong())
    with pytest.raises(ContractError):
        workflow.run(directory, env / "result", expected_plan_sha256=digest)
    assert not (env / "result" / "receipt.json").exists()


def test_wrong_method_identity_invalidates(env, monkeypatch):
    class Wrong:
        def classify(self, document):
            return replace(
                RuleBaselineClassifier().classify(document), classifier_version="different"
            )

    directory, digest = experiment(env)
    monkeypatch.setattr(workflow, "instantiate", lambda method: Wrong())
    with pytest.raises(ContractError):
        workflow.run(directory, env / "result", expected_plan_sha256=digest)


def test_noncontract_return_is_invalid_response(env, monkeypatch):
    class Wrong:
        def classify(self, document):
            return {"label": "irrelevant"}

    directory, digest = experiment(env, (BASELINE,))
    monkeypatch.setattr(workflow, "instantiate", lambda method: Wrong())
    report = workflow.run(directory, env / "result", expected_plan_sha256=digest)
    assert all(i["methods"][0]["state"] == "INVALID_RESPONSE" for i in report["items"])


@pytest.mark.parametrize("target", ["attempt", "receipt", "plan", "extra"])
def test_corrupted_bundle_blocked(env, target):
    perform(env)
    path = (
        env / "result" / "attempt-1-1.json"
        if target == "attempt"
        else env / "result" / "receipt.json"
        if target == "receipt"
        else env / "plan" / "plan.json"
        if target == "plan"
        else env / "result" / "unexpected.json"
    )
    path.write_text("{}")
    with pytest.raises(ContractError):
        workflow.inspect(env / "result")


@pytest.mark.parametrize(
    "key,value",
    [
        ("state", "OPERATIONAL_ERROR"),
        ("tokens", 0),
        ("started_at", "2020-01-01T00:00:00+00:00"),
        ("duration_seconds", -1),
        ("duration_seconds", True),
    ],
)
def test_semantic_row_checks_even_if_resealed(env, key, value):
    perform(env)
    path = env / "result" / "attempt-1-1.json"
    row = storage.unseal(path)
    row[key] = value
    reseal(path, row)
    receipt = storage.unseal(env / "result" / "receipt.json")
    receipt["attempt_files"] = storage.hashes(env / "result", tuple(receipt["attempt_files"]))
    reseal(env / "result" / "receipt.json", receipt)
    with pytest.raises(ContractError):
        workflow.inspect(env / "result")


def test_private_paths_symlinks_no_overwrite(env):
    with pytest.raises(ContractError):
        inputs.admit(env / "admission")
    with pytest.raises(ContractError):
        inputs.admit(env.parent / "public")
    with pytest.raises(ContractError):
        inputs.admit(env / ".." / "alias")
    (env / "alias").symlink_to(env / "admission", target_is_directory=True)
    with pytest.raises(ContractError):
        inputs.open_inputs(env / "alias")
    perform(env)
    for path in (env / "result").iterdir():
        assert path.stat().st_mode & 0o777 == 0o600
    assert (env / "result").stat().st_mode & 0o777 == 0o700
    with pytest.raises(ContractError):
        workflow.run(
            env / "plan",
            env / "result",
            expected_plan_sha256=fingerprint(storage.unseal(env / "plan" / "plan.json")),
        )


def test_replay_exact_input_logical_hash_preserves_timestamps(env):
    directory, digest = experiment(env)
    first = workflow.run(directory, env / "first", expected_plan_sha256=digest)
    second = workflow.run(directory, env / "second", expected_plan_sha256=digest)
    assert first["logical_sha256"] == second["logical_sha256"]
    assert (env / "first" / "receipt.json").read_bytes() != (
        env / "second" / "receipt.json"
    ).read_bytes()
    a = first["items"][0]["methods"][0]["result"]
    b = second["items"][0]["methods"][0]["result"]
    assert a["created_at"] != b["created_at"]
    assert a["prepared"] == b["prepared"] and a["result_sha256"] == b["result_sha256"]


class HistoricalFake(methods.SyntheticTransport):
    """Gera recibo de teste, jamais evidência de inferência real."""

    def request(self, method, path, payload=None):
        if path == "/health":
            return Reply({"status": "ok"}, 0.0, 0.0)
        if path == "/v1/models":
            return Reply({"data": [{"id": "gpt-oss-20b"}]}, 0.0, 0.0)
        return super().request(method, path, payload)


@pytest.fixture
def old_run(env):
    directory = env / "historical-fixture"
    gcp_run(HistoricalFake("standard"), Settings(), directory, gcp_plan(Settings()))
    return directory


def test_historical_reopen_provenance_no_new_inference(env, old_run):
    before = {p.name: p.read_bytes() for p in old_run.iterdir()}
    report = perform(
        env, (BASELINE, methods.Method("LLM_EXPERIMENTAL", "HISTORICAL_REPLAY")), origin=old_run
    )
    for i, item in enumerate(report["items"], 1):
        row = item["methods"][1]
        original = storage.read(old_run / f"attempt-{i}.json")
        assert row["result"] == original["result"]
        assert row["historical_attempt"] == original
        assert row["duration_seconds"] is None
        assert row["method"]["mode"] == "HISTORICAL_REPLAY"
    with (
        patch.object(Preprocessor, "prepare", side_effect=AssertionError("analysis")),
        patch.object(workflow, "execute", side_effect=AssertionError("analysis")),
        patch.object(LlamaClassifier, "classify", side_effect=AssertionError("analysis")),
    ):
        assert workflow.inspect(env / "result") == report
    assert before == {p.name: p.read_bytes() for p in old_run.iterdir()}


@pytest.mark.parametrize("target", ["plan", "report", "attempt-1"])
def test_historical_corruption_rejected(env, old_run, target):
    p = old_run / (target + ".json")
    value = storage.read(p)
    if target == "plan":
        value["software"] = {}
    elif target == "report":
        value["attempt_count"] = 2
    else:
        value["input"]["snapshot_sha256"] = "0" * 64
    rewrite(p, value)
    _, documents = inputs.open_inputs(env / "admission")
    with pytest.raises(ContractError):
        history.reopen(old_run, documents)


def test_historical_reference_not_matching_is_rejected(env, old_run):
    _, documents = inputs.open_inputs(env / "admission")
    with pytest.raises(ContractError):
        history.reopen(old_run, list(reversed(documents)))
    documents[0] = replace(documents[0], created_at=datetime.now(timezone.utc))
    with pytest.raises(ContractError):
        history.reopen(old_run, documents)


def test_synthetic_disagreement_and_prompt_injection_is_data(env):
    report = perform(env, (BASELINE, methods.Method("LLM_EXPERIMENTAL", "SIMULATED", "disagree")))
    assert report["items"][0]["comparison"] == "DISAGREE"
    assert report["items"][2]["methods"][1]["result"]["decision"] == "abstained"
    assert "scientific_evaluation" in report and "accuracy" not in report


def test_cli_logs_only_summary_no_individual_payload(env, monkeypatch, capsys):
    perform(env)
    monkeypatch.setattr(sys, "argv", ["s39_p", "inspect", str(env / "result")])
    assert main() == 0
    output = capsys.readouterr().out
    assert '"documents": 3' in output
    assert "Synthetic study" not in output and "s37-synthetic-1" not in output
    assert "example.invalid" not in output and "methods" not in output


def test_strict_json_duplicate_and_nonfinite(env):
    for text in ('{"x":1,"x":2}', '{"x":NaN}'):
        (env / "invalid.json").write_text(text)
        with pytest.raises(InferenceError):
            storage.read(env / "invalid.json")


def test_outputs_independent_of_inputs(env):
    with pytest.raises(ContractError, match="INDEPENDENT"):
        plan.build(env / "admission", env / "admission" / "nested", (BASELINE,))
    directory, digest = experiment(env)
    with pytest.raises(ContractError, match="INDEPENDENT"):
        workflow.run(directory, directory / "nested", expected_plan_sha256=digest)
    with pytest.raises(ContractError, match="INDEPENDENT"):
        workflow.run(directory, env / "admission" / "nested", expected_plan_sha256=digest)


def test_live_transport_never_constructed_by_runner(env):
    with patch.object(HttpTransport, "__init__", side_effect=AssertionError("live forbidden")):
        perform(env)


def test_missing_rights_file_prevents_any_execution(env):
    directory, digest = experiment(env)
    (env / "admission" / "rights.json").unlink()
    with patch.object(workflow, "execute", side_effect=AssertionError("must not execute")):
        with pytest.raises((ContractError, OSError)):
            workflow.run(directory, env / "result", expected_plan_sha256=digest)
    assert not (env / "result").exists()


@pytest.mark.parametrize("code", ["MODEL_IDENTITY_MISMATCH", "SECRET_PAYLOAD"])
def test_unknown_or_identity_failure_invalidates_sanitized(env, monkeypatch, code):
    class Broken:
        def classify(self, document):
            raise InferenceError(code)

    directory, digest = experiment(env)
    monkeypatch.setattr(workflow, "instantiate", lambda m: Broken())
    with pytest.raises(ContractError):
        workflow.run(directory, env / "result", expected_plan_sha256=digest)
    serialized = (env / "result" / "invalid.json").read_text()
    assert code not in serialized


def test_inference_error_not_abstention_and_abstention_not_negative(env):
    report = perform(env)
    row = report["items"][2]["methods"][1]
    assert row["result"]["label"] is None
    assert row["error_code"] is None
    assert row["result"]["decision"] == "abstained"
    assert row["result"]["evidence"] == []


def test_history_changed_after_binding_blocks_query(env, old_run):
    perform(
        env, (BASELINE, methods.Method("LLM_EXPERIMENTAL", "HISTORICAL_REPLAY")), origin=old_run
    )
    path = old_run / "attempt-1.json"
    path.write_text(path.read_text() + " ")
    with pytest.raises(ContractError, match="HISTORICAL_SOURCE_CHANGED"):
        workflow.inspect(env / "result")


def test_historical_nonfinite_or_inconsistent_usage(env, old_run):
    attempt = storage.read(old_run / "attempt-1.json")
    attempt["telemetry"]["usage"] = {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 99}
    attempt.pop("sha256")
    attempt["sha256"] = fingerprint(attempt)
    rewrite(old_run / "attempt-1.json", attempt)
    report = storage.read(old_run / "report.json")
    report["attempt_hashes"][0] = attempt["sha256"]
    report.pop("sha256")
    report["sha256"] = fingerprint(report)
    rewrite(old_run / "report.json", report)
    _, documents = inputs.open_inputs(env / "admission")
    with pytest.raises(ContractError, match="USAGE"):
        history.reopen(old_run, documents)


def test_cli_plan_run_and_private_export(env, monkeypatch, capsys):
    monkeypatch.setattr(
        sys, "argv", ["s39_p", "plan", str(env / "admission"), str(env / "cli-plan"), "--baseline"]
    )
    assert main() == 0
    digest = capsys.readouterr().out.strip()
    monkeypatch.setattr(
        sys,
        "argv",
        ["s39_p", "run", str(env / "cli-plan"), str(env / "cli-run"), "--plan-sha256", digest],
    )
    assert main() == 0
    capsys.readouterr()
    monkeypatch.setattr(
        sys,
        "argv",
        ["s39_p", "inspect", str(env / "cli-run"), "--private-json", str(env / "projection.json")],
    )
    assert main() == 0
    assert storage.unseal(env / "projection.json")["documents"] == 3
    assert (env / "projection.json").stat().st_mode & 0o777 == 0o600

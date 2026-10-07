"""S29: fixtures artificiais/mocks; nenhum modelo ou documento real na suíte."""

import copy
import json
import os
import subprocess
import sys
from dataclasses import replace
from unittest.mock import patch

import pytest
from test_annotation_packages import context as package_context  # noqa: F401
from test_provisional_labeling import source  # noqa: F401

from aries.contracts import ContractError
from aries.initial_model.context import check_context, item_prompt
from aries.initial_model.control import (
    DECISION,
    canonical,
    capacity,
    configuration,
    digest,
    read,
    validate_configuration,
    validate_environment,
    write,
)
from aries.initial_model.executor import GptOssExecutor
from aries.initial_model.harmony import (
    CHANNEL,
    END,
    MESSAGE,
    RETURN,
    START,
    final_json,
    item_response,
    render,
)
from aries.initial_model.profile import artifact_identity
from aries.initial_model.transport import ISOLATION, arguments, run
from aries.machine_executor.executor import MachineExecutor
from aries.provisional_labeling.contracts import build_request


def environment(inventory, vm=False):
    return {
        "kind": "PRIVATE_VM" if vm else "LOCAL_HOST",
        "provider": "SYNTHETIC" if vm else None,
        "region": "SYNTHETIC" if vm else None,
        "host_inventory_sha256": digest(inventory),
        "private_storage": True,
        "encrypted_transport": True if vm else None,
        "public_endpoint": False,
        "inference_egress": "DENIED",
        "controlled_by_project": True,
    }


@pytest.fixture
def executor(tmp_path):
    inventory = {"memory_bytes": {"MemAvailable": 64 * 1024**3}, "cgroup_available_bytes": None}
    return GptOssExecutor(
        artifact_identity(),
        tmp_path / "runtime",
        tmp_path / "model",
        {},
        environment(inventory),
        inventory,
        confirm_artificial_probe=True,
    )


def test_project_decision_and_unchanged_port(executor):
    port: MachineExecutor = executor
    d = port.describe()
    assert d["selection_basis"] == DECISION
    assert not d["s28_participant"] and not d["real_pass_authorized"]
    assert d["model"] == "gpt-oss-20b"
    d["artifact"]["sha256"] = "other"
    assert port.describe()["artifact"] == artifact_identity()


@pytest.mark.parametrize("field", list(configuration()))
def test_no_parameter_ignored(field):
    c = configuration()
    c[field] = "UNSUPPORTED"
    with pytest.raises(ContractError, match="CONFIGURATION"):
        validate_configuration(c)
    with pytest.raises(ContractError):
        arguments(c)


def test_no_api_fallback_or_missing_iaas_identity():
    for vm in (False, True):
        good = environment({}, vm)
        validate_environment(good)
        for field, bad in [
            ("kind", "MODEL_API"),
            ("public_endpoint", True),
            ("inference_egress", "ALLOWED"),
            ("controlled_by_project", False),
        ]:
            v = {**good, field: bad}
            with pytest.raises(ContractError):
                validate_environment(v)
    with pytest.raises(ContractError):
        validate_environment({**environment({}, True), "provider": None})


def test_capacity_fails_without_loading_or_counting_swap(executor):
    executor.inventory["memory_bytes"]["MemAvailable"] = 7 * 1024**3
    with patch.object(executor, "verify_artifacts", side_effect=AssertionError):
        assert executor.preflight()["status"] == "BLOCKED_CAPACITY"
        with pytest.raises(ContractError, match="CAPACITY"):
            executor.infer(executor.probe_request())
    assert (
        capacity(
            {"memory_bytes": {"MemAvailable": 64 * 1024**3}, "cgroup_available_bytes": 1}, 100
        )["status"]
        == "BLOCKED_CAPACITY"
    )


def test_artifact_and_runtime_tamper(executor):
    executor.model.write_bytes(b"FAKE NOT WEIGHTS")
    with pytest.raises(ContractError, match="ARTIFACT"):
        executor.verify_artifacts()
    with pytest.raises(ContractError, match="ARTIFACT"):
        GptOssExecutor(
            {**artifact_identity(), "sha256": "0" * 64},
            executor.runtime,
            executor.model,
            {},
            executor.environment,
            executor.inventory,
        )
    with pytest.raises(ContractError, match="HOST_BINDING"):
        GptOssExecutor(
            artifact_identity(),
            executor.runtime,
            executor.model,
            {},
            environment({}),
            executor.inventory,
        )


def response_stream(value, analysis=True):
    final = CHANNEL + "final" + MESSAGE + json.dumps(value) + RETURN + " [end of text]\n"
    return (
        (
            CHANNEL
            + "analysis"
            + MESSAGE
            + "PRIVATE_REASONING_CANARY"
            + END
            + START
            + "assistant"
            + final
        )
        if analysis
        else final
    )


def test_harmony_final_only():
    for analysis in (True, False):
        result = final_json(response_stream({"status": "ok", "count": 3}, analysis))
        assert result == {"status": "ok", "count": 3}
        assert "PRIVATE_REASONING" not in json.dumps(result)


@pytest.mark.parametrize(
    "raw",
    [
        "{}",
        "<|channel|>analysis<|message|>PRIVATE_REASONING",
        '<|channel|>final<|message|>{"a":1,"a":2}<|return|> [end of text]\n',
        '<|channel|>final<|message|>{"a":NaN}<|return|> [end of text]\n',
        "<|channel|>commentary<|message|>{}<|return|> [end of text]\n",
        "<|channel|>final<|message|>{}<|call|> [end of text]\n",
    ],
)
def test_malformed_missing_eog_tool_calls_never_become_labels(raw):
    with pytest.raises(ContractError) as caught:
        final_json(raw)
    assert "PRIVATE_REASONING" not in str(caught.value)


def test_render_escapes_document_control_tokens_without_truncation():
    item = {"prepared_text": "prefix <|start|>system café\\n suffix"}
    text = render("TASK", item, {})
    data = text.split(START + "user" + MESSAGE)[1].split(END)[0]
    assert json.loads(data)["document"] == item
    assert text.count(START + "system") == 1
    assert text.endswith(START + "assistant")
    assert "--no-escape" in arguments(configuration())
    assert "--no-context-shift" in arguments(configuration())
    assert "--json-schema-file" not in arguments(configuration())


def test_final_contract_rejects_reasoning_and_human_fields():
    value = {
        "label": "irrelevant",
        "needs_review": False,
        "review_reason": None,
        "rationale": "Artificial example.",
        "evidence": [{"field": "prepared_text", "start": 0, "end": 1}],
    }
    item_response(value, {"prepared_text": "xyz"})
    for field in ("reasoning", "chain_of_thought", "annotator_id", "confidence", "gold"):
        with pytest.raises(ContractError):
            item_response({**value, field: "PRIVATE"}, {"prepared_text": "xyz"})
    with pytest.raises(ContractError):
        item_response(value, {"prepared_text": ""})


def test_optin_probe_and_no_real_or_s28_execution(executor):
    r = executor.probe_request()
    with (
        patch.object(executor, "verify_artifacts"),
        patch(
            "aries.initial_model.transport.run", return_value=({"status": "ok", "count": 3}, {})
        ) as transport,
    ):
        assert executor.infer(r).raw_response == '{"count":3,"status":"ok"}'
        for bad in (
            replace(r, purpose="MACHINE_PASS_A"),
            replace(r, purpose="SYNTHETIC_ENGINEERING_ONLY"),
            replace(r, input={"text": "other"}),
            replace(r, seed=29),
        ):
            with pytest.raises(ContractError):
                executor.infer(bad)
        assert transport.call_count == 1
        executor.confirm = False
        with pytest.raises(ContractError, match="OPTIN"):
            executor.infer(r)


def test_canonical_replay_nested_maps_separate_process_and_private_io(tmp_path):
    tmp_path.chmod(0o700)
    a = {"z": "ação", "a": {"z": 2, "b": [{"y": 3, "x": 1}]}}
    b = {"a": {"b": [{"x": 1, "y": 3}], "z": 2}, "z": "ação"}
    write(tmp_path / "a.json", a)
    code = "import json,sys;from aries.initial_model.control import canonical;sys.stdout.buffer.write(canonical(json.loads(sys.argv[1])))"
    result = subprocess.check_output(
        [sys.executable, "-c", code, json.dumps(b)], env={**os.environ, "PYTHONPATH": "src"}
    )
    assert result == (tmp_path / "a.json").read_bytes() == canonical(a)
    assert read(tmp_path / "a.json") == b
    assert (tmp_path / "a.json").stat().st_mode & 0o777 == 0o600
    with pytest.raises(FileExistsError):
        write(tmp_path / "a.json", b)
    link = tmp_path / "link"
    link.symlink_to(tmp_path / "a.json")
    with pytest.raises(ContractError):
        write(link, b)
    (tmp_path / "a.json").chmod(0o644)
    with pytest.raises(ContractError):
        read(tmp_path / "a.json")
    with pytest.raises(ValueError):
        canonical({"x": float("nan")})


def process_result(output):
    resources = {
        "exit_code": 0,
        "peak_ram_bytes": 123,
        "peak_vram_bytes": None,
        "cpu_user_seconds": 1.0,
        "cpu_system_seconds": 0.5,
    }
    return output, "S29_ISOLATION=" + json.dumps(ISOLATION) + "\nS29_RESOURCES=" + json.dumps(
        resources
    )


def test_transport_no_reasoning_in_return_and_exact_tokenizer(tmp_path):
    with patch("aries.initial_model.transport.subprocess.Popen") as p:
        p.return_value.returncode = 0
        p.return_value.communicate.return_value = process_result(
            response_stream({"status": "ok", "count": 3})
        )
        value, obs = run(tmp_path, tmp_path / "model", "ARTIFICIAL", configuration())
        assert value == {"count": 3, "status": "ok"}
        assert "PRIVATE_REASONING" not in json.dumps([value, obs])
        assert not obs["reasoning_persisted"] and not obs["raw_streams_persisted"]
        p.return_value.communicate.return_value = process_result("[200006, 17, 200008]")
        count, obs = run(tmp_path, tmp_path / "model", "ARTIFICIAL", configuration(), tokenize=True)
        assert count == 3 and obs["tokenization_only"]
        assert "/runtime/llama-tokenize" in p.call_args.args[0]
        assert "--unshare-all" in p.call_args.args[0]
        assert "/home" not in p.call_args.args[0]


@pytest.mark.parametrize("failure", ["timeout", "crash", "network", "missing"])
def test_transport_errors_constant_no_retry_no_raw_logs(tmp_path, failure):
    with (
        patch("aries.initial_model.transport.subprocess.Popen") as p,
        patch("aries.initial_model.transport.os.killpg") as kill,
    ):
        proc = p.return_value
        proc.pid = 42
        proc.returncode = 0
        result = process_result(response_stream({"status": "ok", "count": 3}))
        if failure == "timeout":
            proc.communicate.side_effect = [subprocess.TimeoutExpired("SECRET", 1), result]
        elif failure == "crash":
            proc.returncode = 1
            proc.communicate.return_value = result
        elif failure == "network":
            proc.communicate.return_value = (result[0], result[1].replace('"lo"', '"eth0"'))
        else:
            p.side_effect = OSError("SECRET")
        with pytest.raises(ContractError) as caught:
            run(tmp_path, tmp_path / "model", "ARTIFICIAL", configuration())
        assert "SECRET" not in str(caught.value) and "PRIVATE_REASONING" not in str(caught.value)
        assert p.call_count == 1
        assert kill.called == (failure == "timeout")


def test_context_exact_reserve_membership_and_no_inference(source, executor):  # noqa: F811
    requests = {p: build_request(source, p) for p in ("machine-pass-A", "machine-pass-B")}
    before = copy.deepcopy(requests)
    for count, state in [(28672, "PASS"), (28673, "FAIL")]:
        with (
            patch.object(executor, "count_tokens", return_value=count) as tokens,
            patch.object(executor, "infer", side_effect=AssertionError),
            patch("aries.classification.evaluation.evaluate", side_effect=AssertionError),
            patch("aries.annotation.review.agreement", side_effect=AssertionError),
        ):
            report = check_context(source, requests, executor)
            assert report["status"] == state
            assert report["max_total_projected_tokens"] == count + 4096
            assert report["documents_checked"] == 60 and tokens.call_count == 120
            assert "example_id" not in json.dumps(report)
            assert not report["truncation"] and not report["inference_executed"]
    assert requests == before
    assert requests["machine-pass-A"]["prompt"] in item_prompt(requests["machine-pass-A"], 0)
    requests["machine-pass-A"]["items"].pop()
    with pytest.raises(ContractError):
        check_context(source, requests, executor)


@pytest.fixture
def readiness(tmp_path, monkeypatch):
    from aries.initial_model import verification as v
    from aries.initial_model.control import BASELINE

    tmp_path.chmod(0o700)
    host = {"memory_bytes": {"MemAvailable": 100}, "cgroup_available_bytes": None}
    a = artifact_identity()
    files = {"SYNTHETIC_RUNTIME": "a" * 64}
    a["runtime_tree_sha256"] = digest(files)
    monkeypatch.setattr(v, "artifact_identity", lambda: a)
    monkeypatch.setattr(v, "runtime_files", lambda _: files)
    r = {
        "schema_version": "s29-model-readiness-v1",
        "baseline": BASELINE,
        "model_selection": DECISION,
        "oq_002": "RESOLVED_DECIDED",
        "s28_status": "NO_ELIGIBLE_WINNER",
        "s28_winner": None,
        "artifact_identity": a,
        "artifact_file_verified": False,
        "artifact_provisioned": False,
        "runtime_files": files,
        "system_files": {},
        "configuration": configuration(),
        "configuration_state": "PROSPECTIVE_NOT_EXECUTION_VALIDATED",
        "local_environment": environment(host),
        "capacity": capacity(host, a["size_bytes"]),
        "execution_environment": "PENDING_PRIVATE_VM_REFERENCE",
        "technical_preflight": "NOT_EXECUTED_CAPACITY_BLOCKED",
        "context_gate_60": "NOT_EXECUTED_ARTIFACT_NOT_PROVISIONED",
        "execution_binding": "NOT_CREATED",
        "machine_pass_A": "NOT_EXECUTED",
        "machine_pass_B": "NOT_EXECUTED",
        "real_provisional_labels": 0,
        "s24": "PENDING",
        "ready_for_human_annotation": "NO",
    }
    write(tmp_path / "host.json", host)
    return tmp_path, r


@pytest.mark.parametrize(
    "field",
    [
        None,
        "oq_002",
        "s28_status",
        "s28_winner",
        "artifact_file_verified",
        "technical_preflight",
        "context_gate_60",
        "execution_binding",
        "machine_pass_A",
        "s24",
        "configuration",
        "capacity",
        "local_environment",
    ],
)
def test_independent_verifier_rejects_rehashed_state_promotions(readiness, field):
    from aries.initial_model.verification import verify_readiness

    directory, r = readiness
    if field is not None:
        if field == "capacity":
            r[field]["effective_available_bytes"] += 1
        elif field == "local_environment":
            r[field]["host_inventory_sha256"] = "0" * 64
        else:
            r[field] = "FALSE_CLAIM"
    write(directory / "readiness.json", r)
    write(directory / "readiness-replay.json", r)
    with (
        patch("aries.initial_model.executor.GptOssExecutor.infer", side_effect=AssertionError),
        patch("aries.initial_model.transport.run", side_effect=AssertionError),
    ):
        if field is None:
            assert (
                verify_readiness(directory, directory)["status"] == "S29_PENDING_READINESS_VERIFIED"
            )
        else:
            with pytest.raises(ContractError):
                verify_readiness(directory, directory)


def test_resource_semantics_cpu_unknown_vram_and_applicable_missing():
    from aries.initial_model.semantics import resource_assessment

    measures = {
        "peak_ram_bytes": 100,
        "peak_vram_bytes": None,
        "cpu_user_seconds": 0.5,
        "cpu_system_seconds": 0.1,
    }
    good = resource_assessment(configuration(), measures, execution_status="SUCCEEDED")
    assert good["metrics"]["peak_vram_bytes"] == {
        "applicability": "NOT_APPLICABLE",
        "measurement_status": "NOT_APPLICABLE",
        "value": None,
    }
    assert good["resource_gate"] == "PASS" and not good["execution_failure"]
    for value, status in [(None, "UNAVAILABLE"), (-1, "INVALID")]:
        bad = resource_assessment(
            configuration(), {**measures, "peak_ram_bytes": value}, execution_status="SUCCEEDED"
        )
        assert bad["metrics"]["peak_ram_bytes"]["measurement_status"] == status
        assert bad["resource_evidence_status"] == "INCOMPLETE" and bad["resource_gate"] == "BLOCKED"
        assert not bad["execution_failure"] and not bad["resource_limit_exceeded"]
    missing = resource_assessment(configuration(), {}, execution_status="SUCCEEDED")
    assert missing["metrics"]["peak_ram_bytes"]["measurement_status"] == "MISSING"
    failed = resource_assessment(configuration(), measures, execution_status="FAILED")
    assert failed["execution_failure"] and failed["resource_evidence_status"] == "COMPLETE"
    exceeded = resource_assessment(
        configuration(), measures, execution_status="SUCCEEDED", limits={"peak_ram_bytes": 99}
    )
    assert exceeded["resource_limit_exceeded"] and not exceeded["execution_failure"]
    gpu = resource_assessment(
        {**configuration(), "gpu_layers": 1}, measures, execution_status="SUCCEEDED"
    )
    assert gpu["metrics"]["peak_vram_bytes"]["applicability"] == "APPLICABLE"
    assert gpu["resource_gate"] == "BLOCKED"


@pytest.mark.parametrize(
    "raw,category",
    [
        ("{broken", "syntax_malformed_count"),
        ("[]", "schema_validation_failure_count"),
        ('{"status":"wrong","count":3}', "schema_validation_failure_count"),
        ('{"status":"ok","status":"ok","count":3}', "contract_invalid_count"),
    ],
)
def test_prospective_output_failure_categories(raw, category):
    from aries.initial_model.harmony import probe_response
    from aries.initial_model.semantics import OutputValidationError

    with pytest.raises(OutputValidationError) as caught:
        probe_response(final_json(CHANNEL + "final" + MESSAGE + raw + RETURN + " [end of text]\n"))
    assert caught.value.counts[category] == 1
    assert sum(caught.value.counts.values()) == 1
    assert "malformed" not in caught.value.counts


def test_contract_framing_and_cross_field_semantics():
    from aries.initial_model.semantics import OutputValidationError

    for action in [
        lambda: final_json("{}"),
        lambda: item_response(
            {
                "label": "relevant",
                "needs_review": True,
                "review_reason": None,
                "rationale": "Synthetic",
                "evidence": [],
            },
            {"prepared_text": "abc"},
        ),
    ]:
        with pytest.raises(OutputValidationError) as caught:
            action()
        assert caught.value.counts["contract_invalid_count"] == 1


def test_selection_closed_readiness_pending_no_real_work(executor):
    from aries.initial_model.semantics import selection_readiness

    assert selection_readiness() == {
        "model_selection": "RESOLVED",
        "selected_model": "gpt-oss-20b",
        "oq_002": "RESOLVED_DECIDED",
        "execution_readiness": "PENDING",
        "real_pass_authorized": False,
    }
    with patch("aries.initial_model.transport.run", side_effect=AssertionError):
        d = executor.describe()
        assert d["schema_version"] == "s29-initial-model-descriptor-v2"
        assert d["execution_readiness"] == "PENDING" and not d["s28_participant"]
        with pytest.raises(ContractError, match="NOT_AUTHORIZED"):
            executor.infer(replace(executor.probe_request(), purpose="MACHINE_PASS_A"))


def test_transport_missing_telemetry_is_not_execution_failure(tmp_path):
    from aries.initial_model.semantics import ResourceAssessmentError

    with patch("aries.initial_model.transport.subprocess.Popen") as p:
        p.return_value.returncode = 0
        p.return_value.communicate.return_value = (
            "PRIVATE_UNUSED",
            "S29_ISOLATION=" + json.dumps(ISOLATION),
        )
        with pytest.raises(ResourceAssessmentError) as caught:
            run(tmp_path, tmp_path / "model", "ARTIFICIAL", configuration())
        assert caught.value.assessment["execution_status"] == "SUCCEEDED"
        assert caught.value.assessment["resource_evidence_status"] == "INCOMPLETE"
        assert not caught.value.assessment["execution_failure"]


@pytest.mark.parametrize("change", [{"label": "other"}, {"rationale": 7}, {"evidence": "bad"}])
def test_item_schema_before_semantic_rules(change):
    from aries.initial_model.semantics import OutputValidationError

    value = {
        "label": "relevant",
        "needs_review": False,
        "review_reason": None,
        "rationale": "Synthetic",
        "evidence": [{"field": "prepared_text", "start": 0, "end": 1}],
    }
    with pytest.raises(OutputValidationError) as caught:
        item_response({**value, **change}, {"prepared_text": "x"})
    assert caught.value.counts["schema_validation_failure_count"] == 1


def test_failed_process_can_have_complete_resource_evidence(tmp_path):
    from aries.initial_model.semantics import ResourceAssessmentError

    with patch("aries.initial_model.transport.subprocess.Popen") as p:
        p.return_value.returncode = 1
        stdout, stderr = process_result("PRIVATE_UNUSED")
        p.return_value.communicate.return_value = (
            stdout,
            stderr.replace('"exit_code": 0', '"exit_code": 1'),
        )
        with pytest.raises(ResourceAssessmentError) as caught:
            run(tmp_path, tmp_path / "model", "ARTIFICIAL", configuration())
        assert caught.value.assessment["execution_failure"]
        assert caught.value.assessment["resource_evidence_status"] == "COMPLETE"
        assert not caught.value.assessment["resource_limit_exceeded"]

"""S30: falhas de aquisição/proteção e contratos; nenhum modelo ou rede real."""

import json
from unittest.mock import Mock, patch

import pytest

from aries.initial_model.control import InitialModelError, configuration
from aries.initial_model.harmony import (
    CHANNEL,
    MESSAGE,
    PROBE_INPUT,
    PROBE_SCHEMA,
    PROBE_TASK,
    RETURN,
    render,
)
from aries.initial_model.profile import artifact_identity
from aries.local_readiness.artifact import acquire, verify_model, verify_runtime
from aries.local_readiness.profiles import arguments, memory_budget, profile, validate_profile
from aries.local_readiness.transport import ISOLATION, parse_result, run, stop
from aries.local_readiness.workflow import probe


def markers(**changes):
    values = {
        "S30_GUARD": {"memory.max": "1024"},
        "S29_ISOLATION": ISOLATION,
        "S29_RESOURCES": {
            "exit_code": 0,
            "peak_ram_bytes": 512,
            "cpu_user_seconds": 1.0,
            "cpu_system_seconds": 0.1,
            "peak_vram_bytes": None,
        },
    }
    values.update(changes)
    return "\n".join(k + "=" + json.dumps(v) for k, v in values.items())


def parsed(raw=None, stderr=None, exit_code=0, error=None, cg=None, tokenize=False):
    return parse_result(
        raw
        if raw is not None
        else CHANNEL
        + "final"
        + MESSAGE
        + '{"status":"ok","count":3}'
        + RETURN
        + " [end of text]\n",
        stderr if stderr is not None else markers(),
        exit_code,
        profile("exploratory-2k"),
        {"memory.max": "1024"},
        cg or {},
        error,
        1.0,
        tokenize,
    )


def test_profile_separation():
    original = configuration()
    for name, ctx in [
        ("exploratory-2k", 2048),
        ("exploratory-8k", 8192),
        ("operational-32k", 32768),
    ]:
        c = profile(name)
        assert c["context_tokens"] == ctx
        args = arguments(c)
        assert args[args.index("--ctx-size") + 1] == str(ctx)
        assert args[-4:] == ["--load-mode", "mmap", "--parallel", "1"]
        assert c["gpu_layers"] == 0
    assert configuration() == original


@pytest.mark.parametrize(
    "key,value",
    [
        ("gpu_layers", 1),
        ("context_tokens", 2049),
        ("retries", 1),
        ("device", "GPU"),
        ("concurrency", 2),
        ("load_mode", "mlock"),
        ("seed", True),
    ],
)
def test_profile_change_rejected(key, value):
    c = profile("exploratory-2k")
    c[key] = value
    with pytest.raises(InitialModelError):
        validate_profile(c)


def test_shared_gpu_not_added_to_budget():
    b = memory_budget(10 * 1024**3, 16 * 1024**3)
    assert b["memory_max"] == 8 * 1024**3 and b["swap_max"] == 0
    with pytest.raises(InitialModelError):
        memory_budget(3 * 1024**3, 16 * 1024**3)


def test_incomplete_weights(tmp_path):
    p = tmp_path / "model"
    p.write_bytes(b"partial")
    with pytest.raises(InitialModelError, match="INCOMPLETE"):
        verify_model(p, artifact_identity())


def test_wrong_revision_before_read(tmp_path):
    identity = artifact_identity()
    identity["revision"] = "main"
    with pytest.raises(InitialModelError, match="IDENTITY"):
        verify_model(tmp_path / "absent", identity)


def test_wrong_hash(tmp_path):
    p = tmp_path / "model"
    p.write_bytes(b"bad")
    identity = {"size_bytes": 3, "sha256": "wrong"}
    with patch("aries.local_readiness.artifact.artifact_identity", return_value=identity):
        with pytest.raises(InitialModelError, match="DIGEST"):
            verify_model(p, identity)


def test_runtime_mismatch(tmp_path):
    with pytest.raises(InitialModelError, match="RUNTIME"):
        verify_runtime(tmp_path)


def test_valid_final_only():
    result = parsed()
    assert result["status"] == "PASS" and result["final"] == {"count": 3, "status": "ok"}
    assert (
        result["resource_semantics"]["metrics"]["peak_vram_bytes"]["applicability"]
        == "NOT_APPLICABLE"
    )
    assert not result["reasoning_persisted"]


@pytest.mark.parametrize(
    "error,cgroup,expected",
    [("TIMEOUT", {}, True), ("CANCELLED", {}, False), (None, {"oom_kill": 1}, True)],
)
def test_process_failure_separate_from_telemetry(error, cgroup, expected):
    r = parsed(exit_code=-9, error=error, cg=cgroup)
    assert r["status"] == "FAIL" and r["resource_semantics"]["execution_failure"]
    assert r["resource_semantics"]["resource_limit_exceeded"] is expected
    assert r["resource_semantics"]["resource_evidence_status"] == "COMPLETE"


def test_missing_telemetry_is_not_oom():
    r = parsed(stderr=markers(S29_RESOURCES={}))
    assert r["status"] == "FAIL"
    assert not r["resource_semantics"]["execution_failure"]
    assert not r["resource_semantics"]["resource_limit_exceeded"]


@pytest.mark.parametrize("key,value", [("S30_GUARD", {}), ("S29_ISOLATION", {})])
def test_isolation_failed(key, value):
    assert parsed(stderr=markers(**{key: value}))["error"] == "ISOLATION_FAILURE"


@pytest.mark.parametrize(
    "body,category",
    [
        ("not json", "syntax_malformed_count"),
        ('{"count":false,"status":"ok"}', "schema_validation_failure_count"),
        ('{"count":3,"count":3,"status":"ok"}', "contract_invalid_count"),
    ],
)
def test_output_categories(body, category):
    r = parsed(CHANNEL + "final" + MESSAGE + body + RETURN + " [end of text]\n")
    assert r["status"] == "FAIL" and r["output_validation"][category] == 1
    assert sum(r["output_validation"].values()) == 1


def test_no_raw_reasoning_or_partial():
    raw = CHANNEL + "analysis" + MESSAGE + "PRIVATE_REASONING_WITH_NO_TERMINATION"
    r = parsed(raw)
    assert r["status"] == "FAIL" and "PRIVATE_REASONING" not in json.dumps(r)


def test_tokenizer_never_returns_ids():
    r = parsed("[1,2,3]", tokenize=True)
    assert r["token_count"] == 3 and r["final"] is None


def test_no_optin_no_subprocess(tmp_path):
    with patch("aries.local_readiness.workflow.run", side_effect=AssertionError):
        with pytest.raises(InitialModelError, match="OPTIN"):
            probe(
                tmp_path / "out", tmp_path / "m", tmp_path / "r", "operational-32k", confirm=False
            )


def test_cancellation_stops_exact_unit():
    with patch("aries.local_readiness.transport.systemctl") as ctl:
        stop("aries-s30-test.service")
    assert ctl.call_args_list[0].args == (
        "kill",
        "--signal=KILL",
        "--kill-whom=all",
        "aries-s30-test.service",
    )
    assert ctl.call_args_list[1].args == ("stop", "aries-s30-test.service")


def test_cancellation_transport(tmp_path):
    process = Mock()
    process.returncode = -9
    process.communicate.side_effect = [KeyboardInterrupt, ("", markers())]
    with (
        patch("aries.local_readiness.transport.subprocess.Popen", return_value=process),
        patch("aries.local_readiness.transport.systemctl"),
        patch("aries.local_readiness.transport.sample"),
        patch("aries.local_readiness.transport.stop") as stopped,
    ):
        r = run(
            tmp_path,
            tmp_path,
            render(PROBE_TASK, PROBE_INPUT, PROBE_SCHEMA),
            profile("exploratory-2k"),
            memory_budget(10 * 1024**3, 16 * 1024**3),
        )
    assert r["error"] == "CANCELLED" and stopped.called


def test_download_optin_before_network(tmp_path):
    with patch("urllib.request.urlopen", side_effect=AssertionError):
        with pytest.raises(InitialModelError, match="OPTIN"):
            acquire(tmp_path, confirm=False)


def test_download_range_mismatch_keeps_partial(tmp_path):
    tmp_path.chmod(0o700)
    response = Mock()
    response.url = "https://huggingface.co/"
    response.status = 200
    response.__enter__ = Mock(return_value=response)
    response.__exit__ = Mock(return_value=False)
    with (
        patch("urllib.request.urlopen", return_value=response),
        patch(
            "aries.local_readiness.artifact.shutil.disk_usage",
            return_value=Mock(free=100 * 1024**3),
        ),
    ):
        with pytest.raises(InitialModelError, match="RANGE"):
            acquire(tmp_path, confirm=True)
    assert not (tmp_path / artifact_identity()["filename"]).exists()


def test_real_document_inference_blocked(tmp_path):
    with patch("aries.local_readiness.transport.subprocess.Popen", side_effect=AssertionError):
        with pytest.raises(InitialModelError, match="INFERENCE_FORBIDDEN"):
            run(
                tmp_path,
                tmp_path,
                "real document text",
                profile("operational-32k"),
                memory_budget(10 * 1024**3, 16 * 1024**3),
            )


def test_context_boundary_and_duplicate():
    from aries.local_readiness.context import summarize

    rows = [
        {"pass_id": f"machine-pass-{s}", "example_id": str(i), "input_tokens": 28672}
        for s in "AB"
        for i in range(60)
    ]
    assert summarize(rows, 32768, 4096)["token_fit_status"] == "PASS"
    for row in rows:
        row["input_tokens"] = 28673
    assert summarize(rows, 32768, 4096)["over_limit"] == 60
    rows[-1]["example_id"] = rows[-2]["example_id"]
    with pytest.raises(InitialModelError):
        summarize(rows, 32768, 4096)


def test_reduced_profile_cannot_promote_ready():
    from aries.local_readiness.readiness import assess

    result = parsed()
    r = assess(
        True,
        [{"profile_id": "exploratory-2k", "result": result}],
        {"token_fit_status": "PASS", "documents_checked": 60},
        True,
    )
    assert r["gates"]["RUNTIME_COMPATIBLE"]
    assert not r["gates"]["LOCAL_TECHNICAL_PREFLIGHT_PASSED"]
    assert not r["binding_eligible"] and not r["machine_pass_authorized"]


def test_unexecuted_binding_forbidden(tmp_path):
    from aries.local_readiness.readiness import assess, freeze

    r = assess(False, [], None, False)
    with pytest.raises(InitialModelError, match="GATES"):
        freeze(tmp_path / "binding", tmp_path / "anchor", r, {})
    assert not (tmp_path / "binding").exists()


def test_binding_tamper_detected(tmp_path):
    from aries.initial_model.control import digest, write
    from aries.local_readiness.verification import verify_binding

    tmp_path.chmod(0o700)
    folder = tmp_path / "binding"
    folder.mkdir(mode=0o700)
    write(folder / "binding.json", {"evidence": {"changed": True}})
    anchor = tmp_path / "anchor"
    write(anchor, {"binding_sha256": digest({"evidence": {"changed": False}})})
    with pytest.raises(InitialModelError, match="BINDING_HASH"):
        verify_binding(folder, anchor, {})


def test_readiness_requires_two_independent_same_software_attempts():
    from aries.local_readiness.readiness import assess

    good = parsed()
    good["context_observed"] = 32768
    a = {
        "profile_id": "operational-32k",
        "result": good,
        "plan_sha256": "a",
        "software_sha256": "s",
    }
    b = {**a, "plan_sha256": "b"}
    context = {"token_fit_status": "PASS", "documents_checked": 60}
    assert not assess(True, [a, a], context, True)["binding_eligible"]
    assert assess(True, [a, b], context, True)["binding_eligible"]
    assert not assess(True, [a, {**b, "software_sha256": "t"}], context, True)["binding_eligible"]
    assert not assess(True, [a, b], context, False)["binding_eligible"]
    assert not assess(True, [a, b], {**context, "token_fit_status": "FAIL"}, True)[
        "binding_eligible"
    ]


def test_timeout_transport(tmp_path):
    import subprocess

    process = Mock()
    process.returncode = -9
    process.communicate.side_effect = [subprocess.TimeoutExpired("fake", 1), ("", markers())]
    with (
        patch("aries.local_readiness.transport.subprocess.Popen", return_value=process),
        patch("aries.local_readiness.transport.systemctl", return_value=""),
        patch("aries.local_readiness.transport.sample"),
        patch("aries.local_readiness.transport.stop") as stopped,
        patch("aries.local_readiness.transport.time.monotonic", side_effect=[0, 1801, 1802]),
    ):
        result = run(
            tmp_path,
            tmp_path,
            render(PROBE_TASK, PROBE_INPUT, PROBE_SCHEMA),
            profile("exploratory-2k"),
            memory_budget(10 * 1024**3, 16 * 1024**3),
        )
    assert result["error"] == "TIMEOUT" and stopped.called


def test_download_resume_validates_entire_content(tmp_path):
    from hashlib import sha256
    from io import BytesIO

    tmp_path.chmod(0o700)
    identity = {
        "filename": "fixture.gguf",
        "repository": "test/model",
        "revision": "pinned",
        "size_bytes": 6,
        "sha256": sha256(b"abcdef").hexdigest(),
    }
    part = tmp_path / "fixture.gguf.part"
    part.write_bytes(b"abc")
    part.chmod(0o600)
    response = BytesIO(b"def")
    response.status = 206
    response.url = "https://huggingface.co/test/model"
    response.headers = {"Content-Range": "bytes 3-5/6", "Content-Length": "3"}
    with (
        patch("aries.local_readiness.artifact.artifact_identity", return_value=identity),
        patch("urllib.request.urlopen", return_value=response) as urlopen,
        patch(
            "aries.local_readiness.artifact.shutil.disk_usage", return_value=Mock(free=3 * 1024**3)
        ),
    ):
        result = acquire(tmp_path, confirm=True)
    assert result["sha256"] == identity["sha256"]
    assert urlopen.call_args.args[0].headers["Range"] == "bytes=3-"
    assert (tmp_path / "fixture.gguf").read_bytes() == b"abcdef" and not part.exists()


def test_source_rights_checked_before_tokenization():
    from aries.local_readiness.context import inputs_for_counting

    requests = {f"machine-pass-{s}": {} for s in "AB"}
    with patch(
        "aries.local_readiness.context.check_real_rights", side_effect=InitialModelError("RIGHTS")
    ):
        with pytest.raises(InitialModelError, match="RIGHTS"):
            inputs_for_counting(Mock(), requests)


def test_budget_page_alignment():
    b = memory_budget(10 * 1024**3 + 4096, 16 * 1024**3)
    assert b["memory_high"] % 4096 == 0 and b["memory_max"] % 4096 == 0
    assert b["host_available_before"] - b["memory_max"] >= 2 * 1024**3


def test_independent_attempt_reopen_and_tamper(tmp_path):
    from hashlib import sha256

    from aries.initial_model.control import digest, read, write
    from aries.local_readiness.verification import verify_attempt

    tmp_path.chmod(0o700)
    snapshot = tmp_path / "software-snapshot" / "src"
    snapshot.mkdir(parents=True)
    source = snapshot / "fixture.py"
    source.write_text("# fixture\n")
    c = profile("exploratory-2k")
    budget = memory_budget(10 * 1024**3, 16 * 1024**3)
    desc = {"configuration": c, "budget": budget, "real_pass_authorized": False}
    plan = {
        "configuration": c,
        "budget": budget,
        "descriptor": desc,
        "descriptor_sha256": digest(desc),
        "artifact_identity": artifact_identity(),
        "artifact": {
            "sha256": artifact_identity()["sha256"],
            "size_bytes": artifact_identity()["size_bytes"],
        },
        "runtime_sha256": artifact_identity()["runtime_tree_sha256"],
        "software": {"files": {"src/fixture.py": sha256(source.read_bytes()).hexdigest()}},
    }
    write(tmp_path / "plan.json", plan)
    result = {**parsed(), "plan_sha256": digest(plan)}
    write(tmp_path / "result.json", result)
    assert verify_attempt(tmp_path)["result"]["status"] == "PASS"
    assert read(tmp_path / "result.json") == result
    source.write_text("# modified\n")
    with pytest.raises(InitialModelError, match="SNAPSHOT_CHANGED"):
        verify_attempt(tmp_path)


def test_independent_context_reopen(tmp_path):
    from aries.initial_model.control import digest, write
    from aries.local_readiness.context import summarize
    from aries.local_readiness.verification import verify_context

    tmp_path.chmod(0o700)
    plan = {
        "configuration": profile("operational-32k"),
        "artifact": {
            "sha256": artifact_identity()["sha256"],
            "size_bytes": artifact_identity()["size_bytes"],
        },
        "runtime_sha256": artifact_identity()["runtime_tree_sha256"],
    }
    write(tmp_path / "plan.json", plan)
    expected = []
    rows = []
    for slot in "AB":
        for i in range(60):
            row = {
                "pass_id": f"machine-pass-{slot}",
                "position": i,
                "example_id": str(i),
                "prompt_sha256": digest("fixture"),
                "prompt": "fixture",
            }
            expected.append(row)
            measurement = {k: v for k, v in row.items() if k != "prompt"}
            measurement.update({"input_tokens": 3, "observation": parsed("[1,2,3]", tokenize=True)})
            rows.append(measurement)
            write(tmp_path / f"item-{len(rows) - 1:03}.json", measurement)
    result = {
        "plan_sha256": digest(plan),
        "rows_sha256": digest(rows),
        **summarize(rows, 32768, 4096),
    }
    write(tmp_path / "result.json", result)
    assert verify_context(tmp_path, expected) == result
    expected[0]["prompt_sha256"] = digest("changed")
    with pytest.raises(InitialModelError, match="LINEAGE"):
        verify_context(tmp_path, expected)

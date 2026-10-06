"""Concrete-plan verifier under synthetic files only; no runtime is launched."""

import copy
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from unittest.mock import patch

import pytest
from test_machine_executor import candidate, disk_spec, rehash

from aries.annotation.response_io import write_bundle
from aries.annotation.workflow import write_artifact
from aries.candidate_provisioning.local import (
    PROBE_INPUT,
    PROBE_PROMPT,
    PROBE_SCHEMA,
    RUNNER,
    file_digest,
)
from aries.candidate_provisioning.method import procedure
from aries.candidate_provisioning.plan import create_concrete_plan
from aries.candidate_provisioning.profile import configuration
from aries.candidate_provisioning.verification import inspect_concrete_plan, verify_concrete_plan
from aries.contracts import ContractError
from aries.historical_cli import software_snapshot
from aries.preprocessing.contracts import fingerprint


@pytest.fixture
def concrete(tmp_path, monkeypatch):
    monkeypatch.setattr("aries.candidate_provisioning.verification.ROOT", tmp_path)
    real_digest = file_digest
    monkeypatch.setattr(
        "aries.candidate_provisioning.verification.file_digest",
        lambda p: "f" * 64 if str(p).startswith("/usr/") else real_digest(p),
    )
    directory = tmp_path / "data"
    directory.mkdir(mode=0o700)
    files = {}

    def save(name, value):
        rel = "data/" + name + ".json"
        write_artifact(tmp_path / rel, value)
        files[rel] = real_digest(tmp_path / rel)
        return rel

    now = datetime.now(timezone.utc) - timedelta(seconds=10)
    runtime = directory / "runtime"
    runtime.mkdir(mode=0o700)
    (runtime / "fake").write_bytes(b"SYNTHETIC RUNTIME")
    runtime_map = {"fake": real_digest(runtime / "fake")}
    model = directory / "weights"
    model.write_bytes(b"SYNTHETIC WEIGHTS")
    model.chmod(0o600)
    files["data/weights"] = real_digest(model)
    c = candidate()
    d = c["descriptor"]
    c["configuration"] = configuration()
    d.update(synthetic_only=False, context_window=8192, structured_output_support="NATIVE")
    d["capabilities"] = {
        k: "SUPPORTED" if v is not None else "NOT_APPLICABLE" for k, v in c["configuration"].items()
    }
    d["backend"]["artifact_sha256"] = fingerprint(runtime_map)
    d["model"].update(sha256=files["data/weights"], size_bytes=model.stat().st_size)
    d["tokenizer"].update(
        status="IDENTIFIED", name="embedded", revision="1", sha256=files["data/weights"]
    )
    license_text = "license: apache-2.0\nSYNTHETIC TEST"
    license_hash = sha256(license_text.encode()).hexdigest()
    d["license"].update(
        identifier="Apache-2.0",
        reference="https://example.invalid/license",
        evidence_sha256=license_hash,
    )
    d["runtime_requirements"].update(ram_bytes=100, disk_bytes=100)
    rehash(d, "descriptor_sha256")
    c["candidate_id"] = fingerprint({"descriptor": d, "configuration": c["configuration"]})
    id_ = c["candidate_id"]
    license_ref = save(
        "license", {"url": d["license"]["reference"], "text": license_text, "sha256": license_hash}
    )
    other_license = save(
        "terms",
        {
            "url": "https://example.invalid/terms",
            "text": "SYNTHETIC",
            "sha256": sha256(b"SYNTHETIC").hexdigest(),
        },
    )
    host = {
        "host_id": "SYNTHETIC",
        "os": {"PRETTY_NAME": "SYNTHETIC"},
        "architecture": "SYNTHETIC",
        "cpu": {"model name": "SYNTHETIC"},
        "gpus": [],
        "observed_at": (now + timedelta(seconds=1)).isoformat(),
        "memory_bytes": {"MemAvailable": 10000},
        "disk_bytes": {"free": 10000},
    }
    host_ref = save("host", host)
    method_ref = save(
        "method",
        {
            "created_at": now.isoformat(),
            "sha256": fingerprint(procedure()),
            "procedure": procedure(),
            "before_host_inspection": True,
            "benchmark_executed": False,
        },
    )
    intent = save(
        "intent",
        {
            "host_sha256": fingerprint(host),
            "created_at": (now + timedelta(seconds=2)).isoformat(),
            "real_benchmark_executed": False,
            "candidates": [{"sha256": d["model"]["sha256"]}],
        },
    )
    preflight_refs = []
    for seed, repeat in [(11, 0), (11, 1), (29, 0)]:
        raw = '{"status":"ok","count":2}'
        r = {
            "schema_version": "s27-technical-probe-v2",
            "status": "PASS",
            "binding": {"candidate_id": id_, "method_anchor": fingerprint(procedure())},
            "descriptor_sha256": d["descriptor_sha256"],
            "configuration": c["configuration"],
            "configuration_sha256": fingerprint(c["configuration"]),
            "software": software_snapshot(),
            "input_sha256": fingerprint(PROBE_INPUT),
            "prompt_sha256": sha256(PROBE_PROMPT.encode()).hexdigest(),
            "schema_sha256": fingerprint(PROBE_SCHEMA),
            "runner_sha256": sha256(RUNNER.encode()).hexdigest(),
            "seed": seed,
            "repeat": repeat,
            "exit_code": 0,
            "error_code": None,
            "schema_conformant": True,
            "eog_observed": True,
            "isolation": {
                "interfaces": ["lo"],
                "external_connect": "ENETUNREACH",
                "private_workspace_visible": False,
            },
            "resources": {"exit_code": 0, "peak_ram_bytes": 100},
            "benchmark_executed": False,
            "s21_access": False,
            "human_data_seen": False,
            "gpu_used": False,
            "started_at": (now + timedelta(seconds=3)).isoformat(),
            "finished_at": (now + timedelta(seconds=4)).isoformat(),
            "stderr": f"n_ctx = 8192\nsampler seed: {seed}",
            "stdout": raw + " [end of text]\n",
            "output_sha256": sha256(raw.encode()).hexdigest(),
        }
        preflight_refs.append(save(f"probe-{seed}-{repeat}", r))
    for gate in c["gates"].values():
        gate["evidence_sha256"] = fingerprint([files[n] for n in preflight_refs])
    evidence = {
        "files": files,
        "host": host_ref,
        "runtime_directory": "data/runtime",
        "runtime_files": runtime_map,
        "preflights": {id_: preflight_refs},
        "licenses": {id_: [license_ref, other_license]},
        "models": {id_: "data/weights"},
        "intent": intent,
        "method_anchor": method_ref,
        "system_files": {"/usr/bin/bwrap": "f" * 64, "/usr/bin/python3.12": "f" * 64},
    }
    s = disk_spec([c])
    s["hardware"] = {
        "host_id": "SYNTHETIC",
        "os": "SYNTHETIC",
        "architecture": "SYNTHETIC",
        "cpu": "SYNTHETIC",
        "ram_available_bytes": 10000,
        "gpus": [],
        "vram_bytes": None,
        "disk_available_bytes": 10000,
    }
    return create_concrete_plan(s, evidence), tmp_path


def test_independent_verifier_and_replay(concrete):
    p, _ = concrete
    with (
        patch("aries.candidate_provisioning.plan.create_concrete_plan", side_effect=AssertionError),
        patch("aries.candidate_provisioning.method.accepts", side_effect=AssertionError),
        patch("aries.candidate_provisioning.method.select_method", side_effect=AssertionError),
    ):
        assert verify_concrete_plan(p, p["plan_sha256"]) == p
    assert (
        create_concrete_plan(
            {
                k: p["method"]["s26_plan"][k]
                for k in [
                    "plan_version",
                    "candidates",
                    "hardware",
                    "aries_commit",
                    "executor_code_sha256",
                ]
            },
            copy.deepcopy(p["evidence"]),
        )
        == p
    )


@pytest.mark.parametrize(
    "kind",
    [
        "threshold",
        "benchmark",
        "runtime",
        "configuration",
        "membership",
        "preflight",
        "license",
        "unknown_license",
        "hardware",
        "context",
        "schema",
        "provenance",
        "network",
        "artifact",
        "anchor",
        "transport",
    ],
)
def test_rehashed_corruption(concrete, kind):
    p, root = concrete
    original_anchor = p["plan_sha256"]
    if kind == "artifact":
        (root / "data/weights").write_bytes(b"CHANGED")
    elif kind in {"preflight", "provenance", "network"}:
        from aries.annotation.response_io import read_private

        path = root / next(iter(p["evidence"]["preflights"].values()))[0]
        v = read_private(path)
        if kind == "preflight":
            v["status"] = "FAIL"
        elif kind == "provenance":
            v["descriptor_sha256"] = "f" * 64
        else:
            v["isolation"]["external_connect"] = "CONNECTED"
        import json

        path.write_text(json.dumps(v))
        p["evidence"]["files"][str(path.relative_to(root))] = file_digest(path)
    elif kind == "threshold":
        p["method"]["procedure"]["minimum_acceptance"]["maximum_counts"][
            "classification_errors"
        ] = 1
    elif kind == "benchmark":
        p["method"]["procedure"]["benchmark_sha256"] = "f" * 64
    elif kind == "runtime":
        p["evidence"]["runtime_files"]["fake"] = "f" * 64
    elif kind == "configuration":
        p["method"]["s26_plan"]["candidates"][0]["configuration"]["top_k"] = 1
    elif kind == "membership":
        p["method"]["s26_plan"]["candidates"] = []
    elif kind == "license":
        p["evidence"]["licenses"] = {}
    elif kind == "unknown_license":
        p["method"]["s26_plan"]["candidates"][0]["descriptor"]["license"]["identifier"] = "UNKNOWN"
    elif kind == "hardware":
        p["method"]["s26_plan"]["candidates"][0]["descriptor"]["runtime_requirements"][
            "ram_bytes"
        ] = 10000000
    elif kind == "context":
        p["method"]["s26_plan"]["candidates"][0]["descriptor"]["context_window"] = 4096
    elif kind == "schema":
        p["method"]["s26_plan"]["candidates"][0]["descriptor"]["structured_output_support"] = "NONE"
    elif kind == "transport":
        p["transport"]["malformed"] = "REPAIR"
    rehash(p, "plan_sha256")
    anchor = "f" * 64 if kind == "anchor" else original_anchor
    with pytest.raises(ContractError):
        verify_concrete_plan(p, anchor)
    if kind != "anchor":
        with pytest.raises(ContractError):
            verify_concrete_plan(p, p["plan_sha256"])


def test_bundle_private_permissions_and_symlink(concrete):
    p, root = concrete
    for n in ["first", "replay"]:
        write_bundle(root / n, {"plan.json": p})
        assert inspect_concrete_plan(root / n, p["plan_sha256"])["candidate_count"] == 1
    assert (root / "first/plan.json").read_bytes() == (root / "replay/plan.json").read_bytes()
    assert (root / "first").stat().st_mode & 0o777 == 0o700
    (root / "first/plan.json").chmod(0o644)
    with pytest.raises(ContractError):
        inspect_concrete_plan(root / "first", p["plan_sha256"])
    (root / "link").symlink_to(root / "replay", target_is_directory=True)
    with pytest.raises(ContractError):
        inspect_concrete_plan(root / "link", p["plan_sha256"])


def test_logical_replay_ignores_evidence_map_insertion_order(concrete):
    import json

    p, _ = concrete
    evidence = copy.deepcopy(p["evidence"])
    evidence["files"] = dict(reversed(list(evidence["files"].items())))
    spec = {
        k: p["method"]["s26_plan"][k]
        for k in ["plan_version", "candidates", "hardware", "aries_commit", "executor_code_sha256"]
    }
    replay = create_concrete_plan(spec, evidence)
    assert p == replay
    assert p["plan_sha256"] == replay["plan_sha256"]
    assert json.dumps(p) != json.dumps(replay)
    verify_concrete_plan(replay, p["plan_sha256"])

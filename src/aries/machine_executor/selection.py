"""Plano prospectivo e decisão lógica; sem execução de candidatos ou dados S21."""

from copy import deepcopy
from hashlib import sha256
from typing import Any

from aries.annotation.checkpoint import seal
from aries.annotation_packages.workflow import ROOT
from aries.classification.contracts import digest, object_fields
from aries.machine_executor.benchmark import BENCHMARK_SHA256, OUTPUT_SCHEMA, benchmark, prompt_text
from aries.machine_executor.contracts import (
    GATES,
    LOCAL_POLICY,
    checked_hash,
    code_revision,
    equal,
    require,
    text,
    validate_candidate,
    validate_hardware,
)
from aries.preprocessing.contracts import fingerprint

RANKING = [
    "classification_errors",
    "review_errors",
    "evidence_errors",
    "rationale_errors",
    "same_seed_divergences",
    "cross_seed_divergences",
    "malformed",
    "failures",
    "peak_ram_bytes",
    "peak_vram_bytes",
    "mean_latency_ms",
    "negative_throughput",
    "artifact_size_bytes",
    "candidate_id",
]
PROCEDURE: dict[str, Any] = {
    "version": "machine-model-selection-procedure-v1",
    "objective": "local provisional development executor; not scientific model evaluation",
    "policy": LOCAL_POLICY,
    "gates": GATES,
    "critical_policy": "ZERO_CRITICAL_VIOLATIONS",
    "ranking": RANKING,
    "seeds": [11, 29, 47],
    "repetitions": 2,
    "unsupported_seed": "two unseeded repetitions; cross-seed rank disabled for entire plan",
    "failures": "no retries; every planned attempt required; any failure excludes candidate",
    "missing_attempt": "INCOMPLETE_RESULT_NO_SELECTION",
    "exclusions": "hard gates, critical violation, operational failure or missing cost evidence only",
    "costs": "peak RAM, peak VRAM, arithmetic mean latency, negative outputs/second, artifact bytes",
    "benchmark_sha256": BENCHMARK_SHA256,
    "benchmark_kind": "SYNTHETIC_ENGINEERING_ONLY",
    "s21_allowed": False,
}


def artifacts() -> dict[str, Any]:
    b = benchmark()
    return {
        "prompt": {
            "version": "machine-benchmark-prompt-v1",
            "sha256": sha256(prompt_text().encode()).hexdigest(),
        },
        "schema": {"version": OUTPUT_SCHEMA["version"], "sha256": fingerprint(OUTPUT_SCHEMA)},
        "guide": {"version": b["guide_version"], "sha256": b["guide_sha256"]},
        "protocol": {
            "version": "relevance-annotation-v1",
            "sha256": sha256(
                (ROOT / "docs/classification-annotation-protocol-v1.md").read_bytes()
            ).hexdigest(),
        },
    }


def validate_specification(value: object) -> dict[str, Any]:
    s = object_fields(
        value, {"plan_version", "candidates", "hardware", "aries_commit", "executor_code_sha256"}
    )
    text(s["plan_version"])
    code_revision(s["aries_commit"])
    digest(s["executor_code_sha256"])
    validate_hardware(s["hardware"])
    require(isinstance(s["candidates"], list) and len(s["candidates"]) <= 50)
    ids = [validate_candidate(c)["candidate_id"] for c in s["candidates"]]
    require(len(ids) == len(set(ids)), "S26_DUPLICATE_CANDIDATE")
    return s


def create_plan(specification: object) -> dict[str, Any]:
    s = validate_specification(specification)
    return seal(
        {
            "schema_version": "machine-model-selection-plan-v1",
            **deepcopy(s),
            "candidates": sorted(deepcopy(s["candidates"]), key=lambda c: c["candidate_id"]),
            "procedure": deepcopy(PROCEDURE),
            "procedure_sha256": fingerprint(PROCEDURE),
            "artifacts": artifacts(),
            "status": "FROZEN_BEFORE_BENCHMARK"
            if s["candidates"]
            else "PRE_SPECIFIED_NO_CANDIDATES",
            "cross_seed_rank": bool(s["candidates"])
            and all(
                c["descriptor"]["capabilities"]["seed"] == "SUPPORTED" for c in s["candidates"]
            ),
        },
        "plan_sha256",
    )


def verify_plan(value: object, expected_sha256: str) -> dict[str, Any]:
    """Independent of create_plan; external retained anchor defeats rehashed mutation."""
    p = object_fields(
        value,
        {
            "schema_version",
            "plan_version",
            "candidates",
            "hardware",
            "aries_commit",
            "executor_code_sha256",
            "procedure",
            "procedure_sha256",
            "artifacts",
            "status",
            "cross_seed_rank",
            "plan_sha256",
        },
    )
    checked_hash(p, "plan_sha256")
    digest(expected_sha256)
    require(p["plan_sha256"] == expected_sha256, "S26_FROZEN_ANCHOR_MISMATCH")
    require(p["schema_version"] == "machine-model-selection-plan-v1")
    validate_specification(
        {
            k: p[k]
            for k in (
                "plan_version",
                "candidates",
                "hardware",
                "aries_commit",
                "executor_code_sha256",
            )
        }
    )
    require(
        equal(p["procedure"], PROCEDURE) and p["procedure_sha256"] == fingerprint(PROCEDURE),
        "S26_PROCEDURE_CHANGED",
    )
    require(equal(p["artifacts"], artifacts()), "S26_ARTIFACT_MISMATCH")
    ids = [c["candidate_id"] for c in p["candidates"]]
    require(ids == sorted(ids))
    require(p["status"] == ("FROZEN_BEFORE_BENCHMARK" if ids else "PRE_SPECIFIED_NO_CANDIDATES"))
    require(
        type(p["cross_seed_rank"]) is bool
        and p["cross_seed_rank"]
        == (
            bool(ids)
            and all(c["descriptor"]["capabilities"]["seed"] == "SUPPORTED" for c in p["candidates"])
        )
    )
    return p


def schedule(candidate: dict[str, Any]) -> list[tuple[str, int | None, int]]:
    seeds = (
        PROCEDURE["seeds"]
        if candidate["descriptor"]["capabilities"]["seed"] == "SUPPORTED"
        else [None]
    )
    return [
        (case["case_id"], seed, repeat)
        for case in benchmark()["cases"]
        for seed in seeds
        for repeat in range(PROCEDURE["repetitions"])
    ]


def select(plan: object, runs: object, expected_sha256: str) -> dict[str, Any]:
    """Builder invokes the shared metric contract, not any executor."""
    from aries.machine_executor.verification import evaluate_runs

    p = verify_plan(plan, expected_sha256)
    assessed = evaluate_runs(p, runs)
    eligible = [a for a in assessed if a["status"] == "CANDIDATE_ELIGIBLE"]
    eligible.sort(key=lambda a: tuple(a["rank"]))
    return seal(
        {
            "schema_version": "machine-model-selection-result-v1",
            "plan_sha256": p["plan_sha256"],
            "purpose": "ENGINEERING_ONLY_NOT_SCIENTIFIC",
            "assessments": assessed,
            "ordered_candidates": [a["candidate_id"] for a in eligible],
            "winner": eligible[0]["candidate_id"] if eligible else None,
            "status": "DECISION_RECORDED" if eligible else "NO_ELIGIBLE_CANDIDATE",
            "real_pass_authorized": False,
        },
        "result_sha256",
    )

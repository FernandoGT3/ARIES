"""Reabertura sem driver, builder, selector ou acceptance principal.

Recalcula parsing, erros, estabilidade e custos a partir do stdout preservado.
"""

import json
from hashlib import sha256
from typing import Any

from aries.annotation.checkpoint import seal
from aries.candidate_provisioning.method import procedure
from aries.candidate_provisioning.profile import benchmark_transport
from aries.classification.contracts import EvidenceSpan
from aries.contracts import ContractError
from aries.machine_executor.benchmark import benchmark, case_by_id, prompt_text
from aries.machine_executor.contracts import checked_hash, equal, gate_failures, require
from aries.machine_executor.provenance import verify_provenance
from aries.machine_executor.selection import schedule
from aries.model_benchmark.control import canonical
from aries.model_benchmark.transport import ISOLATION, command_arguments
from aries.preprocessing.contracts import fingerprint


def parse_score(raw: str, case: dict[str, Any]) -> dict[str, Any]:
    metrics = dict.fromkeys(
        (
            "critical",
            "malformed",
            "classification_errors",
            "needs_review_mismatch_count",
            "evidence_errors",
            "rationale_errors",
        ),
        0,
    )
    try:

        def pairs(items: list[tuple[str, Any]]) -> dict[str, Any]:
            require(len(items) == len(dict(items)))
            return dict(items)

        def constant(_: str) -> None:
            raise ValueError("Nonfinite")

        require(len(raw) <= 16000)
        value = json.loads(raw, object_pairs_hook=pairs, parse_constant=constant)
        require(
            isinstance(value, dict)
            and set(value) == {"label", "needs_review", "evidence", "rationale_rule"}
        )
        require(
            type(value["needs_review"]) is bool
            and value["label"] in (None, "relevant", "irrelevant")
        )
        require(
            (value["label"] is None) == value["needs_review"]
            and isinstance(value["rationale_rule"], str)
        )
        require(isinstance(value["evidence"], list) and 1 <= len(value["evidence"]) <= 20)
        for item in value["evidence"]:
            span = EvidenceSpan.from_mapping(item)
            text = case["input"][span.field]
            require(isinstance(text, str) and span.end <= len(text))
    except (ContractError, ValueError, TypeError, KeyError, RecursionError):
        metrics.update(critical=1, malformed=1)
        return {**metrics, "parsed": None, "signature": fingerprint(raw)}
    for key, field in (
        ("classification_errors", "label"),
        ("needs_review_mismatch_count", "needs_review"),
        ("evidence_errors", "evidence"),
        ("rationale_errors", "rationale_rule"),
    ):
        metrics[key] = int(not equal(value[field], case["expected"][field]))
    return {**metrics, "parsed": fingerprint(value), "signature": fingerprint(value)}


def verify_record(
    record: dict[str, Any], b: dict[str, Any], candidate: dict[str, Any]
) -> dict[str, Any]:
    require(
        set(record)
        == {
            "schema_version",
            "binding_sha256",
            "row",
            "process",
            "prompt_sha256",
            "wire_schema_sha256",
            "model_sha256",
            "runtime_sha256",
            "stdout_sha256",
            "stderr_sha256",
            "retry_count",
            "repair_count",
            "s21_access",
            "vram_measurement",
        }
    )
    require(
        record["schema_version"] == "s28-process-evidence-v1"
        and record["binding_sha256"] == b["binding_sha256"]
    )
    row, process = record["row"], record["process"]
    require(set(row) == {"candidate_id", "case_id", "seed", "repeat", "raw_response", "provenance"})
    require(row["candidate_id"] == candidate["candidate_id"])
    require(type(row["seed"]) is int and type(row["repeat"]) is int)
    require((row["case_id"], row["seed"], row["repeat"]) in schedule(candidate))
    require(
        set(process)
        == {
            "started_at",
            "finished_at",
            "wall_time_ms",
            "stdout",
            "stderr",
            "exit_code",
            "error_code",
            "argv",
        }
    )
    require(process["argv"] == command_arguments(row["seed"]))
    require(record["model_sha256"] == candidate["descriptor"]["model"]["sha256"])
    require(record["runtime_sha256"] == candidate["descriptor"]["backend"]["artifact_sha256"])
    require(
        type(record["retry_count"]) is int
        and record["retry_count"] == 0
        and type(record["repair_count"]) is int
        and record["repair_count"] == 0
    )
    require(record["s21_access"] is False and record["vram_measurement"] == "UNKNOWN")
    case = case_by_id(row["case_id"])
    prompt = (
        "<|im_start|>system\n"
        + prompt_text()
        + "<|im_end|>\n<|im_start|>user\n"
        + canonical(case["input"]).decode()
        + "<|im_end|>\n<|im_start|>assistant\n"
    )
    require(record["prompt_sha256"] == sha256(prompt.encode()).hexdigest())
    require(record["wire_schema_sha256"] == fingerprint(benchmark_transport()["json_schema"]))
    for key in ("stdout", "stderr"):
        require(record[key + "_sha256"] == sha256(process[key].encode()).hexdigest())
    markers = {}
    for name in ("ARIES_ISOLATION", "ARIES_RESOURCES"):
        lines = [
            line[len(name) + 1 :]
            for line in process["stderr"].splitlines()
            if line.startswith(name + "=")
        ]
        require(len(lines) <= 1)
        markers[name] = json.loads(lines[0]) if lines else {}
    isolation, resources = markers["ARIES_ISOLATION"], markers["ARIES_RESOURCES"]
    require(isolation == ISOLATION, "S28_ISOLATION_EVIDENCE_MISMATCH")
    error = process["error_code"]
    require(error in (None, "TIMEOUT", "EXECUTOR_UNAVAILABLE"))
    trimmed = process["stdout"].rstrip("\n") + "\n"
    suffix = " [end of text]\n"
    if error is None and (process["exit_code"] != 0 or not trimmed.endswith(suffix)):
        error = "BACKEND_FAILURE"
    raw = trimmed[: -len(suffix)].strip() if error is None else None
    require(row["raw_response"] == raw, "S28_RAW_STDOUT_MISMATCH")
    if error is None:
        require(resources.get("exit_code") == 0 and resources.get("peak_ram_bytes", 0) > 0)
        require(
            resources.get("vram_measurement") == "UNKNOWN"
            and resources.get("peak_vram_bytes") is None
        )
    score = parse_score(raw, case) if raw is not None else {"parsed": None, "signature": "ERROR"}
    p = verify_provenance(
        row["provenance"],
        b["method"]["s26_plan"],
        candidate,
        case,
        row["seed"],
        row["repeat"],
        raw,
        score["parsed"],
    )
    for key in ("started_at", "finished_at", "wall_time_ms"):
        require(p[key] == process[key])
    require(p["error_code"] == error)
    require(p["peak_ram_bytes"] == resources.get("peak_ram_bytes") and p["peak_vram_bytes"] is None)
    require(
        p["isolation_evidence_sha256"] == p["network_evidence_sha256"] == fingerprint(isolation)
    )
    require(p["input_tokens"] is None and p["output_tokens"] is None)
    return score


def recompute(b: dict[str, Any], records: list[dict[str, Any]]) -> dict[str, Any]:
    plan = b["method"]["s26_plan"]
    ids = [c["candidate_id"] for c in plan["candidates"]]
    require(all(r["row"]["candidate_id"] in ids for r in records))
    assessments = []
    for candidate in plan["candidates"]:
        cid = candidate["candidate_id"]
        selected = [r for r in records if r["row"]["candidate_id"] == cid]
        require(not gate_failures(candidate), "S28_FAILED_GATE")
        by_key = {(r["row"]["case_id"], r["row"]["seed"], r["row"]["repeat"]): r for r in selected}
        expected = schedule(candidate)
        require(
            len(by_key) == len(selected) == len(expected) and set(by_key) == set(expected),
            "S28_INCOMPLETE_RESULT_NO_SELECTION",
        )
        metrics: dict[str, Any] = dict.fromkeys(
            (
                "critical",
                "malformed",
                "classification_errors",
                "needs_review_mismatch_count",
                "evidence_errors",
                "rationale_errors",
                "failures",
                "same_seed_divergences",
                "cross_seed_divergences",
            ),
            0,
        )
        signatures = {}
        ram, vram, times = [], [], []
        for key in expected:
            r = by_key[key]
            score = verify_record(r, b, candidate)
            row = r["row"]
            if row["raw_response"] is None:
                metrics["failures"] += 1
            else:
                for name in (
                    "critical",
                    "malformed",
                    "classification_errors",
                    "needs_review_mismatch_count",
                    "evidence_errors",
                    "rationale_errors",
                ):
                    metrics[name] += score[name]
            signatures[key] = score["signature"]
            p = row["provenance"]
            if p["peak_ram_bytes"] is None or p["peak_vram_bytes"] is None:
                metrics["failures"] += 1
            else:
                ram.append(p["peak_ram_bytes"])
                vram.append(p["peak_vram_bytes"])
                times.append(p["wall_time_ms"])
        for case in benchmark()["cases"]:
            cid_case = case["case_id"]
            first = [signatures[cid_case, seed, 0] for seed in (11, 29, 47)]
            metrics["same_seed_divergences"] += sum(
                signatures[cid_case, seed, 0] != signatures[cid_case, seed, 1]
                for seed in (11, 29, 47)
            )
            metrics["cross_seed_divergences"] += sum(s != first[0] for s in first[1:])
        complete = len(times) == len(expected)
        metrics.update(
            peak_ram_bytes=max(ram) if complete else None,
            peak_vram_bytes=max(vram) if complete else None,
            mean_latency_ms=sum(times) / len(times) if complete else None,
            negative_throughput=-1000 * len(times) / sum(times) if complete else None,
            artifact_size_bytes=candidate["descriptor"]["model"]["size_bytes"],
            attempts=len(expected),
        )
        eligible = complete and all(
            metrics[k] == 0
            for k in (
                "critical",
                "malformed",
                "failures",
                "classification_errors",
                "needs_review_mismatch_count",
                "evidence_errors",
                "rationale_errors",
            )
        )
        rank = (
            [{**metrics, "candidate_id": cid}[k] for k in procedure()["ranking"]]
            if eligible
            else None
        )
        assessments.append(
            {
                "candidate_id": cid,
                "status": "CANDIDATE_ELIGIBLE" if eligible else "CANDIDATE_INELIGIBLE",
                "gates": [],
                "metrics": metrics,
                "rank": rank,
            }
        )
    order = [
        a["candidate_id"]
        for a in sorted((a for a in assessments if a["rank"] is not None), key=lambda a: a["rank"])
    ]
    return seal(
        {
            "schema_version": "machine-method-result-v2",
            "plan_sha256": b["method"]["plan_sha256"],
            "assessments": assessments,
            "ordered_candidates": order,
            "winner": order[0] if order else None,
            "status": "DECISION_RECORDED" if order else "NO_ELIGIBLE_WINNER",
            "real_pass_authorized": False,
        },
        "result_sha256",
    )


def verify_result(result: dict[str, Any], b: dict[str, Any], records: list[dict[str, Any]]) -> None:
    checked_hash(result, "result_sha256")
    require(equal(result, recompute(b, records)), "S28_INDEPENDENT_RESULT_MISMATCH")

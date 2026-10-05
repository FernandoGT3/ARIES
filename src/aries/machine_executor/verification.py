"""Reabre resultados sem chamar builder/selector; recompõe métricas, gates e ordem."""

from typing import Any

from aries.classification.contracts import object_fields
from aries.contracts import ContractError
from aries.machine_executor.benchmark import assess, benchmark, case_by_id
from aries.machine_executor.contracts import checked_hash, equal, gate_failures, require
from aries.machine_executor.provenance import verify_provenance
from aries.machine_executor.selection import RANKING, schedule, verify_plan
from aries.preprocessing.contracts import fingerprint


def evaluate_runs(plan: dict[str, Any], value: object) -> list[dict[str, Any]]:
    require(isinstance(value, list), "S26_RUNS_REQUIRED")
    assert isinstance(value, list)
    by_id = {c["candidate_id"]: c for c in plan["candidates"]}
    groups: dict[str, list[dict[str, Any]]] = {key: [] for key in by_id}
    for raw in value:
        row = object_fields(
            raw, {"candidate_id", "case_id", "seed", "repeat", "raw_response", "provenance"}
        )
        require(isinstance(row["candidate_id"], str) and row["candidate_id"] in groups)
        require(type(row["repeat"]) is int and (row["seed"] is None or type(row["seed"]) is int))
        require(isinstance(row["case_id"], str))
        groups[row["candidate_id"]].append(row)
    results = []
    for id_, c in sorted(by_id.items()):
        rows = groups[id_]
        failed_gates = gate_failures(c)
        if failed_gates:
            require(not rows, "S26_INELIGIBLE_CANDIDATE_WAS_RUN")
            results.append(
                {
                    "candidate_id": id_,
                    "status": "CANDIDATE_INELIGIBLE",
                    "gates": failed_gates,
                    "metrics": None,
                    "rank": None,
                }
            )
            continue
        keys = [(r["case_id"], r["seed"], r["repeat"]) for r in rows]
        expected = schedule(c)
        require(
            len(keys) == len(set(keys)) and set(keys) == set(expected),
            "S26_INCOMPLETE_RESULT_NO_SELECTION",
        )
        indexed_rows = {(r["case_id"], r["seed"], r["repeat"]): r for r in rows}
        rows = [indexed_rows[key] for key in expected]
        metrics = {
            k: 0
            for k in (
                "critical",
                "classification_errors",
                "review_errors",
                "evidence_errors",
                "rationale_errors",
                "same_seed_divergences",
                "cross_seed_divergences",
                "malformed",
                "failures",
            )
        }
        signatures = {}
        ram, vram, times = [], [], []
        for row in rows:
            case = case_by_id(row["case_id"])
            raw = row["raw_response"]
            result: dict[str, Any]
            require(raw is None or isinstance(raw, str))
            if raw is None:
                metrics["failures"] += 1
                result = {"parsed_sha256": None, "output_signature": "ERROR"}
            else:
                result = assess(raw, case)
                for key in (
                    "critical",
                    "classification_errors",
                    "review_errors",
                    "evidence_errors",
                    "rationale_errors",
                    "malformed",
                ):
                    metrics[key] += result[key]
            signatures[(row["case_id"], row["seed"], row["repeat"])] = result["output_signature"]
            try:
                p = verify_provenance(
                    row["provenance"],
                    plan,
                    c,
                    case,
                    row["seed"],
                    row["repeat"],
                    raw,
                    result["parsed_sha256"],
                )
            except (ContractError, TypeError, ValueError):
                metrics["critical"] += 1
                continue
            if p["peak_ram_bytes"] is None or p["peak_vram_bytes"] is None:
                metrics["failures"] += 1
            else:
                ram.append(p["peak_ram_bytes"])
                vram.append(p["peak_vram_bytes"])
                times.append(p["wall_time_ms"])
        for case in benchmark()["cases"]:
            seeds = sorted({k[1] for k in expected if k[0] == case["case_id"]}, key=str)
            first = []
            for seed in seeds:
                pair = [signatures[(case["case_id"], seed, r)] for r in range(2)]
                metrics["same_seed_divergences"] += int(pair[0] != pair[1])
                first.append(pair[0])
            metrics["cross_seed_divergences"] += sum(s != first[0] for s in first[1:])
        # Aggregate cost is only meaningful when every run supplies measurements.
        complete_cost = len(times) == len(expected)
        costs = {
            "peak_ram_bytes": max(ram) if complete_cost else None,
            "peak_vram_bytes": max(vram) if complete_cost else None,
            "mean_latency_ms": sum(times) / len(times) if complete_cost else None,
            "negative_throughput": -1000 * len(times) / sum(times) if complete_cost else None,
            "artifact_size_bytes": c["descriptor"]["model"]["size_bytes"],
        }
        eligible = not metrics["critical"] and not metrics["failures"] and complete_cost
        values = {**metrics, **costs, "candidate_id": id_}
        if not plan["cross_seed_rank"]:
            values["cross_seed_divergences"] = (
                0  # globally pre-specified omission; diagnostic retained
            )
        rank = [values[k] for k in RANKING] if eligible else None
        results.append(
            {
                "candidate_id": id_,
                "status": "CANDIDATE_ELIGIBLE" if eligible else "CANDIDATE_INELIGIBLE",
                "gates": [],
                "metrics": {**metrics, **costs, "attempts": len(expected)},
                "rank": rank,
            }
        )
    return results


def verify_result(
    value: object, plan: object, runs: object, expected_sha256: str
) -> dict[str, Any]:
    p = verify_plan(plan, expected_sha256)
    r = object_fields(
        value,
        {
            "schema_version",
            "plan_sha256",
            "purpose",
            "assessments",
            "ordered_candidates",
            "winner",
            "status",
            "real_pass_authorized",
            "result_sha256",
        },
    )
    checked_hash(r, "result_sha256")
    require(r["schema_version"] == "machine-model-selection-result-v1")
    require(
        r["plan_sha256"] == expected_sha256
        and r["purpose"] == "ENGINEERING_ONLY_NOT_SCIENTIFIC"
        and r["real_pass_authorized"] is False
    )
    recalculated = evaluate_runs(p, runs)
    require(equal(r["assessments"], recalculated), "S26_METRICS_MISMATCH")
    valid = {
        a["candidate_id"]: tuple(a["rank"])
        for a in recalculated
        if a["status"] == "CANDIDATE_ELIGIBLE"
    }
    order = r["ordered_candidates"]
    require(isinstance(order, list) and all(isinstance(x, str) for x in order))
    require(len(order) == len(set(order)) and set(order) == set(valid))
    # Pairwise order proof, independent of builder sorting.
    require(
        all(valid[left] < valid[right] for left, right in zip(order, order[1:])),
        "S26_RANKING_MISMATCH",
    )
    require(r["winner"] == (order[0] if order else None))
    require(r["status"] == ("DECISION_RECORDED" if order else "NO_ELIGIBLE_CANDIDATE"))
    return {
        "status": "SELECTION_RESULT_VERIFIED",
        "candidate_count": len(recalculated),
        "eligible_count": len(order),
        "result_sha256": fingerprint({k: v for k, v in r.items() if k != "result_sha256"}),
        "real_pass_authorized": False,
    }

"""Tokenização dos dois inputs S25 com direitos reabertos, sem inferência."""

from pathlib import Path
from typing import Any

from aries.annotation.response_io import read_private
from aries.annotation_packages.workflow import Inputs
from aries.initial_model.context import item_prompt
from aries.initial_model.control import digest, require
from aries.machine_executor.executor import check_real_rights
from aries.provisional_labeling.contracts import PASSES, Source
from aries.provisional_labeling.workflow import load_source


def source_and_requests() -> tuple[Source, dict[str, Any]]:
    inputs = Inputs(
        Path("data/s16-pool-v1"),
        tuple(map(Path, ["data/s17-pubmed-v4", "data/s17-ecdc-v4", "data/s18-pubmed-v1"])),
        Path("data/s19-ecdc-v2"),
        Path("data/s20-feasibility-v1.json"),
        Path("data/s21-calibration-selection-v2"),
    )
    source = load_source(
        Path("data/s22-annotation-packages-v2"),
        inputs,
        Path("data/s23-preannotation-checkpoint-v1"),
        Path("data/s24-s23-release-decision-v1/rejected-checkpoint.json"),
        Path("data/s24-reviewer-presentation-v1"),
    )
    requests = {
        f"machine-pass-{s}": read_private(Path(f"data/s25-machine-input-{s}-v1/request.json"))
        for s in "AB"
    }
    return source, requests


def inputs_for_counting(source: Source, requests: dict[str, Any]) -> list[dict[str, Any]]:
    require(set(requests) == set(PASSES), "S30_BOTH_ORDERS_REQUIRED")
    rows = []
    orders = []
    prompts: dict[str, str] = {}
    for pass_id in PASSES:
        request = requests[pass_id]
        check_real_rights(source, request, pass_id)
        order = [r["input"]["example_id"] for r in request["items"]]
        require(len(order) == len(set(order)) == 60, "S30_MEMBERSHIP")
        orders.append(order)
        for index, item in enumerate(request["items"]):
            key = item["input"]["example_id"]
            prompt = item_prompt(request, index)
            require(key not in prompts or prompt == prompts[key], "S30_ORDER_CHANGED_PROMPT")
            prompts[key] = prompt
            rows.append(
                {
                    "pass_id": pass_id,
                    "position": index,
                    "example_id": key,
                    "prompt": prompt,
                    "prompt_sha256": digest(prompt),
                }
            )
    require(set(orders[0]) == set(orders[1]) and orders[0] != orders[1], "S30_PRESENTATIONS")
    return rows


def summarize(rows: list[dict[str, Any]], context: int, reserve: int) -> dict[str, Any]:
    require(
        type(context) is int and type(reserve) is int and 0 < reserve < context,
        "S30_CONTEXT_LIMITS",
    )
    require(len(rows) == 120, "S30_CONTEXT_INCOMPLETE")
    unique: dict[str, int] = {}
    counts_by_pass: dict[str, list[str]] = {}
    for row in rows:
        n = row["input_tokens"]
        require(type(n) is int and n > 0, "S30_EXACT_TOKEN_COUNT_REQUIRED")
        key = row["example_id"]
        require(key not in unique or unique[key] == n, "S30_ORDER_TOKEN_MISMATCH")
        unique[key] = n
        counts_by_pass.setdefault(row["pass_id"], []).append(key)
    require(set(counts_by_pass) == set(PASSES) and len(unique) == 60, "S30_CONTEXT_MEMBERSHIP")
    require(
        all(len(v) == len(set(v)) == 60 for v in counts_by_pass.values()), "S30_CONTEXT_DUPLICATE"
    )
    over = sum(n + reserve > context for n in unique.values())
    return {
        "documents_checked": 60,
        "presentations_checked": 2,
        "tokenizer_calls": 120,
        "min_input_tokens": min(unique.values()),
        "max_input_tokens": max(unique.values()),
        "reserved_output_tokens": reserve,
        "max_total_projected_tokens": max(unique.values()) + reserve,
        "configured_context": context,
        "over_limit": over,
        "token_fit_status": "PASS" if over == 0 else "FAIL",
        "inference_executed": False,
        "truncation": False,
    }

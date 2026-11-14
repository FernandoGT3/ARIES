"""C1-v3 phases (E1 section 7): A06 items, the offline variant step, A08 pairs, A08-iso.

The fixed populations are derived from the sealed C1-v2 and C0 results and must equal
the pre-registered ranks. A05 is never called: the sealed C1-v2 A05 result is the A06
upstream. The A08 phase has one item per distinct (document, request_sha256) pair, in
variant order (P, P+V2, P+V1, P+V1+V2) and rank order within a variant; above 39 pairs,
or above 3 in one document, the phase is BLOCKED before any call (E1 section 8).
Items are claimed in their own registry through the unchanged F `Registry`.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from s41_p.contracts import require
from s51_b_c1.authorization import _selected

from aries.contracts import ContractError
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint

from . import prompts
from .validation import A08_VALIDATOR, VARIANTS, evaluate_a06, evaluate_a08

P13 = (1, 3, 4, 6, 8, 10, 11, 12, 15, 20, 21, 22, 23)
P10 = (3, 4, 6, 10, 11, 12, 15, 20, 21, 23)
P7 = (1, 3, 6, 8, 11, 12, 15)
MAX_A08_PAIRS = 39
MAX_A08_PAIRS_PER_DOCUMENT = 3
MAX_PROMPT_TOKENS = 4096
OUTPUT_RESERVE_TOKENS = 1024
GROUP_SIZE = 3
OPERATIONAL_FAILURE = "FALHA_OPERACIONAL"
NOT_EVALUATED_BUDGET = "A08_NOT_EVALUATED_BUDGET"
NOT_APPLICABLE = "A08_NOT_APPLICABLE_A06_NOT_ACCEPTED"
# Registry states that yield an observation; every other one is an operational failure
# (NOT_CLAIMED, CLAIMED, UNCERTAIN, RESPONSE_RETAINED without outcome, OPERATIONAL_ERROR).
OBSERVED = {"SUCCEEDED", "INVALID_RESPONSE"}


def derive_populations(c1: dict[str, Any], c0: dict[str, Any]) -> dict[str, tuple[int, ...]]:
    """P13/P10/P7 from the sealed results only (no C1-v3 result enters this)."""
    p13, p10, p7 = [], [], []
    rows = c0["results"]["rows"]
    for rank, (checkpoint, row) in enumerate(zip(c1["checkpoints"], rows, strict=True), 1):
        stages = checkpoint["result"]["stages"]
        a05 = stages["A05"]
        if a05["status"] != "SUCCEEDED" or (a05["result"] or {}).get("label") != "relevant":
            continue
        require(stages["A06"]["status"] != "SKIPPED", "C1V3_POPULATION_ROUTING_MISMATCH")
        p13.append(rank)
        if row["stages"]["A06"]["status"] != "SKIPPED":
            p10.append(rank)
        if stages["A06"]["status"] == "SUCCEEDED":
            p7.append(rank)
    return {"P13": tuple(p13), "P10": tuple(p10), "P7": tuple(p7)}


def verify_populations(c1: dict[str, Any], c0: dict[str, Any]) -> dict[str, tuple[int, ...]]:
    populations = derive_populations(c1, c0)
    require(populations == {"P13": P13, "P10": P10, "P7": P7}, "C1V3_POPULATIONS_CHANGED")
    return populations


def sealed_document(
    corpus: dict[str, Any], c1: dict[str, Any], rank: int, stages: tuple[str, ...]
) -> tuple[PreparedDocument, dict[str, Any], str]:
    """The frozen document and its sealed C1-v2 upstream results (read only)."""
    row = _selected(corpus)[rank - 1]
    result = c1["checkpoints"][rank - 1]["result"]
    document = PreparedDocument.from_mapping(row["prepared"])
    require(
        document.output_sha256 == result["prepared_sha256"]
        and row["candidate"]["example_id"] == result["candidate_id"],
        "C1V3_PREPARED_DOCUMENT_MISMATCH",
    )
    upstream: dict[str, Any] = {}
    for stage in stages:
        sealed = result["stages"].get(stage) or {}
        require(sealed.get("status") == "SUCCEEDED", "C1V3_UPSTREAM_NOT_SEALED")
        upstream["classification" if stage == "A05" else "extraction"] = sealed["result"]
    return document, upstream, result["candidate_id"]


def _item(
    key: str,
    rank: int,
    candidate_id: str,
    agent: str,
    document: PreparedDocument,
    upstream: dict[str, Any],
) -> dict[str, Any]:
    stage_request = prompts.request(agent, document, upstream)
    payload = prompts.payload(stage_request, document)
    return {
        "key": key,
        "rank": rank,
        "candidate_id": candidate_id,
        "stage": "A06" if agent == "extraction" else "A08",
        "prompt": stage_request["protocol"],
        "request_sha256": prompts.request_sha256(payload),
        "upstream_sha256": fingerprint(upstream),
        "payload": payload,
    }


def a06_items(corpus: dict[str, Any], c1: dict[str, Any]) -> list[dict[str, Any]]:
    """13 A06 requests (H1) with the sealed C1-v2 A05 result as upstream."""
    items = []
    for rank in P13:
        document, upstream, candidate = sealed_document(corpus, c1, rank, ("A05",))
        items.append(_item(f"r{rank:02d}-A06", rank, candidate, "extraction", document, upstream))
    return items


def a08_iso_items(corpus: dict[str, Any], c1: dict[str, Any]) -> list[dict[str, Any]]:
    """7 A08 requests (H3) over the sealed C1-v2 A06 result (P7)."""
    items = []
    for rank in P7:
        document, upstream, candidate = sealed_document(corpus, c1, rank, ("A05", "A06"))
        key = f"r{rank:02d}-A08ISO"
        items.append(_item(key, rank, candidate, "summarization", document, upstream))
    return items


def token_counts(item: dict[str, Any], preflight: Any) -> tuple[int, int]:
    """Exact local count (S49 preflight); the C1-v3 per-call ceiling is 4,096 + 1,024."""
    try:
        evidence = preflight.check(item["payload"], 0)
    except ContractError:
        raise ContractError("C1V3_TOKEN_PREFLIGHT_FAILED") from None
    prompt, reserve = evidence.get("prompt_tokens"), evidence.get("output_reserve_tokens")
    require(type(prompt) is int and prompt > 0, "C1V3_TOKEN_COUNT_INVALID")
    require(reserve == OUTPUT_RESERVE_TOKENS, "C1V3_OUTPUT_RESERVE_MISMATCH")
    require(prompt <= MAX_PROMPT_TOKENS, "C1V3_PROMPT_TOKEN_CEILING")
    return prompt, reserve


def groups_of(keys: list[str], size: int = GROUP_SIZE) -> list[list[str]]:
    return [keys[i : i + size] for i in range(0, len(keys), size)]


def registry_manifest(
    items: list[dict[str, Any]],
    counts: dict[str, tuple[int, int]],
    directory: Path,
    max_total_tokens: int,
) -> dict[str, Any]:
    """What the unchanged F `Registry` reads: items, sessions of three, token ceiling."""
    entries = [
        {
            "key": item["key"],
            "rank": item["rank"],
            "stage": item["stage"],
            "request_sha256": item["request_sha256"],
            "prompt_tokens": counts[item["key"]][0],
            "output_reserve_tokens": counts[item["key"]][1],
        }
        for item in items
    ]
    total = sum(e["prompt_tokens"] + e["output_reserve_tokens"] for e in entries)
    require(total <= max_total_tokens, "C1V3_TOKEN_BUDGET_EXCEEDED")
    require(len({e["key"] for e in entries}) == len(entries), "C1V3_DUPLICATE_ITEM")
    return {
        "registry_directory": str(directory),
        "items": entries,
        "groups": groups_of([e["key"] for e in entries]),
        "max_total_tokens": max_total_tokens,
    }


def a06_variants(
    state: str,
    final: str | None,
    document: PreparedDocument,
    upstream: dict[str, Any],
    instant: datetime,
) -> dict[str, dict[str, Any]]:
    """The offline step for one document: the four A06 outcomes over one response."""
    if state not in OBSERVED or final is None:
        return {
            variant: {
                "variant": variant,
                "status": OPERATIONAL_FAILURE,
                "registry_state": state,
                "result": None,
                "audit": None,
            }
            for variant in VARIANTS
        }
    outcomes = {}
    for variant in VARIANTS:
        result, audit = evaluate_a06(final, document, upstream, instant, variant)
        outcomes[variant] = {
            "variant": variant,
            "status": audit["status"],
            "registry_state": state,
            "result": result,
            "audit": audit,
        }
    _dedup_invariant(outcomes)
    return outcomes


def _dedup_invariant(outcomes: dict[str, dict[str, Any]]) -> None:
    """A response the original validator accepts is accepted identically by every
    variant (V1 discards nothing, V2 does not act); anything else is a defect."""
    if outcomes["P"]["result"] is None:
        return
    reference = outcomes["P"]["result"]["result_sha256"]
    for outcome in outcomes.values():
        audit = outcome["audit"]
        if (
            outcome["status"] != "ACCEPTED"
            or outcome["result"]["result_sha256"] != reference
            or audit["discards"]
            or audit["typographic"]
        ):
            raise ContractError("C1V3_DEDUP_INVARIANT_BROKEN")


def plan_a08(documents: list[dict[str, Any]]) -> dict[str, Any]:
    """Distinct A08 pairs, in execution order, with per-variant traceability.

    Each document is {"rank", "candidate_id", "document", "classification",
    "variants": a06_variants(...)}.
    """
    pairs: dict[tuple[int, str], dict[str, Any]] = {}
    links: list[dict[str, Any]] = []
    by_rank = {d["rank"]: d for d in documents}
    require(len(by_rank) == len(documents), "C1V3_DUPLICATE_DOCUMENT")
    for variant in VARIANTS:
        for rank in sorted(by_rank):
            entry = by_rank[rank]
            outcome = entry["variants"][variant]
            link = {"rank": rank, "variant": variant, "a06_status": outcome["status"]}
            if outcome["result"] is None:
                links.append({**link, "pair": None, "a08": NOT_APPLICABLE})
                continue
            upstream = {
                "classification": entry["classification"],
                "extraction": outcome["result"],
            }
            item = _item(
                "pending",
                rank,
                entry["candidate_id"],
                "summarization",
                entry["document"],
                upstream,
            )
            identity = (rank, item["request_sha256"])
            if identity not in pairs:
                item["key"] = f"r{rank:02d}-A08-{item['request_sha256'][:16]}"
                item["order"] = len(pairs)
                item["variants"] = []
                item["a06_result_sha256"] = outcome["result"]["result_sha256"]
                pairs[identity] = item
            pair = pairs[identity]
            pair["variants"].append(variant)
            links.append(
                {
                    **link,
                    "pair": pair["key"],
                    "request_sha256": pair["request_sha256"],
                    "upstream_kind": outcome["audit"]["upstream_kind"],
                    "a08_validator": A08_VALIDATOR[variant],
                }
            )
    ordered = sorted(pairs.values(), key=lambda p: p["order"])
    per_document: dict[int, int] = {}
    for pair in ordered:
        per_document[pair["rank"]] = per_document.get(pair["rank"], 0) + 1
    blocked = []
    if len(ordered) > MAX_A08_PAIRS:
        blocked.append("C1V3_A08_PAIRS_ABOVE_CEILING")
    if any(count > MAX_A08_PAIRS_PER_DOCUMENT for count in per_document.values()):
        blocked.append("C1V3_A08_PAIRS_PER_DOCUMENT_ABOVE_CEILING")
    return {
        "status": "BLOCKED" if blocked else "READY",
        "blocked": blocked,
        "pairs": ordered,
        "links": links,
        "pairs_total": len(ordered),
        "pairs_per_document": dict(sorted(per_document.items())),
    }


def apply_budget(plan: dict[str, Any], max_pairs: int) -> dict[str, Any]:
    """An approved budget below the ceiling: pairs run in order; the rest are
    A08_NOT_EVALUATED_BUDGET and every variant with an unexecuted pair is ineligible."""
    require(plan["status"] == "READY", "C1V3_A08_PHASE_BLOCKED")
    require(type(max_pairs) is int and max_pairs >= 0, "C1V3_BUDGET_INVALID")
    executed = {p["key"] for p in plan["pairs"][:max_pairs]}
    ineligible = sorted(
        {
            link["variant"]
            for link in plan["links"]
            if link["pair"] is not None and link["pair"] not in executed
        },
        key=VARIANTS.index,
    )
    return {
        "executed": [p["key"] for p in plan["pairs"] if p["key"] in executed],
        "not_evaluated": [p["key"] for p in plan["pairs"] if p["key"] not in executed],
        "ineligible_variants": ineligible,
    }


def a08_variants(
    plan: dict[str, Any],
    documents: list[dict[str, Any]],
    responses: dict[str, dict[str, Any]],
    executed: set[str] | None = None,
) -> dict[tuple[int, str], dict[str, Any]]:
    """A08 per (rank, variant): the variant's validator over the response of the pair
    whose request hash is its upstream's. `responses[key]` is {"state", "final",
    "instant"} from the registry; budget cuts are A08_NOT_EVALUATED_BUDGET."""
    by_rank = {d["rank"]: d for d in documents}
    pairs = {p["key"]: p for p in plan["pairs"]}
    outcomes: dict[tuple[int, str], dict[str, Any]] = {}
    for link in plan["links"]:
        rank, variant = link["rank"], link["variant"]
        base = {"rank": rank, "variant": variant, "pair": link["pair"]}
        if link["pair"] is None:
            outcomes[(rank, variant)] = {**base, "status": NOT_APPLICABLE, "result": None}
            continue
        if executed is not None and link["pair"] not in executed:
            outcomes[(rank, variant)] = {**base, "status": NOT_EVALUATED_BUDGET, "result": None}
            continue
        response = responses.get(link["pair"])
        if response is None or response["state"] not in OBSERVED or response["final"] is None:
            state = None if response is None else response["state"]
            outcomes[(rank, variant)] = {
                **base,
                "status": OPERATIONAL_FAILURE,
                "registry_state": state,
                "result": None,
            }
            continue
        entry = by_rank[rank]
        a06 = entry["variants"][variant]["result"]
        upstream = {"classification": entry["classification"], "extraction": a06}
        pair = pairs[link["pair"]]
        # The pair's request must be exactly this variant's upstream request.
        rebuilt = _item(
            "check", rank, entry["candidate_id"], "summarization", entry["document"], upstream
        )
        require(rebuilt["request_sha256"] == pair["request_sha256"], "C1V3_A08_PAIR_MISMATCH")
        result, audit = evaluate_a08(
            response["final"],
            entry["document"],
            upstream,
            response["instant"],
            A08_VALIDATOR[variant],
        )
        outcomes[(rank, variant)] = {
            **base,
            "status": audit["status"],
            "registry_state": response["state"],
            "upstream_kind": entry["variants"][variant]["audit"]["upstream_kind"],
            "result": result,
            "audit": audit,
        }
    return outcomes


def incomplete(a06: dict[int, dict[str, dict[str, Any]]], a08_failures: int) -> bool:
    """E1 section 14: r1 INCOMPLETE with >=3 A06 operational failures or >=3 in A08."""
    failures = sum(1 for v in a06.values() if v["P"]["status"] == OPERATIONAL_FAILURE)
    return failures >= 3 or a08_failures >= 3

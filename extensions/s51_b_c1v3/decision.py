"""C1-v3 decision (E1 section 18, item 4): one human decision per phase, hash-bound.

A decision names exactly the requests of one phase, derived from sealed or retained
evidence, never typed by hand:

- `A06`: the 13 P13 requests (H1) with the sealed C1-v2 A05 upstream;
- `A08`: one request per distinct (document, request_sha256) pair produced by the
  offline variant step over the responses retained by the A06 phase;
- `A08_ISO`: the 7 P7 requests (H3) over the sealed C1-v2 A06 result.

It binds the frozen E1 (hash), the C1-v3 producer signature, the unchanged C1-v2
producer, the E23, the sealed C1-v2 batch, the GCP processing authorization and the
exact token preflight. A request above the per-call ceiling (4,096 input tokens, or
the 16,000-character S49 budget) is BLOCKED before any claim, with its exact size; it
is never trimmed. Pairs cut by an approved budget are A08_NOT_EVALUATED_BUDGET. Any
variant with a blocked or unevaluated pair is ineligible (E1 section 8). A blocked
request is an operational outcome (no response obtained), never a scientific rejection.
Usage, from the repository root with `PYTHONPATH=src:extensions:experimental`:

    python -m s51_b_c1v3.decision --phase A06|A08|A08_ISO --corpus <dir> \
        --corpus-sha256 <sha> --c1-batch <dir> --c1-ledger <db> --c0 <dir> \
        --gcp-authorization <json> --scope <json> --registry <dir> --expires-at <UTC> \
        [--a06-decision <json>] [--max-pairs N] --approved-by "<name>" \
        --reference <ref> --provenance "<text>" --output <json> \
        --tokenizer-runtime <dir> --model <gguf>

It never contacts the cloud, never sends a request and grants no session by itself.
"""

from __future__ import annotations

import argparse
import json
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from s37_gcp.config import Settings
from s37_gcp.protocol import request as base_request
from s39_p import storage
from s41_p.contracts import require
from s51_b_c1_diagnostic.authorization import RETENTION, batch_binding
from s51_b_c1_diagnostic.registry import Registry
from s51_b_c1_operational.driver import failure_code

from aries.classification.contracts import instant_from_json
from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint

from . import binding, phases, prompts
from . import scope as c1v3_scope
from .validation import VARIANTS

SCHEMA = "s51-c1v3-decision-v1"
PURPOSE = "S51_C1V3_E1_EXECUTION"
PHASES = ("A06", "A08", "A08_ISO")
RESULTS_SCOPE = "C1V3_EXPLORATORY_E23_DEVELOPMENT_SET"
BLOCKED_INPUT = "A08_BLOCKED_INPUT_LIMIT"
MAX_CHARACTERS = 16000
E1_PR1_CEILING = 52
# Derived from the implemented variants (E3): P accepted -> 1 pair; P rejected -> <= 2.
DERIVED_PAIRS_PER_DOCUMENT = 2
KEYS = {
    "schema",
    "kind",
    "phase",
    "approved_by",
    "reference",
    "provenance",
    "received_at",
    "expires_at",
    "revoked",
    "purpose",
    "e1_sha256",
    "producer_sha256",
    "c1v2_producer_sha256",
    "corpus_sha256",
    "c1_batch",
    "gcp_authorization_sha256",
    "token_preflight",
    "population",
    "scope_sha256",
    "a06_phase",
    "items",
    "blocked",
    "not_evaluated",
    "ineligible_variants",
    "groups",
    "max_sends_per_item",
    "max_total_tokens",
    "retention",
    "registry_directory",
    "results_scope",
    "retry",
    "fallback",
}
ITEM_KEYS = {
    "key",
    "rank",
    "candidate_id",
    "stage",
    "prompt",
    "request_sha256",
    "upstream_sha256",
    "variants",
    "prompt_tokens",
    "output_reserve_tokens",
}


def _text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def a08_entries(
    corpus: dict[str, Any], c1: dict[str, Any], a06_decision: dict[str, Any]
) -> list[dict[str, Any]]:
    """The offline step (E1 section 7.3) over the A06 responses the registry retained."""
    registry = Registry(a06_decision)
    entries = []
    states = {item["key"]: registry.state(item["key"]) for item in a06_decision["items"]}
    # The A08 phase starts only after every A06 item was attempted (E1 section 7).
    require("NOT_CLAIMED" not in states.values(), "C1V3_A06_PHASE_NOT_FINISHED")
    for item in a06_decision["items"]:
        state = states[item["key"]]
        final, instant = None, instant_from_json(a06_decision["received_at"])
        if state in phases.OBSERVED:
            folder = registry.root / "items" / item["key"]
            final = storage.unseal(folder / "response.json")["final"]
            instant = instant_from_json(storage.unseal(folder / "outcome.json")["started_at"])
        document, upstream, candidate = phases.sealed_document(corpus, c1, item["rank"], ("A05",))
        require(candidate == item["candidate_id"], "C1V3_A06_ITEM_MISMATCH")
        entries.append(
            {
                "rank": item["rank"],
                "candidate_id": candidate,
                "document": document,
                "classification": upstream["classification"],
                "registry_state": state,
                "variants": phases.a06_variants(state, final, document, upstream, instant),
            }
        )
    return entries


def size(item: dict[str, Any], preflight: Any) -> dict[str, Any]:
    """Exact input size of one request; `limit` names the first ceiling it violates."""
    payload = base_request(item["document"], Settings())
    payload["messages"] = item["request"]["messages"]
    characters = sum(len(m["content"]) for m in payload["messages"])
    try:
        evidence = preflight.check(payload, 0)
    except ContractError:
        raise ContractError("C1V3_TOKEN_PREFLIGHT_FAILED") from None
    tokens, reserve = evidence.get("prompt_tokens"), evidence.get("output_reserve_tokens")
    require(type(tokens) is int and tokens > 0, "C1V3_TOKEN_COUNT_INVALID")
    require(reserve == phases.OUTPUT_RESERVE_TOKENS, "C1V3_OUTPUT_RESERVE_MISMATCH")
    limits = []
    if tokens > phases.MAX_PROMPT_TOKENS:
        limits.append({"limit": "PROMPT_TOKENS", "maximum": phases.MAX_PROMPT_TOKENS})
    if characters > MAX_CHARACTERS:
        limits.append({"limit": "MESSAGE_CHARACTERS", "maximum": MAX_CHARACTERS})
    return {
        "prompt_tokens": tokens,
        "output_reserve_tokens": reserve,
        "characters": characters,
        "violated": limits,
    }


def _requests(
    phase: str,
    corpus: dict[str, Any],
    c1: dict[str, Any],
    a06_decision: dict[str, Any] | None,
) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    """Every candidate request of the phase, in execution order, with its document."""
    if phase == "A06":
        found = phases.a06_items(corpus, c1)
    elif phase == "A08_ISO":
        found = phases.a08_iso_items(corpus, c1)
    else:
        require(a06_decision is not None, "C1V3_A06_DECISION_REQUIRED")
        assert a06_decision is not None
        entries = a08_entries(corpus, c1, a06_decision)
        plan = phases.plan_a08(entries)
        require(plan["status"] == "READY", "C1V3_A08_PHASE_BLOCKED:" + ",".join(plan["blocked"]))
        # The derived ceiling holds under the verified invariants; any excess means a
        # broken invariant, so the phase stops for review instead of spending calls.
        require(
            all(n <= DERIVED_PAIRS_PER_DOCUMENT for n in plan["pairs_per_document"].values())
            and len(phases.P13) + plan["pairs_total"] <= E1_PR1_CEILING,
            "C1V3_DERIVED_CEILING_DIVERGENCE",
        )
        by_rank = {e["rank"]: e for e in entries}
        found = []
        for pair in plan["pairs"]:
            entry = by_rank[pair["rank"]]
            upstream = {
                "classification": entry["classification"],
                "extraction": entry["variants"][pair["variants"][0]]["result"],
            }
            found.append({**pair, "document": entry["document"], "upstream": upstream})
        variants = {e["rank"]: e["variants"] for e in entries}
        summary = {
            "a06_decision_sha256": fingerprint(a06_decision),
            "a06_states": {str(e["rank"]): e["registry_state"] for e in entries},
            "r1_incomplete_a06": phases.incomplete(variants, 0),
            "links": [
                {k: v for k, v in link.items() if k != "request_sha256"} for link in plan["links"]
            ],
            "pairs_per_document": {str(k): v for k, v in plan["pairs_per_document"].items()},
        }
        return _attach(found, "summarization"), summary
    return _attach(found, "extraction" if phase == "A06" else "summarization"), None


def _attach(found: list[dict[str, Any]], agent: str) -> list[dict[str, Any]]:
    for item in found:
        if "upstream" not in item:
            continue
        item["request"] = prompts.request(agent, item["document"], item["upstream"])
    return found


def derive(
    phase: str,
    corpus: dict[str, Any],
    c1: dict[str, Any],
    preflight: Any,
    *,
    a06_decision: dict[str, Any] | None = None,
    max_pairs: int | None = None,
) -> dict[str, Any]:
    """Items, blocked requests, budget cut and ineligible variants, all derived."""
    require(phase in PHASES, "C1V3_PHASE_UNKNOWN")
    found, a06_phase = _requests(phase, corpus, c1, a06_decision)
    items, blocked = [], []
    for candidate in found:
        stage = "A06" if phase == "A06" else "A08"
        if "request" not in candidate:
            document, upstream, _ = phases.sealed_document(
                corpus,
                c1,
                candidate["rank"],
                ("A05",) if phase == "A06" else ("A05", "A06"),
            )
            candidate.update(
                document=document,
                upstream=upstream,
                request=prompts.request(
                    "extraction" if phase == "A06" else "summarization", document, upstream
                ),
            )
        measured = size(candidate, preflight)
        variants = list(candidate.get("variants", []))
        record = {
            "key": candidate["key"],
            "rank": candidate["rank"],
            "candidate_id": candidate["candidate_id"],
            "stage": stage,
            "prompt": candidate["request"]["protocol"],
            "request_sha256": candidate["request_sha256"],
            "upstream_sha256": fingerprint(candidate["upstream"]),
            "variants": variants,
        }
        if measured["violated"]:
            # An A06 or A08-iso request above the ceiling stops the whole decision; an
            # A08 pair is recorded and never claimed.
            require(phase == "A08", f"C1V3_{phase}_INPUT_LIMIT")
            blocked.append({**record, "status": BLOCKED_INPUT, **measured})
            continue
        items.append(
            {
                **record,
                "prompt_tokens": measured["prompt_tokens"],
                "output_reserve_tokens": measured["output_reserve_tokens"],
            }
        )
    not_evaluated: list[dict[str, Any]] = []
    if max_pairs is not None:
        require(phase == "A08" and type(max_pairs) is int and max_pairs >= 0, "C1V3_BUDGET_INVALID")
        items, cut = items[:max_pairs], items[max_pairs:]
        not_evaluated = [
            {k: v for k, v in i.items() if k not in {"prompt_tokens", "output_reserve_tokens"}}
            | {"status": phases.NOT_EVALUATED_BUDGET}
            for i in cut
        ]
    lost = {v for entry in blocked + not_evaluated for v in entry["variants"]}
    return {
        "items": items,
        "blocked": blocked,
        "not_evaluated": not_evaluated,
        "ineligible_variants": [v for v in VARIANTS if v in lost],
        "a06_phase": a06_phase,
    }


def population(phase: str) -> list[int]:
    return list(phases.P7 if phase == "A08_ISO" else phases.P13)


def build(
    phase: str,
    corpus: dict[str, Any],
    c1: dict[str, Any],
    gcp_authorization: dict[str, Any],
    preflight: Any,
    *,
    registry: Path,
    approved_by: str,
    reference: str,
    provenance: str,
    expires_at: datetime,
    scope: dict[str, Any],
    a06_decision: dict[str, Any] | None = None,
    max_pairs: int | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    now = now or datetime.now(timezone.utc)
    binding.verify_preregistration()
    derived = derive(phase, corpus, c1, preflight, a06_decision=a06_decision, max_pairs=max_pairs)
    items = derived["items"]
    value = {
        "schema": SCHEMA,
        "kind": "HUMAN_DECISION",
        "phase": phase,
        "approved_by": approved_by,
        "reference": reference,
        "provenance": provenance,
        "received_at": now.isoformat(),
        "expires_at": expires_at.isoformat(),
        "revoked": False,
        "purpose": PURPOSE,
        "e1_sha256": binding.E1_SHA256,
        "producer_sha256": fingerprint(binding.implementation()),
        "c1v2_producer_sha256": binding.C1V2_PRODUCER_SHA256,
        "corpus_sha256": fingerprint(corpus),
        "c1_batch": batch_binding(c1),
        "gcp_authorization_sha256": fingerprint(gcp_authorization),
        "token_preflight": preflight.specification,
        "population": population(phase),
        "scope_sha256": fingerprint(scope),
        "a06_phase": derived["a06_phase"],
        "items": items,
        "blocked": derived["blocked"],
        "not_evaluated": derived["not_evaluated"],
        "ineligible_variants": derived["ineligible_variants"],
        "groups": phases.groups_of([i["key"] for i in items]),
        "max_sends_per_item": 1,
        "max_total_tokens": sum(i["prompt_tokens"] + i["output_reserve_tokens"] for i in items),
        "retention": RETENTION,
        "registry_directory": str(storage.private(registry)),
        "results_scope": RESULTS_SCOPE,
        "retry": 0,
        "fallback": False,
    }
    validate(
        value, corpus, c1, gcp_authorization, now, preflight, scope=scope, a06_decision=a06_decision
    )
    return value


def validate(
    value: dict[str, Any],
    corpus: dict[str, Any],
    c1: dict[str, Any],
    gcp_authorization: dict[str, Any],
    now: datetime,
    preflight: Any,
    *,
    scope: dict[str, Any],
    a06_decision: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Admit the decision only if it is exactly what the evidence derives, inside its
    C1-v3 execution scope; returns items."""
    require(isinstance(value, dict) and set(value) == KEYS, "C1V3_DECISION_INVALID")
    received = instant_from_json(value["received_at"])
    expires = instant_from_json(value["expires_at"])
    require(
        value["schema"] == SCHEMA
        and value["kind"] == "HUMAN_DECISION"
        and value["phase"] in PHASES
        and all(_text(value[k]) for k in ("approved_by", "reference", "provenance"))
        and value["reference"] != gcp_authorization["reference"]
        and value["revoked"] is False
        and received <= now < expires
        and expires <= instant_from_json(gcp_authorization["expires_at"])
        and value["purpose"] == PURPOSE
        and value["max_sends_per_item"] == 1
        and value["retry"] == 0
        and value["fallback"] is False
        and value["retention"] == RETENTION
        and value["results_scope"] == RESULTS_SCOPE
        and _text(value["registry_directory"])
        and isinstance(value["token_preflight"], dict)
        and value["population"] == population(value["phase"]),
        "C1V3_DECISION_INVALID",
    )
    require(value["e1_sha256"] == binding.verify_preregistration(), "C1V3_E1_CHANGED")
    require(
        value["producer_sha256"] == fingerprint(binding.implementation())
        and value["c1v2_producer_sha256"] == binding.verify_c1v2_producer(),
        "C1V3_PRODUCER_CHANGED",
    )
    require(
        value["corpus_sha256"] == fingerprint(corpus)
        and value["c1_batch"] == batch_binding(c1)
        and value["gcp_authorization_sha256"] == fingerprint(gcp_authorization)
        and value["token_preflight"] == preflight.specification,
        "C1V3_DECISION_BINDING_MISMATCH",
    )
    c1v3_scope.validate(scope, corpus, gcp_authorization, now)
    require(
        value["scope_sha256"] == fingerprint(scope)
        and expires <= instant_from_json(scope["expires_at"])
        and value["phase"] in scope["authorized_phases"]
        and len(value["items"]) <= scope["limits"]["phase_calls"][value["phase"]],
        "C1V3_DECISION_OUTSIDE_SCOPE",
    )
    if value["phase"] == "A08":
        require(
            a06_decision is not None
            and a06_decision.get("phase") == "A06"
            and (value["a06_phase"] or {}).get("a06_decision_sha256") == fingerprint(a06_decision),
            "C1V3_A06_DECISION_MISMATCH",
        )
    budget = len(value["items"]) if value["not_evaluated"] else None
    derived = derive(
        value["phase"], corpus, c1, preflight, a06_decision=a06_decision, max_pairs=budget
    )
    items = value["items"]
    require(
        isinstance(items, list)
        and all(isinstance(i, dict) and set(i) == ITEM_KEYS for i in items)
        and items == derived["items"]
        and value["blocked"] == derived["blocked"]
        and value["not_evaluated"] == derived["not_evaluated"]
        and value["ineligible_variants"] == derived["ineligible_variants"]
        and value["a06_phase"] == derived["a06_phase"]
        and len({i["key"] for i in items}) == len(items)
        and value["max_total_tokens"]
        == sum(i["prompt_tokens"] + i["output_reserve_tokens"] for i in items),
        "C1V3_ITEMS_MISMATCH",
    )
    groups = value["groups"]
    require(
        groups == phases.groups_of([i["key"] for i in items]) and (bool(groups) or not items),
        "C1V3_GROUPS_INVALID",
    )
    return deepcopy(items)


def rebuild(
    value: dict[str, Any],
    corpus: dict[str, Any],
    c1: dict[str, Any],
    item: dict[str, Any],
    a06_decision: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], Any, dict[str, Any], dict[str, Any]]:
    """The exact authorized request of one item; any divergence refuses it."""
    phase = value["phase"]
    if phase == "A08":
        require(a06_decision is not None, "C1V3_A06_DECISION_REQUIRED")
        assert a06_decision is not None
        entry = next(e for e in a08_entries(corpus, c1, a06_decision) if e["rank"] == item["rank"])
        outcome = entry["variants"][item["variants"][0]]
        require(outcome["result"] is not None, "C1V3_REQUEST_REBUILD_MISMATCH")
        document = entry["document"]
        upstream = {"classification": entry["classification"], "extraction": outcome["result"]}
    else:
        stages = ("A05",) if phase == "A06" else ("A05", "A06")
        document, upstream, _ = phases.sealed_document(corpus, c1, item["rank"], stages)
    agent = "extraction" if phase == "A06" else "summarization"
    stage_request = prompts.request(agent, document, upstream)
    payload = prompts.payload(stage_request, document)
    require(
        prompts.request_sha256(payload) == item["request_sha256"]
        and fingerprint(upstream) == item["upstream_sha256"],
        "C1V3_REQUEST_REBUILD_MISMATCH",
    )
    return stage_request, document, payload, upstream


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="C1-v3 phase decision (no cloud)")
    parser.add_argument("--phase", choices=PHASES, required=True)
    parser.add_argument("--corpus", type=Path, required=True)
    parser.add_argument("--corpus-sha256", required=True)
    parser.add_argument("--c1-batch", type=Path, required=True)
    parser.add_argument("--c1-ledger", type=Path, required=True)
    parser.add_argument("--c0", type=Path, required=True)
    parser.add_argument("--gcp-authorization", type=Path, required=True)
    parser.add_argument("--registry", type=Path, required=True)
    parser.add_argument("--expires-at", required=True)
    parser.add_argument("--a06-decision", type=Path, default=None)
    parser.add_argument("--scope", type=Path, required=True)
    parser.add_argument("--max-pairs", type=int, default=None)
    parser.add_argument("--approved-by", required=True)
    parser.add_argument("--reference", required=True)
    parser.add_argument("--provenance", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--tokenizer-runtime", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    a = parser.parse_args(argv)
    from s49.generative_tokens import LlamaCppTokenCounter
    from s49.token_preflight import Preflight, contract
    from s51_a.corpus import reopen as reopen_corpus
    from s51_b.adapter import reopen_deterministic
    from s51_b_c1_diagnostic.session import reopen_c1

    try:
        output = storage.private(a.output)
        require(not output.exists(), "OUTPUT_MUST_BE_NEW_AND_INDEPENDENT")
        corpus = reopen_corpus(storage.private(a.corpus))
        require(fingerprint(corpus) == a.corpus_sha256, "C1V3_CORPUS_CHANGED")
        c1 = reopen_c1(storage.private(a.c1_batch), storage.private(a.c1_ledger), corpus)
        phases.verify_populations(c1, reopen_deterministic(storage.private(a.c0)))
        counter = LlamaCppTokenCounter(a.tokenizer_runtime, a.model)
        preflight = Preflight(contract(counter.identity, exact=True), counter)
        a06 = storage.unseal(storage.private(a.a06_decision)) if a.a06_decision else None
        value = build(
            a.phase,
            corpus,
            c1,
            storage.unseal(storage.private(a.gcp_authorization)),
            preflight,
            registry=a.registry,
            approved_by=a.approved_by,
            reference=a.reference,
            provenance=a.provenance,
            expires_at=instant_from_json(a.expires_at),
            scope=storage.unseal(storage.private(a.scope)),
            a06_decision=a06,
            max_pairs=a.max_pairs,
        )
        storage.save(output, value)
    except (ContractError, OSError, ValueError, KeyError) as error:
        print(json.dumps({"status": "FAIL", "code": failure_code(error, "C1V3_DECISION_FAILED")}))
        return 2
    print(
        json.dumps(
            {
                "status": "C1V3_DECISION_WRITTEN",
                "phase": value["phase"],
                "decision_sha256": fingerprint(value),
                "items": len(value["items"]),
                "groups": value["groups"],
                "blocked": [b["key"] for b in value["blocked"]],
                "not_evaluated": [n["key"] for n in value["not_evaluated"]],
                "ineligible_variants": value["ineligible_variants"],
                "generation_authorized_by_this_command": False,
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

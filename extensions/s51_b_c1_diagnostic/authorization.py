"""F diagnostic authorization: exactly the failed C1-v2 requests, grouped, sent once.

The items are never typed by hand: they are derived from the sealed C1-v2 batch,
reopened through its canonical validator, and each request is rebuilt as in F0
(`c1v2_protocol.request` + `s49.protocol.http_payload`) and must match its sealed
`request_sha256`. A human approves the list, the grouping into sessions of three, the
local private retention of each raw response and the validity, by running `main`
with their own name and provenance after reviewing them. Usage, from the repository
root with `PYTHONPATH=src:extensions:experimental`:

    python -m s51_b_c1_diagnostic.authorization --corpus <dir> --corpus-sha256 <sha> \
        --c1-batch <dir> --c1-ledger <db> --gcp-authorization <json> \
        --groups "r02-A05,r04-A06,r10-A06;..." --registry <dir> --expires-at <UTC> \
        --approved-by "<name>" --reference <ref> --provenance "<text>" \
        --output <json> --tokenizer-runtime <dir> --model <gguf>

It never contacts the cloud, never sends a request and grants no session by itself:
each session still needs its own hash-bound execution decision (campaign assembler).
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from s39_p import storage
from s41_p.contracts import require
from s49.protocol import http_payload
from s49.token_preflight import Preflight
from s51_a.corpus import reopen as reopen_corpus
from s51_b_c1.authorization import _selected
from s51_b_c1.c1v2_protocol import request as c1v2_request
from s51_b_c1.gcp_resumability import reopen_gcp_live_resumable
from s51_b_c1.runner import AGENTS, _preflight_values
from s51_b_c1_operational.driver import failure_code

from aries.classification.contracts import instant_from_json
from aries.contracts import ContractError
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint

from .binding import producer_sha256

SCHEMA = "s51-c1v2-f-diagnostic-authorization-v1"
PURPOSE = "S51_C1V2_F_DIAGNOSTIC_REPRODUCTION"
RESULTS_SCOPE = "DIAGNOSTIC_ONLY_EXCLUDED_FROM_C1V2_DENOMINATORS"
# Local and private only; the remote side keeps the C1 GCP_RETENTION (nothing stored).
RETENTION = {
    "raw_final": "LOCAL_PRIVATE_EXCLUSIVE_0600",
    "usage_and_duration": "LOCAL_PRIVATE_EXCLUSIVE_0600",
    "remote": "NONE",
    "git": "EXCLUDED",
}
STAGES = ("A05", "A06", "A08")
FAILED = ("INVALID_RESPONSE", "OPERATIONAL_ERROR")
# S42 supervises exactly three inputs per session (`INPUT_COUNT`) and S41/S49 allow
# at most three calls: one session per group of three items.
GROUP_SIZE = 3
KEYS = {
    "schema",
    "kind",
    "approved_by",
    "reference",
    "provenance",
    "received_at",
    "expires_at",
    "revoked",
    "purpose",
    "producer_sha256",
    "corpus_sha256",
    "c1_batch",
    "gcp_authorization_sha256",
    "token_preflight",
    "items",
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
    "sealed_status",
    "sealed_reason",
    "request_sha256",
    "prompt_tokens",
    "output_reserve_tokens",
}


def item_key(rank: int, stage: str) -> str:
    return f"r{rank:02d}-{stage}"


def batch_binding(c1: dict[str, Any]) -> dict[str, Any]:
    """The sealed C1-v2 batch the items come from; F reads it and never writes it."""
    return {
        "status": c1["status"],
        "documents": len(c1["checkpoints"]),
        "manifest_sha256": fingerprint(c1["manifest"]),
        "final_checkpoint_sha256": fingerprint(c1["checkpoints"][-1]),
    }


def failed_items(corpus: dict[str, Any], c1: dict[str, Any]) -> list[dict[str, Any]]:
    """Every sent-or-claimed request that failed, in rank order (one per document at most:
    after a failure the successors were SKIPPED and never had a request)."""
    selected = _selected(corpus)
    require(
        c1["status"] == "COMPLETE" and len(c1["checkpoints"]) == len(selected),
        "F_C1_BATCH_NOT_COMPLETE",
    )
    items: list[dict[str, Any]] = []
    for rank, checkpoint in enumerate(c1["checkpoints"], 1):
        result = checkpoint["result"]
        for stage in STAGES:
            sealed = result["stages"][stage]
            if sealed["status"] in FAILED:
                require(isinstance(sealed["request_sha256"], str), "F_SEALED_REQUEST_MISSING")
                items.append(
                    {
                        "key": item_key(rank, stage),
                        "rank": rank,
                        "candidate_id": result["candidate_id"],
                        "stage": stage,
                        "sealed_status": sealed["status"],
                        "sealed_reason": sealed["reason"],
                        "request_sha256": sealed["request_sha256"],
                    }
                )
                break
    return items


def rebuild(
    corpus: dict[str, Any], c1: dict[str, Any], rank: int, stage: str
) -> tuple[dict[str, Any], PreparedDocument, dict[str, Any], dict[str, Any]]:
    """F0: the exact sealed request, with the sealed upstream results; never a new one."""
    row = _selected(corpus)[rank - 1]
    result = c1["checkpoints"][rank - 1]["result"]
    document = PreparedDocument.from_mapping(row["prepared"])
    require(
        document.output_sha256 == result["prepared_sha256"]
        and row["candidate"]["example_id"] == result["candidate_id"],
        "F_PREPARED_DOCUMENT_MISMATCH",
    )
    upstream: dict[str, Any] = {}
    for previous in STAGES[: STAGES.index(stage)]:
        sealed = result["stages"][previous]
        require(sealed["status"] == "SUCCEEDED", "F_UPSTREAM_NOT_SEALED")
        upstream["classification" if previous == "A05" else "extraction"] = sealed["result"]
    stage_request = c1v2_request(AGENTS[stage], document, {"chunks": []}, dict(upstream))
    payload = http_payload(stage_request, document)
    require(
        fingerprint(payload) == result["stages"][stage]["request_sha256"],
        "F_REQUEST_REBUILD_MISMATCH",
    )
    return stage_request, document, payload, upstream


def _token_values(preflight: Preflight, payload: dict[str, Any]) -> tuple[int, int]:
    try:
        return _preflight_values(preflight.check(payload, 0))
    except ContractError:
        raise ContractError("F_TOKEN_PREFLIGHT_FAILED") from None


def build(
    corpus: dict[str, Any],
    c1: dict[str, Any],
    gcp_authorization: dict[str, Any],
    preflight: Preflight,
    *,
    groups: list[list[str]],
    registry: Path,
    approved_by: str,
    reference: str,
    provenance: str,
    expires_at: datetime,
    now: datetime | None = None,
) -> dict[str, Any]:
    now = now or datetime.now(timezone.utc)
    items = failed_items(corpus, c1)
    for item in items:
        _, _, payload, _ = rebuild(corpus, c1, item["rank"], item["stage"])
        item["prompt_tokens"], item["output_reserve_tokens"] = _token_values(preflight, payload)
    value = {
        "schema": SCHEMA,
        "kind": "HUMAN_DECISION",
        "approved_by": approved_by,
        "reference": reference,
        "provenance": provenance,
        "received_at": now.isoformat(),
        "expires_at": expires_at.isoformat(),
        "revoked": False,
        "purpose": PURPOSE,
        "producer_sha256": producer_sha256(),
        "corpus_sha256": fingerprint(corpus),
        "c1_batch": batch_binding(c1),
        "gcp_authorization_sha256": fingerprint(gcp_authorization),
        "token_preflight": preflight.specification,
        "items": items,
        "groups": groups,
        "max_sends_per_item": 1,
        "max_total_tokens": sum(i["prompt_tokens"] + i["output_reserve_tokens"] for i in items),
        "retention": RETENTION,
        "registry_directory": str(storage.private(registry)),
        "results_scope": RESULTS_SCOPE,
        "retry": 0,
        "fallback": False,
    }
    validate(value, corpus, c1, gcp_authorization, now)
    return value


def _text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def validate(
    value: dict[str, Any],
    corpus: dict[str, Any],
    c1: dict[str, Any],
    gcp_authorization: dict[str, Any],
    now: datetime,
) -> list[dict[str, Any]]:
    """Admit the decision only if it names exactly the sealed failures; returns items."""
    require(isinstance(value, dict) and set(value) == KEYS, "F_AUTHORIZATION_INVALID")
    received = instant_from_json(value["received_at"])
    expires = instant_from_json(value["expires_at"])
    require(
        value["schema"] == SCHEMA
        and value["kind"] == "HUMAN_DECISION"
        and all(_text(value[k]) for k in ("approved_by", "reference", "provenance"))
        and value["reference"] != gcp_authorization["reference"]
        and value["revoked"] is False
        and received <= now < expires
        # Never outlive the GCP processing scope it relies on.
        and expires <= instant_from_json(gcp_authorization["expires_at"])
        and value["purpose"] == PURPOSE
        and value["max_sends_per_item"] == 1
        and value["retry"] == 0
        and value["fallback"] is False
        and value["retention"] == RETENTION
        and value["results_scope"] == RESULTS_SCOPE
        and _text(value["registry_directory"])
        and isinstance(value["token_preflight"], dict),
        "F_AUTHORIZATION_INVALID",
    )
    require(value["producer_sha256"] == producer_sha256(), "F_PRODUCER_CHANGED")
    require(
        value["corpus_sha256"] == fingerprint(corpus)
        and value["c1_batch"] == batch_binding(c1)
        and value["gcp_authorization_sha256"] == fingerprint(gcp_authorization),
        "F_AUTHORIZATION_BINDING_MISMATCH",
    )
    items = value["items"]
    require(
        isinstance(items, list)
        and all(isinstance(i, dict) and set(i) == ITEM_KEYS for i in items)
        and [
            {k: i[k] for k in ITEM_KEYS - {"prompt_tokens", "output_reserve_tokens"}} for i in items
        ]
        == failed_items(corpus, c1)
        and all(
            type(i[k]) is int and i[k] > 0
            for i in items
            for k in ("prompt_tokens", "output_reserve_tokens")
        )
        and value["max_total_tokens"]
        == sum(i["prompt_tokens"] + i["output_reserve_tokens"] for i in items),
        "F_ITEMS_MISMATCH",
    )
    groups = value["groups"]
    keys = [i["key"] for i in items]
    flat = [key for group in groups for key in group] if isinstance(groups, list) else []
    require(
        isinstance(groups, list)
        and bool(groups)
        and all(isinstance(g, list) and len(g) == GROUP_SIZE for g in groups)
        and sorted(flat) == sorted(keys)
        and len(set(flat)) == len(flat),
        "F_GROUPS_INVALID",
    )
    for item in items:
        rebuild(corpus, c1, item["rank"], item["stage"])
    return list(items)


def parse_groups(text: str) -> list[list[str]]:
    return [[key.strip() for key in group.split(",")] for group in text.split(";")]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="F diagnostic authorization (offline)")
    for name in ("corpus", "c1-batch", "c1-ledger", "gcp-authorization", "registry", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    for name in ("corpus-sha256", "groups", "expires-at", "approved-by", "reference"):
        parser.add_argument(f"--{name}", required=True)
    parser.add_argument("--provenance", required=True)
    parser.add_argument("--tokenizer-runtime", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    a = parser.parse_args(argv)
    from s49.generative_tokens import LlamaCppTokenCounter
    from s49.token_preflight import contract

    try:
        corpus = reopen_corpus(storage.private(a.corpus))
        require(fingerprint(corpus) == a.corpus_sha256, "F_CORPUS_IDENTITY_MISMATCH")
        c1 = reopen_gcp_live_resumable(
            storage.private(a.c1_batch), storage.private(a.c1_ledger), corpus
        )
        counter = LlamaCppTokenCounter(a.tokenizer_runtime, a.model)
        value = build(
            corpus,
            c1,
            storage.unseal(storage.private(a.gcp_authorization)),
            Preflight(contract(counter.identity, exact=True), counter),
            groups=parse_groups(a.groups),
            registry=a.registry,
            approved_by=a.approved_by,
            reference=a.reference,
            provenance=a.provenance,
            expires_at=instant_from_json(a.expires_at),
        )
        storage.save(storage.private(a.output), value)
    except (ContractError, OSError, ValueError, KeyError) as error:
        print(json.dumps({"status": "FAIL", "code": failure_code(error, "F_AUTHORIZE_FAILED")}))
        return 2
    print(
        json.dumps(
            {
                "status": "F_AUTHORIZATION_WRITTEN",
                "authorization_sha256": fingerprint(value),
                "items": [i["key"] for i in value["items"]],
                "groups": value["groups"],
                "max_total_tokens": value["max_total_tokens"],
                "generation_authorized_by_this_command": False,
            },
            indent=1,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

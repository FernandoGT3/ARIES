"""Rights-bound authored-input projection; never an operational approval."""

from datetime import datetime, timezone
from typing import Any

from s48.governance import verify_snapshot
from s48.retrieval import verify_index

from aries.classification.contracts import instant_from_json, object_fields
from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint

from .retrieval_strategy import validate as validate_strategy

SCHEMA = "p0-b2-governed-live-projection-v1"
RIGHTS_SCHEMA = "p0-b2-live-rights-v1"


def _right(value: dict[str, Any], artifact: str, destination: str) -> str:
    object_fields(
        value,
        {
            "schema",
            "artifact_sha256",
            "origin",
            "kind",
            "operations",
            "destination",
            "valid_until",
            "revoked",
            "decision_reference",
        },
    )
    operations = object_fields(value["operations"], {"PROCESS_LIVE", "TRANSMIT"})
    if (
        value["schema"] != RIGHTS_SCHEMA
        or value["artifact_sha256"] != artifact
        or value["origin"] != "NEW_AUTHOR_FIXTURE"
        or value["kind"] not in {"TEST_ONLY", "HUMAN_DECISION"}
        or operations != {"PROCESS_LIVE": True, "TRANSMIT": True}
        or value["destination"] != destination
        or not isinstance(destination, str)
        or not destination.strip()
        or value["revoked"] is not False
        or instant_from_json(value["valid_until"]) <= datetime.now(timezone.utc)
        or not isinstance(value["decision_reference"], str)
        or not value["decision_reference"].strip()
    ):
        raise ContractError("P0_B2_LIVE_RIGHTS_REQUIRED")
    kind = value["kind"]
    if not isinstance(kind, str):
        raise ContractError("P0_B2_LIVE_RIGHTS_REQUIRED")
    return kind


def build(
    snapshot: dict[str, Any],
    index: dict[str, Any],
    strategy: dict[str, Any],
    primary_rights: dict[str, Any],
    context_rights: list[dict[str, Any]],
    destination: str,
) -> dict[str, Any]:
    verify_snapshot(snapshot)
    verify_index(index)
    validate_strategy(strategy, index)
    kinds = [_right(primary_rights, fingerprint(snapshot), destination)]
    if len(context_rights) != len(index["sources"]):
        raise ContractError("P0_B2_CONTEXT_RIGHTS_COVERAGE")
    for right, source in zip(context_rights, index["sources"], strict=True):
        kinds.append(_right(right, fingerprint(source), destination))
    by_prepared = {
        source["prepared"]["prepared_id"]: fingerprint(right)
        for source, right in zip(index["sources"], context_rights, strict=True)
    }
    chunk_rights = [
        {
            "chunk_id": chunk["chunk_id"],
            "chunk_sha256": fingerprint(chunk),
            "prepared_id": chunk["prepared_id"],
            "rights_sha256": by_prepared[chunk["prepared_id"]],
        }
        for chunk in index["chunks"]
    ]
    value = {
        "schema": SCHEMA,
        "snapshot_sha256": fingerprint(snapshot),
        "index_sha256": index["index_sha256"],
        "strategy_sha256": strategy["sha256"],
        "destination": destination,
        "primary_rights": primary_rights,
        "primary_rights_sha256": fingerprint(primary_rights),
        "context_rights": context_rights,
        "context_rights_sha256": [fingerprint(item) for item in context_rights],
        "chunk_rights": chunk_rights,
        "rights_kind": "HUMAN_DECISION" if set(kinds) == {"HUMAN_DECISION"} else "TEST_ONLY",
        "operational_approval": False,
        "execution_authorization": False,
        "scientific_evaluation": "NOT_PERFORMED",
    }
    return {**value, "sha256": fingerprint(value)}


def validate(
    value: dict[str, Any],
    snapshot: dict[str, Any],
    index: dict[str, Any],
    strategy: dict[str, Any],
) -> None:
    object_fields(
        value,
        {
            "schema",
            "snapshot_sha256",
            "index_sha256",
            "strategy_sha256",
            "destination",
            "primary_rights",
            "primary_rights_sha256",
            "context_rights",
            "context_rights_sha256",
            "chunk_rights",
            "rights_kind",
            "operational_approval",
            "execution_authorization",
            "scientific_evaluation",
            "sha256",
        },
    )
    unsigned = {key: item for key, item in value.items() if key != "sha256"}
    kinds = [_right(value["primary_rights"], fingerprint(snapshot), value["destination"])]
    if len(value["context_rights"]) != len(index["sources"]):
        raise ContractError("P0_B2_CONTEXT_RIGHTS_COVERAGE")
    for right, source in zip(value["context_rights"], index["sources"], strict=True):
        kinds.append(_right(right, fingerprint(source), value["destination"]))
    by_prepared = {
        source["prepared"]["prepared_id"]: fingerprint(right)
        for source, right in zip(index["sources"], value["context_rights"], strict=True)
    }
    chunk_rights = [
        {
            "chunk_id": chunk["chunk_id"],
            "chunk_sha256": fingerprint(chunk),
            "prepared_id": chunk["prepared_id"],
            "rights_sha256": by_prepared[chunk["prepared_id"]],
        }
        for chunk in index["chunks"]
    ]
    if (
        value["schema"] != SCHEMA
        or value["snapshot_sha256"] != fingerprint(snapshot)
        or value["index_sha256"] != index["index_sha256"]
        or value["strategy_sha256"] != strategy["sha256"]
        or value["primary_rights_sha256"] != fingerprint(value["primary_rights"])
        or value["context_rights_sha256"] != [fingerprint(item) for item in value["context_rights"]]
        or value["chunk_rights"] != chunk_rights
        or value["rights_kind"]
        != ("HUMAN_DECISION" if set(kinds) == {"HUMAN_DECISION"} else "TEST_ONLY")
        or value["rights_kind"] not in {"TEST_ONLY", "HUMAN_DECISION"}
        or value["operational_approval"] is not False
        or value["execution_authorization"] is not False
        or value["scientific_evaluation"] != "NOT_PERFORMED"
        or value["sha256"] != fingerprint(unsigned)
    ):
        raise ContractError("P0_B2_PROJECTION_MISMATCH")

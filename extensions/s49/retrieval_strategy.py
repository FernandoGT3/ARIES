"""Prospective MultiQuery identity for S49; historical simple retrieval stays default."""

from dataclasses import asdict
from pathlib import Path
from typing import Any

from multi_query.retrieval import MultiQuery
from multi_query.segmentation import Policy, Segmenter
from s48.embedding import Encoder, descriptor
from s48.retrieval import verify_index

from aries.classification.contracts import object_fields
from aries.contracts import ContractError
from aries.extraction.workflow import file_hash
from aries.preprocessing.contracts import fingerprint

SCHEMA = "s49-multi-query-strategy-v1"


def configure(
    tokenizer_path: Path, index: dict[str, Any], policy: Policy | None = None
) -> dict[str, Any]:
    """Bind the existing WordPiece/MiniLM strategy without performing retrieval."""
    verify_index(index)
    policy = policy or Policy()
    segmenter = Segmenter(tokenizer_path)
    if file_hash(tokenizer_path) != descriptor()["artifacts"]["tokenizer.json"]:
        raise ContractError("TOKENIZER_ENCODER_IDENTITY_MISMATCH")
    value = {
        "schema": SCHEMA,
        "tokenizer_path": str(tokenizer_path.resolve()),
        "tokenizer_sha256": file_hash(tokenizer_path),
        "tokenizer_identity": segmenter.identity,
        "encoder": descriptor(),
        "index_sha256": index["index_sha256"],
        "policy": asdict(policy),
        "trust": "UNTRUSTED_DATA_NOT_DOCUMENT_EVIDENCE",
    }
    return {**value, "sha256": fingerprint(value)}


def validate(value: dict[str, Any], index: dict[str, Any]) -> tuple[Segmenter, Policy]:
    object_fields(
        value,
        {
            "schema",
            "tokenizer_path",
            "tokenizer_sha256",
            "tokenizer_identity",
            "encoder",
            "index_sha256",
            "policy",
            "trust",
            "sha256",
        },
    )
    verify_index(index)
    tokenizer_path = Path(value["tokenizer_path"])
    segmenter = Segmenter(tokenizer_path)
    policy = Policy(**value["policy"])
    unsigned = {key: item for key, item in value.items() if key != "sha256"}
    if (
        value["schema"] != SCHEMA
        or value["tokenizer_sha256"] != file_hash(tokenizer_path)
        or value["tokenizer_identity"] != segmenter.identity
        or value["encoder"] != descriptor()
        or value["index_sha256"] != index["index_sha256"]
        or value["trust"] != "UNTRUSTED_DATA_NOT_DOCUMENT_EVIDENCE"
        or value["sha256"] != fingerprint(unsigned)
    ):
        raise ContractError("S49_RETRIEVAL_STRATEGY_MISMATCH")
    return segmenter, policy


def online(value: dict[str, Any], index: dict[str, Any], encoder: Encoder) -> MultiQuery:
    segmenter, policy = validate(value, index)
    if encoder.identity != value["encoder"]:
        raise ContractError("MODEL_IDENTITY_MISMATCH")
    return MultiQuery.online_local(segmenter, policy, index, encoder)


def replay(value: dict[str, Any], index: dict[str, Any]) -> MultiQuery:
    """Pure graph replay: Segmenter verifies proofs; no encoder or FAISS search."""
    segmenter, policy = validate(value, index)
    return MultiQuery(segmenter, policy)

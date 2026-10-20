"""Budgeted, literal context with independently verified S42 FAISS references."""

from dataclasses import asdict, dataclass
from typing import Any

from s42_m.retrieval import METHOD, knowledge, validate

from aries.contracts import ContractError
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint


@dataclass(frozen=True)
class ContextOptions:
    enabled: bool = True
    max_chunks: int = 3
    max_characters: int = 1200

    def __post_init__(self) -> None:
        if (
            type(self.enabled) is not bool
            or type(self.max_chunks) is not int
            or not 0 <= self.max_chunks <= 3
            or type(self.max_characters) is not int
            or not 0 <= self.max_characters <= 4000
        ):
            raise ContractError("INVALID_CONTEXT_BUDGET")


def construct(
    prepared: PreparedDocument, retrieved: dict[str, Any] | None, options: ContextOptions
) -> dict[str, Any]:
    kb = knowledge()
    if kb["rights"] != "AUTHOR_TEST_FIXTURE: internal offline engineering use only":
        raise ContractError("CONTEXT_RIGHTS_NOT_ALLOWED")
    if options.enabled:
        if retrieved is None:
            raise ContractError("CONTEXT_UNAVAILABLE")
        validate(retrieved, prepared)
        candidates = retrieved["hits"]
    else:
        if retrieved is not None:
            raise ContractError("DISABLED_CONTEXT_HAS_RETRIEVAL")
        candidates = []
    chunks: list[dict[str, Any]] = []
    used = 0
    for hit in candidates:
        if len(chunks) == options.max_chunks:
            break
        if used + len(hit["text"]) > options.max_characters:
            continue  # Never truncate a quote or remove a negation to fit.
        chunks.append(
            {**hit, "sha256": fingerprint(hit), "version": kb["version"], "rights": kb["rights"]}
        )
        used += len(hit["text"])
    value = {
        "version": "s43-context-v1",
        "options": asdict(options),
        "prepared_id": prepared.prepared_id,
        "prepared_sha256": prepared.output_sha256,
        "retriever": METHOD,
        "context_base_sha256": fingerprint(kb),
        "retrieved": retrieved,
        "chunks": chunks,
        "characters": used,
        "trust": "UNTRUSTED_DATA_NOT_DOCUMENT_EVIDENCE",
    }
    return {**value, "sha256": fingerprint(value)}


def verify(value: dict[str, Any], prepared: PreparedDocument, options: ContextOptions) -> None:
    if value != construct(prepared, value["retrieved"], options):
        raise ContractError("CONTEXT_IDENTITY_OR_BUDGET_MISMATCH")

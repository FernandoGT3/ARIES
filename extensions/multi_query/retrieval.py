"""S48 per-segment proofs, normalized RRF and a separate context contract."""

from dataclasses import asdict
from fractions import Fraction
from typing import Any

from s43_m.context import ContextOptions
from s48.embedding import Encoder
from s48.retrieval import SemanticRetriever, verify_index, verify_retrieval

from aries.contracts import ContractError
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint

from . import SCHEMA
from .segmentation import Policy, Segmenter, projection


def aggregate(queries: list[dict[str, Any]], policy: Policy) -> list[dict[str, Any]]:
    # Identical query text has one vote, but every occurrence retains its own proof.
    unique: dict[str, dict[str, Any]] = {}
    for query in queries:
        unique.setdefault(query["segment"]["text_sha256"], query)
    scores: dict[str, Fraction] = {}
    hits: dict[str, dict[str, Any]] = {}
    for query in unique.values():
        for hit in query["retrieval"]["hits"]:
            key = hit["chunk_id"]
            scores[key] = scores.get(key, Fraction()) + Fraction(1, policy.rrf_k + hit["rank"])
            hits[key] = hit
    ordered = sorted(scores, key=lambda key: (-scores[key], key))[: policy.max_hits]
    result = []
    for position, key in enumerate(ordered):
        origins = [
            {"segment_id": q["segment"]["segment_id"], "rank": h["rank"], "score": h["score"]}
            for q in queries
            for h in q["retrieval"]["hits"]
            if h["chunk_id"] == key
        ]
        value = {k: v for k, v in hits[key].items() if k not in {"rank", "score"}}
        score = scores[key] / max(1, len(unique))
        result.append(
            {
                **value,
                "rank": position + 1,
                "fusion_score": [score.numerator, score.denominator],
                "origins": origins,
            }
        )
    return result


class MultiQuery:
    def __init__(
        self, segmenter: Segmenter, policy: Policy, search: SemanticRetriever | None = None
    ) -> None:
        self.segmenter, self.policy, self.search = segmenter, policy, search
        self.failure: dict[str, Any] | None = None

    @classmethod
    def online_local(
        cls, segmenter: Segmenter, policy: Policy, index: dict[str, Any], encoder: Encoder
    ) -> "MultiQuery":
        # One existing S48 FAISS instance, reused for every segment; no new index.
        return cls(segmenter, policy, SemanticRetriever(index, encoder, policy.top_k))

    def retrieve(self, document: PreparedDocument) -> dict[str, Any]:
        if self.search is None:
            raise ContractError("REOPEN_CANNOT_RETRIEVE")
        queries = []
        phase = "SEGMENTATION"
        segment_order = None
        try:
            segments = self.segmenter.split(document, self.policy)
            for segment in segments:
                phase = "RETRIEVAL"
                segment_order = segment["order"]
                queries.append(
                    {
                        "segment": segment,
                        "retrieval": self.search.retrieve(projection(document, segment)),
                    }
                )
        except Exception as error:
            allowed = {
                "QUERY_CHARACTER_BUDGET",
                "QUERY_SEGMENT_OR_TOKEN_BUDGET",
                "QUERY_SEGMENT_NO_PROGRESS",
                "EMBEDDING_TOKEN_BUDGET",
            }
            self.failure = {
                "code": str(error)
                if isinstance(error, ContractError) and str(error) in allowed
                else "SEGMENT_RETRIEVAL_FAILED",
                "completed_queries": len(queries),
                "phase": phase,
                "failed_segment_order": segment_order,
                "partial_results_used": False,
            }
            raise
        value = {
            "schema": SCHEMA,
            "policy": asdict(self.policy),
            "index_sha256": self.search.index["index_sha256"],
            "queries": queries,
            "hits": aggregate(queries, self.policy),
        }
        return {**value, "sha256": fingerprint(value)}

    def verify(self, value: dict[str, Any], index: dict[str, Any], doc: PreparedDocument) -> None:
        verify_index(index)
        segments = self.segmenter.split(doc, self.policy)
        if (
            set(value) != {"schema", "policy", "index_sha256", "queries", "hits", "sha256"}
            or value["schema"] != SCHEMA
            or value["policy"] != asdict(self.policy)
            or value["index_sha256"] != index["index_sha256"]
            or value["sha256"] != fingerprint({k: v for k, v in value.items() if k != "sha256"})
        ):
            raise ContractError("MULTI_QUERY_IDENTITY")
        queries = value["queries"]
        if len(queries) != len(segments):
            raise ContractError("SEGMENT_COVERAGE_MISMATCH")
        for query, segment in zip(queries, segments, strict=True):
            if (
                set(query) != {"segment", "retrieval"}
                or query["segment"] != segment
                or query["retrieval"]["top_k"] != self.policy.top_k
            ):
                raise ContractError("SEGMENT_PROVENANCE_MISMATCH")
            verify_retrieval(query["retrieval"], index, projection(doc, segment))
        if value["hits"] != aggregate(queries, self.policy):
            raise ContractError("FUSION_PROOF_MISMATCH")

    def context(
        self,
        retrieved: dict[str, Any] | None,
        index: dict[str, Any],
        document: PreparedDocument,
        options: ContextOptions,
    ) -> dict[str, Any]:
        if options.enabled:
            if retrieved is None:
                raise ContractError("CONTEXT_UNAVAILABLE")
            self.verify(retrieved, index, document)
            candidates = retrieved["hits"]
        else:
            if retrieved is not None:
                raise ContractError("DISABLED_CONTEXT_HAS_RETRIEVAL")
            candidates = []
        included: list[dict[str, Any]] = []
        used = 0
        for hit in candidates:
            if len(included) >= options.max_chunks:
                break
            if used + len(hit["text"]) <= options.max_characters:
                included.append({**hit, "id": hit["chunk_id"], "sha256": fingerprint(hit)})
                used += len(hit["text"])
        value = {
            "version": SCHEMA,
            "prepared_id": document.prepared_id,
            "prepared_sha256": document.output_sha256,
            "index_sha256": index["index_sha256"],
            "retrieval_sha256": retrieved["sha256"] if retrieved is not None else None,
            "chunks": included,
            "characters": used,
            "trust": "UNTRUSTED_DATA_NOT_DOCUMENT_EVIDENCE",
        }
        return {**value, "sha256": fingerprint(value)}

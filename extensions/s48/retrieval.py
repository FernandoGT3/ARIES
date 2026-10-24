"""Exact semantic FAISS search; bounded JSON vectors, no untrusted native index load."""

from copy import deepcopy
from typing import Any

import faiss
import numpy as np
from s43_m.context import ContextOptions

from aries.contracts import ContractError
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint
from aries.summarization.baseline import sentences

from .embedding import Encoder, descriptor, matrix
from .governance import source_reference, verify_snapshot

CHUNKING: dict[str, Any] = {"version": "s48-sentence-spans-v1", "max_characters": 450, "overlap": 0}
INDEX = "s48-faiss-flat-ip-v1"


def chunks(snapshot: dict[str, Any]) -> list[dict[str, Any]]:
    doc = verify_snapshot(snapshot, active=False)
    output = []
    for field in ("normalized_title", "prepared_text"):
        text = getattr(doc, field) or ""
        spans = [(s.span.start, s.span.end) for s in sentences(text, field)]
        # The S33 splitter can omit an unpunctuated tail: preserve it explicitly.
        end = spans[-1][1] if spans else 0
        if text[end:].strip():
            start = end + len(text[end:]) - len(text[end:].lstrip())
            spans.append((start, len(text.rstrip())))
        for start, end in spans:
            quote = text[start:end]
            if len(quote) > CHUNKING["max_characters"]:
                raise ContractError("CHUNK_TOO_LONG_NO_TRUNCATION")
            value = {
                **source_reference(snapshot),
                "prepared_id": doc.prepared_id,
                "prepared_sha256": doc.output_sha256,
                "field": field,
                "start": start,
                "end": end,
                "text": quote,
                "content_sha256": fingerprint(quote),
                "chunking": CHUNKING,
            }
            output.append({**value, "chunk_id": fingerprint(value)})
    return output


def build_index(
    sources: list[dict[str, Any]], encoder: Encoder, *, revoked: bool = False
) -> dict[str, Any]:
    if len(sources) > 12 or encoder.identity != descriptor():
        raise ContractError("INDEX_INPUT_OR_MODEL_MISMATCH")
    ordered = sorted(deepcopy(sources), key=fingerprint)
    for source in ordered:
        verify_snapshot(source, revoked=revoked)
    parts = sorted([p for s in ordered for p in chunks(s)], key=lambda p: p["chunk_id"])
    if len(parts) > 64 or len({p["chunk_id"] for p in parts}) != len(parts):
        raise ContractError("CHUNK_COUNT_OR_DUPLICATE")
    vectors = encoder.encode([p["text"] for p in parts])
    for source in ordered:
        verify_snapshot(source, revoked=revoked)
    value = {
        "version": INDEX,
        "model": encoder.identity,
        "sources": ordered,
        "chunking": CHUNKING,
        "chunks": parts,
        "vectors": vectors,
    }
    return {**value, "index_sha256": fingerprint(value)}


def verify_index(value: dict[str, Any], *, active: bool = True, revoked: bool = False) -> Any:
    if set(value) != {
        "version",
        "model",
        "sources",
        "chunking",
        "chunks",
        "vectors",
        "index_sha256",
    }:
        raise ContractError("INDEX_FIELDS")
    if (
        value["version"] != INDEX
        or value["model"] != descriptor()
        or value["chunking"] != CHUNKING
        or fingerprint({k: v for k, v in value.items() if k != "index_sha256"})
        != value["index_sha256"]
    ):
        raise ContractError("INDEX_IDENTITY_MISMATCH")
    if not isinstance(value["sources"], list) or len(value["sources"]) > 12:
        raise ContractError("INDEX_SOURCE_BUDGET")
    for source in value["sources"]:
        verify_snapshot(source, active=active, revoked=revoked)
    expected = sorted([p for s in value["sources"] for p in chunks(s)], key=lambda p: p["chunk_id"])
    if (
        expected != value["chunks"]
        or len(expected) > 64
        or len({p["chunk_id"] for p in expected}) != len(expected)
    ):
        raise ContractError("CHUNK_LINEAGE_MISMATCH")
    return matrix(value["vectors"], len(expected))


def query_text(doc: PreparedDocument) -> str:
    return "\n".join(t for t in (doc.normalized_title, doc.prepared_text) if t)


def rank(index: dict[str, Any], vector: list[float], top_k: int) -> list[dict[str, Any]]:
    """Proof verification by dot products only; not FAISS or embedding inference."""
    scores = np.asarray(index["vectors"], dtype=np.float32) @ np.asarray(vector, dtype=np.float32)
    ranked = sorted(
        zip(index["chunks"], scores, strict=True),
        key=lambda pair: (-round(float(pair[1]), 6), pair[0]["chunk_id"]),
    )
    return [
        {
            **p,
            "score": round(float(score), 6),
            "rank": i + 1,
            "model_id": index["model"]["model_id"],
            "index_version": INDEX,
        }
        for i, (p, score) in enumerate(ranked[:top_k])
    ]


class SemanticRetriever:
    def __init__(self, index: dict[str, Any], encoder: Encoder, top_k: int = 3) -> None:
        if type(top_k) is not int or not 0 <= top_k <= 3:
            raise ContractError("RETRIEVAL_BUDGET")
        vectors = verify_index(index)
        if encoder.identity != index["model"]:
            raise ContractError("QUERY_MODEL_MISMATCH")
        self.index, self.encoder, self.top_k = deepcopy(index), encoder, top_k
        self.faiss = faiss.IndexFlatIP(384)
        if len(vectors):
            self.faiss.add(vectors)

    def retrieve(self, document: PreparedDocument, *, revoked: bool = False) -> dict[str, Any]:
        verify_index(self.index, revoked=revoked)
        query = query_text(document)
        vector = self.encoder.encode([query])[0] if query.strip() else None
        hits = []
        if vector is not None and self.faiss.ntotal and self.top_k:
            scores, positions = self.faiss.search(
                np.asarray([vector], dtype=np.float32), self.faiss.ntotal
            )
            pairs = sorted(
                zip(positions[0], scores[0], strict=True),
                key=lambda p: (-round(float(p[1]), 6), self.index["chunks"][int(p[0])]["chunk_id"]),
            )
            hits = [
                {
                    **self.index["chunks"][int(pos)],
                    "score": round(float(score), 6),
                    "rank": i + 1,
                    "model_id": self.encoder.identity["model_id"],
                    "index_version": INDEX,
                }
                for i, (pos, score) in enumerate(pairs[: self.top_k])
            ]
        value = {
            "index_sha256": self.index["index_sha256"],
            "query_sha256": fingerprint(query),
            "prepared_id": document.prepared_id,
            "prepared_sha256": document.output_sha256,
            "query_vector": vector,
            "top_k": self.top_k,
            "hits": hits,
        }
        verify_retrieval(value, self.index, document)
        return value


def verify_retrieval(value: dict[str, Any], index: dict[str, Any], doc: PreparedDocument) -> None:
    query = query_text(doc)
    if (
        set(value)
        != {
            "index_sha256",
            "query_sha256",
            "prepared_id",
            "prepared_sha256",
            "query_vector",
            "top_k",
            "hits",
        }
        or value["index_sha256"] != index["index_sha256"]
        or value["query_sha256"] != fingerprint(query)
        or value["prepared_id"] != doc.prepared_id
        or value["prepared_sha256"] != doc.output_sha256
        or type(value["top_k"]) is not int
        or not 0 <= value["top_k"] <= 3
    ):
        raise ContractError("RETRIEVAL_IDENTITY_MISMATCH")
    vector = value["query_vector"]
    if query.strip():
        matrix([vector], 1)
        expected = rank(index, vector, value["top_k"]) if index["chunks"] else []
    else:
        if vector is not None:
            raise ContractError("EMPTY_QUERY_VECTOR")
        expected = []
    if len(expected) != len(value["hits"]):
        raise ContractError("RETRIEVAL_PROOF_MISMATCH")
    for a, b in zip(expected, value["hits"], strict=True):
        # FAISS and NumPy summation order can differ in final float32 digits.
        if (
            set(a) != set(b)
            or abs(a["score"] - b["score"]) > 2e-6
            or {k: v for k, v in a.items() if k != "score"}
            != {k: v for k, v in b.items() if k != "score"}
        ):
            raise ContractError("RETRIEVAL_PROOF_MISMATCH")


def context(
    retrieved: dict[str, Any] | None,
    index: dict[str, Any],
    doc: PreparedDocument,
    options: ContextOptions,
) -> dict[str, Any]:
    if options.enabled:
        if retrieved is None:
            raise ContractError("CONTEXT_UNAVAILABLE")
        verify_retrieval(retrieved, index, doc)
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
        "version": "s48-context-v1",
        "prepared_id": doc.prepared_id,
        "prepared_sha256": doc.output_sha256,
        "index_sha256": index["index_sha256"],
        "chunks": included,
        "characters": used,
        "trust": "UNTRUSTED_DATA_NOT_DOCUMENT_EVIDENCE",
    }
    return {**value, "sha256": fingerprint(value)}

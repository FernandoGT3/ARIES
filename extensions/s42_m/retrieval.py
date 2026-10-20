"""Local lexical cosine retrieval through FAISS, without embeddings or network."""

import re
from pathlib import Path
from typing import Any

import faiss
import numpy as np
from numpy.typing import NDArray
from s37_p.storage import read

from aries.contracts import ContractError
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint

CONTEXT = Path(__file__).with_name("context-v1.json")
METHOD = "lexical-tf-l2-faiss-flat-ip-v1"


def tokens(text: str) -> list[str]:
    return re.findall(r"\w+", text.casefold())


def vector(text: str, vocabulary: list[str]) -> NDArray[np.float32]:
    words = tokens(text)
    result = np.array([words.count(w) for w in vocabulary], dtype=np.float32)
    norm = np.linalg.norm(result)
    if norm:
        result /= norm
    return result


def knowledge() -> dict[str, Any]:
    value: dict[str, Any] = read(CONTEXT)
    if (
        set(value) != {"version", "rights", "chunks"}
        or value["version"] != "s42m-authored-context-v1"
        or len({c["id"] for c in value["chunks"]}) != len(value["chunks"])
        or not value["chunks"]
    ):
        raise ContractError("INVALID_CONTEXT")
    return value


def query(prepared: PreparedDocument) -> str:
    return (prepared.normalized_title or "") + "\n" + (prepared.prepared_text or "")


class Retriever:
    def retrieve(self, prepared: PreparedDocument) -> dict[str, Any]:
        kb = knowledge()
        vocabulary = sorted({w for c in kb["chunks"] for w in tokens(c["text"])})
        matrix = np.stack([vector(c["text"], vocabulary) for c in kb["chunks"]])
        index = faiss.IndexFlatIP(len(vocabulary))
        index.add(matrix)
        scores, positions = index.search(vector(query(prepared), vocabulary)[None, :], len(matrix))
        hits = [
            {**kb["chunks"][int(i)], "score": round(float(score), 6)}
            for score, i in zip(scores[0], positions[0], strict=True)
            if score > 0
        ]
        hits.sort(key=lambda h: (-h["score"], h["id"]))
        return {
            "method": METHOD,
            "context_sha256": fingerprint(kb),
            "context_version": kb["version"],
            "rights": kb["rights"],
            "prepared_id": prepared.prepared_id,
            "input_sha256": prepared.output_sha256,
            "query_sha256": fingerprint(query(prepared)),
            "top_k": 3,
            "hits": hits[:3],
            "consumed_by_classifier": False,
        }


def validate(result: dict[str, Any], prepared: PreparedDocument) -> None:
    """Independent proof check: lexical dot products; no FAISS search or analysis."""
    kb = knowledge()
    vocabulary = sorted({w for c in kb["chunks"] for w in tokens(c["text"])})
    q = vector(query(prepared), vocabulary)
    hits = []
    for chunk in kb["chunks"]:
        score = round(float(np.dot(q, vector(chunk["text"], vocabulary))), 6)
        if score > 0:
            hits.append({**chunk, "score": score})
    hits.sort(key=lambda h: (-h["score"], h["id"]))
    expected = {
        "method": METHOD,
        "context_sha256": fingerprint(kb),
        "context_version": kb["version"],
        "rights": kb["rights"],
        "prepared_id": prepared.prepared_id,
        "input_sha256": prepared.output_sha256,
        "query_sha256": fingerprint(query(prepared)),
        "top_k": 3,
        "hits": hits[:3],
        "consumed_by_classifier": False,
    }
    if result != expected:
        raise ContractError("RETRIEVAL_PROOF_MISMATCH")

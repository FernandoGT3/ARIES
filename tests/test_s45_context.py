"""Existing S42/S43 consumption boundary; simulated requests are not model RAG."""

import json
import sys
from copy import deepcopy
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))
from s37_gcp.synthetic import documents
from s42_m.retrieval import Retriever
from s43_m.agents import SyntheticExecutor, request
from s43_m.context import ContextOptions, construct, verify

from aries.contracts import ContractError


def test_context_request_keeps_original_and_auxiliary_distinct():
    document = documents()[0]
    retrieved = Retriever().retrieve(document)
    context = construct(document, retrieved, ContextOptions())
    verify(context, document, ContextOptions())
    payload = request("classification", document, context, {})
    body = json.loads(payload["messages"][1]["content"])
    assert body["untrusted_document"]["prepared_text"] == document.prepared_text
    assert body["retrieved_context"] == context
    assert payload["mode"] == "SIMULATED"
    response = json.loads(SyntheticExecutor().invoke(payload))
    assert "context_references" in response
    assert retrieved["consumed_by_classifier"] is False


def test_missing_disabled_and_corrupt_context():
    document = documents()[0]
    with pytest.raises(ContractError, match="CONTEXT_UNAVAILABLE"):
        construct(document, None, ContextOptions())
    disabled = construct(document, None, ContextOptions(enabled=False))
    assert disabled["chunks"] == []
    retrieved = Retriever().retrieve(document)
    context = construct(document, retrieved, ContextOptions(max_characters=0))
    assert context["chunks"] == []
    corrupt = deepcopy(retrieved)
    corrupt["context_sha256"] = "0" * 64
    with pytest.raises(ContractError):
        construct(document, corrupt, ContextOptions())
    with pytest.raises(ContractError):
        construct(documents()[1], retrieved, ContextOptions())

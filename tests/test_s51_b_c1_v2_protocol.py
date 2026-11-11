"""C1-v2 A05 protocol: S37-v2 direct contract, A06/A08 on S49, no retrieval.

Authored fixtures only; no model, network or GCP. Regression for the C1-v1 defect in
which the A05 prompt's own examples were rejected by the parser of the same protocol.
"""

from __future__ import annotations

import inspect
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))

from s37_gcp.config import Settings
from s37_gcp_v2.protocol import SYSTEM_PROMPT, examples
from s37_gcp_v2.protocol import request as s37v2_request
from s49.executor import Generation
from s49.protocol import http_payload
from s49.protocol import parse as s49_parse
from s49.protocol import request as s49_request
from s51_b_c1 import c1v2_protocol as c1v2
from s51_b_c1.authorization import _selected
from s51_b_c1.gcp_resumability import reopen_gcp_live_resumable, run_gcp_live_increment
from s51_b_c1.runner import runner_implementation
from test_s51_a import request_data as request_data
from test_s51_a_v2 import v2 as v2
from test_s51_b_c1 import FixedPreflight
from test_s51_b_c1 import authored_corpus as authored_corpus
from test_s51_b_c1_gcp_resumability import AuthoredLiveExecutor, _session_material

from aries.classification.contracts import PreparedReference
from aries.contracts import ContractError
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint

NOW = datetime(2026, 11, 11, tzinfo=timezone.utc)
NO_RAG: dict[str, Any] = {"chunks": []}


def _example(index: int) -> tuple[PreparedDocument, dict[str, Any]]:
    return examples()[index]


def _wire(document: PreparedDocument, **changes: Any) -> str:
    reference = PreparedReference.of(document)
    text = document.prepared_text or ""
    value = {
        "prepared_id": reference.prepared_id,
        "snapshot_sha256": reference.snapshot_sha256,
        "decision": "classified",
        "label": "relevant",
        "reason_code": "TOPIC_AMR",
        "evidence": [{"field": "prepared_text", "quote": text}],
        **changes,
    }
    return json.dumps(value)


def test_prompt_examples_are_accepted_by_the_same_protocol_parser() -> None:
    for document, output in examples():
        mapping, references = c1v2.parse(
            "classification", json.dumps(output), document, NO_RAG, {}, NOW
        )
        assert mapping["classifier_id"] == c1v2.CLASSIFIER_ID
        assert mapping["classifier_version"] == c1v2.PROTOCOL
        assert references == []


def test_a05_prompt_has_a_single_output_contract() -> None:
    document, _ = _example(0)
    value = c1v2.request("classification", document, NO_RAG, {})
    system = value["messages"][0]["content"]
    assert system == SYSTEM_PROMPT
    assert "Wrap the answer" not in system and "context_references" not in system
    assert http_payload(value, document) == s37v2_request(document, Settings())
    assert value["protocol"] == c1v2.PROTOCOL


@pytest.mark.parametrize(
    ("index", "label", "decision"),
    [(0, "relevant", "classified"), (1, "irrelevant", "classified"), (2, None, "abstained")],
)
def test_relevant_irrelevant_and_abstention(index: int, label: Any, decision: str) -> None:
    document, output = _example(index)
    mapping, _ = c1v2.parse("classification", json.dumps(output), document, NO_RAG, {}, NOW)
    assert mapping["label"] == label and mapping["decision"] == decision


@pytest.mark.parametrize(
    ("case", "code"),
    [
        ("malformed", "INVALID_JSON"),
        ("c1_v1_envelope", "INVALID_CLASSIFICATION_CONTRACT"),
        ("extra_key", "INVALID_CLASSIFICATION_CONTRACT"),
        ("foreign_identity", "INVALID_CLASSIFICATION_CONTRACT"),
        ("evidence_not_found", "EVIDENCE_NOT_FOUND"),
        ("evidence_extra_key", "INVALID_EVIDENCE_SCHEMA"),
        ("label_reason_mismatch", "INVALID_CLASSIFICATION_CONTRACT"),
    ],
)
def test_divergent_responses_are_rejected_with_fixed_codes(case: str, code: str) -> None:
    document, output = _example(0)
    wire = {
        "malformed": "{not json",
        "c1_v1_envelope": json.dumps({"result": output, "context_references": []}),
        "extra_key": json.dumps({**output, "confidence": 0.9}),
        "foreign_identity": json.dumps({**output, "prepared_id": "x" * 64}),
        "evidence_not_found": _wire(
            document, evidence=[{"field": "prepared_text", "quote": "absent quote"}]
        ),
        "evidence_extra_key": _wire(
            document, evidence=[{"field": "prepared_text", "quote": "Antibiotic", "start": 0}]
        ),
        "label_reason_mismatch": _wire(document, reason_code="OUT_OF_SCOPE"),
    }[case]
    with pytest.raises(ContractError, match=f"^S51_C1_V2_A05_REJECTED:{code}$"):
        c1v2.parse("classification", wire, document, NO_RAG, {}, NOW)


def test_ambiguous_evidence_is_rejected() -> None:
    document, _ = _example(1)  # normalized_title only; quote a repeated character
    with pytest.raises(ContractError, match="EVIDENCE_AMBIGUOUS"):
        c1v2.parse(
            "classification",
            _wire(document, evidence=[{"field": "prepared_text", "quote": "o"}]),
            document,
            NO_RAG,
            {},
            NOW,
        )


@pytest.mark.parametrize("agent", ["classification", "extraction", "summarization"])
def test_retrieved_context_is_forbidden_for_every_agent(agent: str) -> None:
    document, output = _example(0)
    context = {"chunks": [{"id": "a" * 64, "sha256": "b" * 64, "text": "x"}]}
    with pytest.raises(ContractError, match="S51_C1_V2_RETRIEVAL_FORBIDDEN"):
        c1v2.request(agent, document, context, {})
    with pytest.raises(ContractError, match="S51_C1_V2_RETRIEVAL_FORBIDDEN"):
        c1v2.parse(agent, json.dumps(output), document, context, {}, NOW)


def test_a06_and_a08_keep_the_s49_protocol_unchanged() -> None:
    document, output = _example(0)
    upstream = {
        "classification": c1v2.parse(
            "classification", json.dumps(output), document, NO_RAG, {}, NOW
        )[0]
    }
    for agent in ("extraction", "summarization"):
        assert c1v2.request(agent, document, NO_RAG, upstream) == s49_request(
            agent, document, NO_RAG, upstream
        )
    wire = json.dumps(
        {
            "result": {
                "prepared_id": output["prepared_id"],
                "snapshot_sha256": output["snapshot_sha256"],
                "mentions": [],
                "events": [],
            },
            "context_references": [],
        }
    )
    assert c1v2.parse("extraction", wire, document, NO_RAG, upstream, NOW) == s49_parse(
        "extraction", wire, document, NO_RAG, upstream, NOW
    )


def test_c1_v2_is_the_gcp_live_default_and_bound_in_the_producer() -> None:
    defaults = inspect.signature(run_gcp_live_increment).parameters
    assert defaults["request_builder"].default is c1v2.request
    assert defaults["response_parser"].default is c1v2.parse
    producer = runner_implementation()
    for name in (
        "extensions/s51_b_c1/c1v2_protocol.py",
        "experimental/s37_gcp_v2/protocol.py",
        "experimental/s37_gcp/protocol.py",
        "extensions/s43_m/agents.py",
        "extensions/s49/protocol.py",
    ):
        assert name in producer
    # C1-v1 batches stay bound to their historical producer and reopen only with it.
    assert (
        fingerprint(producer) != "04aaa145b0bd771eb8fff1e82980d4be08cd8f68d89e68192c58f9d66b5a6a4f"
    )


class DirectA05Executor(AuthoredLiveExecutor):
    """A05 answers with a fixed authored wire; A06/A08 use the S49 envelope fixture."""

    def __init__(self, agent: str, a05: str | None) -> None:
        super().__init__(agent)
        self.a05 = a05
        self.calls = 0

    def invoke(self, request: dict[str, Any], document: Any) -> Generation:
        self.calls += 1
        value = super().invoke(request, document)
        if request.get("protocol") == c1v2.PROTOCOL and self.a05 is not None:
            from dataclasses import replace

            value = replace(value, final=self.a05)
        return value


def _increment(frozen, now, root, factory) -> dict[str, Any]:
    authorization, _, runtime, paths = _session_material(frozen, now, root, 1)
    with (
        patch("s51_b_c1.gcp_resumability._operational_preflight"),
        patch("s51_b_c1.runner._operational_preflight"),
        patch("s51_b_c1.gcp_resumability.verify_gcp_runtime", return_value=runtime),
        patch("s51_b_c1.runner.verify_gcp_runtime", return_value=runtime),
    ):
        return run_gcp_live_increment(
            frozen,
            authorization,
            root / "c1v2-batch",
            root / "c1v2-ledger.db",
            FixedPreflight(),
            executor_factory=factory,
            execution_authorization_path=paths["execution"],
            local_authorization_path=paths["local"],
            gcp_rights_path=paths["rights"],
            gcp_session_path=paths["session"],
            clock=lambda: now,
        )


def _stages(state: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return state["checkpoints"][0]["result"]["stages"]


def test_flow_through_the_real_increment(authored_corpus) -> None:
    frozen, now, root = authored_corpus
    state = _increment(frozen, now, root, AuthoredLiveExecutor)
    stages = _stages(state)
    a05 = stages["A05"]
    assert a05["references"] == [] and a05["result"]["classifier_id"] == c1v2.CLASSIFIER_ID
    # The authored rank-1 fixture is AMR-relevant: the full conditional chain must run.
    assert a05["result"]["label"] == "relevant"
    assert [stages[s]["status"] for s in ("A05", "A06", "A08")] == ["SUCCEEDED"] * 3
    assert stages["A06"]["references"] == stages["A08"]["references"] == []
    assert state["status"] == "AWAITING_SHUTDOWN_CONFIRMATION"
    assert state["manifest"]["producer"] == runner_implementation()
    reopened = reopen_gcp_live_resumable(root / "c1v2-batch", root / "c1v2-ledger.db", frozen)
    assert reopened["checkpoints"] == state["checkpoints"]


def test_irrelevant_a05_skips_downstream(authored_corpus) -> None:
    frozen, now, root = authored_corpus
    document = PreparedDocument.from_mapping(_selected(frozen)[0]["prepared"])
    wire = _wire(document, label="irrelevant", reason_code="OUT_OF_SCOPE")
    executors: list[DirectA05Executor] = []

    def factory(agent: str) -> DirectA05Executor:
        executors.append(DirectA05Executor(agent, wire))
        return executors[-1]

    stages = _stages(_increment(frozen, now, root, factory))
    assert (
        stages["A05"]["status"] == "SUCCEEDED" and stages["A05"]["result"]["label"] == "irrelevant"
    )
    assert stages["A06"]["reason"] == stages["A08"]["reason"] == "A05_DID_NOT_FORWARD_RELEVANT"
    assert sum(e.calls for e in executors) == 1


def test_a05_contract_failure_is_recorded_once_without_retry(authored_corpus) -> None:
    frozen, now, root = authored_corpus
    document = PreparedDocument.from_mapping(_selected(frozen)[0]["prepared"])
    envelope = json.dumps({"result": json.loads(_wire(document)), "context_references": []})
    executors: list[DirectA05Executor] = []

    def factory(agent: str) -> DirectA05Executor:
        executors.append(DirectA05Executor(agent, envelope))
        return executors[-1]

    state = _increment(frozen, now, root, factory)
    stages = _stages(state)
    assert stages["A05"]["status"] == "INVALID_RESPONSE"
    assert stages["A05"]["reason"] == "S51_C1_V2_A05_REJECTED:INVALID_CLASSIFICATION_CONTRACT"
    assert stages["A06"]["status"] == stages["A08"]["status"] == "SKIPPED"
    assert [a["status"] for a in state["ledger"]["attempts"]] == ["INVALID_RESPONSE"]
    assert sum(e.calls for e in executors) == 1
    assert state["checkpoints"][0]["retry"] == 0 and state["checkpoints"][0]["fallback"] is False

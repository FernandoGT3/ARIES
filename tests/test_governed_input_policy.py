"""Opt-in input budgets exercised with authored fixtures, never real documents."""

import json
import sys
from copy import deepcopy
from dataclasses import asdict, replace
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))
from governed_multi_query.input_policy import (
    A08Policy,
    AgentBudgetPolicy,
    InputPolicy,
    SummarySimulationPolicy,
    composition,
)
from governed_multi_query.workflow import plan, reopen, run
from prospective_batch.workflow import (
    build_context,
    context_plan,
    execution_plan,
    preparation_plan,
    prepare,
)
from s37_gcp.config import InferenceError
from s39_p.storage import hashes, seal, unseal
from s48.demo import authored
from s48.governance import verify_snapshot
from s48.graph import config, execute, validate_state
from s48.retrieval import SemanticRetriever
from s49 import protocol
from s49.executor import SimulatedExecutor
from s49.graph import GraphPorts
from test_functional_batch import entry
from test_governed_multi_query import batch as batch
from test_governed_multi_query import tokenizer as tokenizer
from test_prospective_batch import approval, candidate

from aries.contracts import ContractError


def long_text(size=7707):
    prefix = "Antibiotic resistance was not detected in Escherichia coli in Brazil. "
    return (prefix + "Author contextual description. " * 300)[:size]


@pytest.mark.parametrize("size", [4000, 4001, 7707, 8000, 8001])
def test_legacy_and_opt_in_primary(size):
    doc = verify_snapshot(authored(long_text(size), "primary"))
    request = protocol.request("classification", doc, {"chunks": []}, {})
    assert len(doc.prepared_text) == size
    if size > 4000:
        with pytest.raises(InferenceError, match="INPUT_TOO_LARGE"):
            protocol.http_payload(request, doc)
    else:
        assert protocol.http_payload(request, doc)
    if size <= 8000:
        payload = InputPolicy().payload(request, doc)
        assert (
            json.loads(payload["messages"][1]["content"])["untrusted_document"]["prepared_text"]
            == doc.prepared_text
        )
    else:
        with pytest.raises(InferenceError, match="INPUT_TOO_LARGE"):
            InputPolicy().payload(request, doc)


@pytest.mark.parametrize("size", [16000, 16001])
def test_prospective_message_boundary(size):
    doc = verify_snapshot(authored(long_text(), "message"))
    req = {"messages": [{"content": "x" * size}]}
    if size == 16000:
        assert InputPolicy().payload(req, doc)["messages"] == req["messages"]
    else:
        with pytest.raises(ContractError, match="S49_PROMPT_BUDGET"):
            InputPolicy().payload(req, doc)


@pytest.mark.parametrize("enabled", [False, True])
@pytest.mark.parametrize("size", [700, 7707])
def test_all_agents_valid_upstream_and_exact_envelopes(enabled, size):
    doc = verify_snapshot(authored(long_text(size), "upstream"))
    context = {
        "chunks": [
            {"id": "1" * 64, "sha256": "2" * 64, "text": "Possible resistance requires review."}
        ]
        if enabled
        else []
    }
    upstream = {}
    executor = SimulatedExecutor(payload_builder=InputPolicy().payload)
    for agent in ("classification", "extraction", "summarization"):
        req = protocol.request(agent, doc, context, upstream)
        before = deepcopy(req)
        if size == 7707 and agent == "summarization":
            calls = executor.calls
            assert InputPolicy().budget(req, doc)["code"] == "S49_PROMPT_BUDGET"
            with pytest.raises(ContractError, match="S49_PROMPT_BUDGET"):
                executor.invoke(req, doc)
            assert executor.calls == calls == 2
            assert req == before
            return
        result = executor.invoke(req, doc)
        parsed, _ = protocol.parse(
            agent, result.final, doc, context, upstream, datetime.now(timezone.utc)
        )
        assert InputPolicy().budget(req, doc)["code"] == "PASS"
        assert req == before
        upstream[agent] = parsed
    assert executor.calls == 3


@pytest.mark.parametrize(
    "change",
    [
        {"version": "unknown"},
        {"max_primary_characters": 8001},
        {"max_primary_characters": True},
        {"max_message_characters": 16001},
    ],
)
def test_policy_rejects_unsupported_limits(change):
    with pytest.raises(ContractError):
        InputPolicy(**change)


def test_live_ports_reject_prospective_builder():
    doc = verify_snapshot(authored("Author fixture.", "live-block"))
    with pytest.raises(ContractError, match="SIMULATED_ONLY"):
        GraphPorts(doc, "LIVE", payload_builder=InputPolicy().payload)


def test_hook_cannot_change_messages_or_bypass_envelope_budget():
    doc = verify_snapshot(authored("Author fixture.", "hook-boundary"))
    request = {"messages": [{"content": "x" * 16001}]}
    executor = SimulatedExecutor(payload_builder=lambda r, d: {"messages": r["messages"]})
    with pytest.raises(ContractError, match="S49_PROMPT_BUDGET"):
        executor.invoke(request, doc)
    assert executor.calls == 0
    changed = SimulatedExecutor(payload_builder=lambda r, d: {"messages": []})
    with pytest.raises(ContractError, match="MESSAGES_CHANGED"):
        changed.invoke(request, doc)
    assert changed.calls == 0


@pytest.mark.parametrize(
    "failure,agent,context_enabled",
    [
        (None, "classification", True),
        (None, "classification", False),
        ("timeout", "extraction", True),
        ("invalid", "extraction", True),
    ],
)
def test_real_graph_long_document(batch, failure, agent, context_enabled):
    _, index, encoder, _ = batch
    snapshot = authored(long_text(), "long-graph")
    doc = verify_snapshot(snapshot)
    settings = config(enabled=context_enabled, failure=failure, failure_agent=agent)
    ports = GraphPorts(
        doc,
        "SIMULATED",
        SimulatedExecutor(failure, agent, payload_builder=InputPolicy().payload),
        payload_builder=InputPolicy().payload,
    )
    state = execute(
        snapshot, index, SemanticRetriever(index, encoder), settings, "long-graph", ports=ports
    )
    state = {k: v for k, v in state.items() if k != "raw"}
    validate_state(
        state,
        snapshot,
        index,
        settings,
        "long-graph",
        ports=GraphPorts(doc, "SIMULATED", payload_builder=InputPolicy().payload),
    )
    steps = state["row"]["experimental"]
    for step in steps.values():
        if step["attempt"] is not None:
            envelope = json.loads(step["attempt"]["request"]["messages"][1]["content"])
            assert envelope["untrusted_document"]["prepared_text"] == doc.prepared_text
    assert steps["classification"]["status"] == "SUCCEEDED"
    if failure == "timeout":
        assert steps["extraction"]["status"] == "OPERATIONAL_ERROR"
        assert steps["summarization"]["status"] == "SKIPPED"
    elif failure == "invalid":
        assert steps["extraction"]["status"] == "INVALID_RESPONSE"
        assert steps["summarization"]["status"] == "SKIPPED"
    else:
        assert steps["extraction"]["status"] == "SUCCEEDED"
        assert steps["summarization"]["status"] == "OPERATIONAL_ERROR"
        assert (
            InputPolicy().budget(steps["summarization"]["attempt"]["request"], doc)["code"]
            == "S49_PROMPT_BUDGET"
        )


@pytest.mark.parametrize("expanded", [False, True])
def test_integrated_persistence_policy_and_budget_tampering(batch, tokenizer, expanded):
    manifest, _, encoder, output = batch
    manifest["documents"][0] = entry(
        authored(long_text(), "long-batch"), manifest["documents"][0]["category"]
    )
    candidates = [candidate(e) for e in manifest["documents"]]
    contexts = [candidate(e) for e in manifest["context"]]
    root = output.parent
    prep, ctx, idx = root / "prep-long", root / "ctx-long", root / "idx-long"
    prepare(candidates, approval(root, preparation_plan(candidates), "PREPARE"), prep)
    prepare(contexts, approval(root, preparation_plan(contexts), "PREPARE"), ctx)
    build_context(ctx, encoder, approval(root, context_plan(ctx), "INDEX"), idx)
    base = execution_plan("long-batch", prep, idx, manifest["reserved"])
    policy = A08Policy() if expanded else InputPolicy()
    target = plan(base, input_policy=policy)
    assert target["input_policy"] == asdict(policy)
    result = run(target, approval(root, target, "EXECUTE_SIMULATED"), encoder, tokenizer, output)
    first = result["documents"][0]
    assert first["state"]["row"]["experimental"]["classification"]["status"] == "SUCCEEDED"
    assert first["input_budgets"]["classification"]["primary_characters"] == 7707
    assert first["input_budgets"]["summarization"]["code"] == (
        "PASS" if expanded else "S49_PROMPT_BUDGET"
    )
    if expanded:
        assert (
            first["state"]["row"]["experimental"]["summarization"]["status"] == "INVALID_RESPONSE"
        )
    assert result["documents"][4]["state"]["row"]["route"] == "STOP_ABSTAINED"
    assert result["documents"][5]["state"]["row"]["route"] == "STOP_IRRELEVANT"
    with patch("governed_multi_query.workflow.execute", side_effect=AssertionError("GRAPH")):
        assert reopen(output, tokenizer) == result
    row = unseal(output / "record-0.json")
    row["input_budgets"]["classification"]["code"] = "NOT_ATTEMPTED"
    (output / "record-0.json").write_text(json.dumps(seal(row)))
    receipt = unseal(output / "receipt.json")
    receipt["files"] = hashes(output, tuple(receipt["files"]))
    (output / "receipt.json").write_text(json.dumps(seal(receipt)))
    with pytest.raises(ContractError):
        reopen(output, tokenizer)


def test_compact_persistence_exceeds_failed_aggregate_volume(batch, tokenizer):
    manifest, _, encoder, output = batch
    for position, current in enumerate(manifest["documents"]):
        text = f"Document {position}. " + long_text(7690)
        manifest["documents"][position] = entry(
            authored(text[:7707], f"large-{position}"), current["category"]
        )
    context_text = " ".join(
        f"Context unit {index} about possible antimicrobial resistance " + "x" * 330 + "."
        for index in range(9)
    )
    manifest["context"][0] = entry(
        authored(context_text, "large-context"),
        manifest["context"][0]["category"],
        manifest["context"][0]["dataset"],
    )
    candidates = [candidate(value) for value in manifest["documents"]]
    contexts = [candidate(value) for value in manifest["context"]]
    root = output.parent
    prep, ctx, idx = root / "prep-large", root / "ctx-large", root / "idx-large"
    prepare(candidates, approval(root, preparation_plan(candidates), "PREPARE"), prep)
    prepare(contexts, approval(root, preparation_plan(contexts), "PREPARE"), ctx)
    build_context(ctx, encoder, approval(root, context_plan(ctx), "INDEX"), idx)
    base = execution_plan("large-compact", prep, idx, manifest["reserved"])
    target = plan(
        base,
        input_policy=A08Policy(),
        summary_simulation_policy=SummarySimulationPolicy(),
    )
    result = run(target, approval(root, target, "EXECUTE_SIMULATED"), encoder, tokenizer, output)
    legacy_bytes = len(
        (
            json.dumps({"value": result, "sha256": "0" * 64}, ensure_ascii=True, indent=2) + "\n"
        ).encode()
    )
    assert legacy_bytes > 1_048_576
    assert (output / "result.json").stat().st_size < 1_048_576
    assert reopen(output, tokenizer) == result


def test_unicode_envelope_overflow_stops_before_call_and_skips(batch):
    _, index, encoder, _ = batch
    text = "Antibiotic resistance was not detected. "
    text += "é" * (7707 - len(text))
    snapshot = authored(text, "unicode-overflow")
    doc = verify_snapshot(snapshot)
    executor = SimulatedExecutor(payload_builder=InputPolicy().payload)
    settings = config()
    state = execute(
        snapshot,
        index,
        SemanticRetriever(index, encoder),
        settings,
        "overflow",
        ports=GraphPorts(doc, "SIMULATED", executor, payload_builder=InputPolicy().payload),
    )
    state = {k: v for k, v in state.items() if k != "raw"}
    steps = state["row"]["experimental"]
    assert executor.calls == 0
    assert steps["classification"]["status"] == "OPERATIONAL_ERROR"
    assert all(steps[n]["status"] == "SKIPPED" for n in ("extraction", "summarization"))
    assert (
        InputPolicy().budget(steps["classification"]["attempt"]["request"], doc)["code"]
        == "S49_PROMPT_BUDGET"
    )
    validate_state(
        state,
        snapshot,
        index,
        settings,
        "overflow",
        ports=GraphPorts(doc, "SIMULATED", payload_builder=InputPolicy().payload),
    )


@pytest.mark.parametrize(
    "agent,limit", [("classification", 16000), ("extraction", 16000), ("summarization", 32000)]
)
@pytest.mark.parametrize("over", [0, 1])
def test_a08_exact_boundaries(agent, limit, over):
    doc = verify_snapshot(authored("Author fixture.", "boundary-v2"))
    req = {"agent": agent, "messages": [{"content": "x" * (limit + over)}]}
    policy = A08Policy()
    assert policy.budget(req, doc)["message_limit"] == limit
    if over:
        with pytest.raises(ContractError, match="S49_PROMPT_BUDGET"):
            policy.payload(req, doc)
        ex = SimulatedExecutor(payload_builder=policy.payload, summarization_message_limit=32000)
        with pytest.raises(ContractError, match="S49_PROMPT_BUDGET"):
            ex.invoke(req, doc)
        assert ex.calls == 0
    else:
        assert policy.payload(req, doc)["messages"] == req["messages"]


@pytest.mark.parametrize("agent", ["classification", "extraction", "summarization"])
@pytest.mark.parametrize("over", [0, 1])
def test_agent_budget_v3_exact_boundaries(agent, over):
    doc = verify_snapshot(authored("Author fixture.", "boundary-v3"))
    req = {"agent": agent, "messages": [{"content": "x" * (32000 + over)}]}
    policy = AgentBudgetPolicy()
    assert policy.budget(req, doc)["message_limit"] == 32000
    executor = SimulatedExecutor(
        payload_builder=policy.payload,
        message_limits=policy.message_limits(),
    )
    if over:
        with pytest.raises(ContractError, match="S49_PROMPT_BUDGET"):
            policy.payload(req, doc)
        with pytest.raises(ContractError, match="S49_PROMPT_BUDGET"):
            executor.invoke(req, doc)
        assert executor.calls == 0
    else:
        assert policy.payload(req, doc)["messages"] == req["messages"]


def test_agent_budget_v3_full_sequence_keeps_three_chunks_and_upstream():
    text = (
        "Antibiotic resistance was not detected in Escherichia coli in Brazil. "
        + " ".join(
            f"Author sentence {index} preserves distinct contextual evidence."
            for index in range(180)
        )
    )[:7707]
    doc = verify_snapshot(authored(text, "agent-budget-v3"))
    context = {
        "chunks": [
            {
                "id": str(index + 1) * 64,
                "sha256": str(index + 4) * 64,
                "text": "Authored AMR context with uncertainty. " * 10,
                "authored_metadata": "m" * 1300,
            }
            for index in range(3)
        ]
    }
    policy = AgentBudgetPolicy()
    executor = SimulatedExecutor(
        payload_builder=policy.payload,
        message_limits=policy.message_limits(),
        summary_simulation=SummarySimulationPolicy().select,
    )
    ports = GraphPorts(
        doc,
        "SIMULATED",
        executor,
        payload_builder=policy.payload,
        message_limits=policy.message_limits(),
    )
    upstream = {}
    observed = {}
    for agent in ("classification", "extraction", "summarization"):
        request = protocol.request(agent, doc, context, upstream)
        observed[agent] = policy.budget(request, doc)
        assert observed[agent]["code"] == "PASS"
        assert observed[agent]["message_characters"] <= 32000
        assert (
            len(json.loads(request["messages"][1]["content"])["retrieved_context"]["chunks"]) == 3
        )
        wire, _ = ports.invoke(request)
        parsed, _ = ports.parse(
            agent,
            wire,
            doc,
            context,
            upstream,
            datetime.now(timezone.utc),
            "fixture-config",
        )
        upstream[agent] = parsed
    assert executor.calls == 3
    assert ports.message_limits == policy.message_limits()
    assert {agent: budget["message_characters"] for agent, budget in observed.items()} == {
        "classification": 19253,
        "extraction": 17866,
        "summarization": 26341,
    }
    assert (
        observed["summarization"]["message_characters"]
        > observed["extraction"]["message_characters"]
    )


@pytest.mark.parametrize("context_enabled", [False, True])
def test_a08_long_fixture_valid_upstream(context_enabled):
    doc = verify_snapshot(authored(long_text(), "a08-v2"))
    ctx = {
        "chunks": [
            {"id": "1" * 64, "sha256": "2" * 64, "text": "Possible resistance requires review."}
        ]
        if context_enabled
        else []
    }
    policy = A08Policy()
    ex = SimulatedExecutor(payload_builder=policy.payload, summarization_message_limit=32000)
    upstream = {}
    for agent in ("classification", "extraction", "summarization"):
        req = protocol.request(agent, doc, ctx, upstream)
        observed = policy.budget(req, doc)
        assert observed["code"] == "PASS"
        assert sum(composition(req).values()) == observed["message_characters"]
        if agent == "summarization":
            assert 16000 < observed["message_characters"] <= 32000
        result = ex.invoke(req, doc)
        if agent == "summarization":
            # Existing synthetic executor emits the whole document; preserve its
            # strict rejection above 1200 output characters. Test a separately
            # authored valid wire selection through the unchanged parser.
            with pytest.raises(ContractError, match="summary:"):
                protocol.parse(agent, result.final, doc, ctx, upstream, datetime.now(timezone.utc))
            wire = json.loads(result.final)
            wire["result"]["evidence"] = [
                {"field": "prepared_text", "quote": long_text().split(". ")[0] + "."}
            ]
            result_wire = json.dumps(wire)
        else:
            result_wire = result.final
        parsed, _ = protocol.parse(
            agent, result_wire, doc, ctx, upstream, datetime.now(timezone.utc)
        )
        upstream[agent] = parsed
        assert (
            json.loads(req["messages"][1]["content"])["untrusted_document"]["prepared_text"]
            == doc.prepared_text
        )
    assert ex.calls == 3


def test_prospective_summary_simulation_selects_complete_literal_units():
    text = (
        "Resistance was not detected in this sample. "
        "Possible resistance may require review. "
        "A third complete sentence records uncertainty. "
        "A fourth sentence must not be selected."
    )
    doc = verify_snapshot(authored(text, "summary-selection"))
    policy = SummarySimulationPolicy()
    selected = policy.select(doc)
    assert selected["status"] == "SUMMARIZED"
    assert len(selected["evidence"]) == 3
    assert "not detected" in selected["evidence"][0]["quote"]
    assert "may require" in selected["evidence"][1]["quote"]
    assert sum(len(item["quote"]) for item in selected["evidence"]) + 4 <= 1200
    assert all(item["quote"] in text for item in selected["evidence"])


def test_prospective_summary_simulation_abstains_without_complete_unit():
    doc = verify_snapshot(authored("x" * 1300, "summary-no-unit"))
    doc = replace(doc, normalized_title=None)
    assert SummarySimulationPolicy().select(doc) == {
        "status": "NO_SUITABLE_SENTENCE",
        "evidence": [],
    }


def test_opt_in_simulated_summary_passes_unchanged_parser():
    text = "Resistance was not detected. Possible resistance may require review."
    doc = verify_snapshot(authored(text, "summary-wire"))
    context = {"chunks": []}
    policy = A08Policy()
    executor = SimulatedExecutor(
        payload_builder=policy.payload,
        summarization_message_limit=32000,
        summary_simulation=SummarySimulationPolicy().select,
    )
    upstream = {}
    for agent in ("classification", "extraction", "summarization"):
        request = protocol.request(agent, doc, context, upstream)
        generation = executor.invoke(request, doc)
        parsed, _ = protocol.parse(
            agent, generation.final, doc, context, upstream, datetime.now(timezone.utc)
        )
        upstream[agent] = parsed
    assert upstream["summarization"]["status"] == "SUMMARIZED"
    assert len(upstream["summarization"]["evidence"]) == 2


def test_a08_opt_in_not_legacy_or_live():
    doc = verify_snapshot(authored("Author.", "v2-block"))
    with pytest.raises(ContractError):
        SimulatedExecutor(summarization_message_limit=32000)
    with pytest.raises(ContractError):
        GraphPorts(
            doc, "LIVE", payload_builder=A08Policy().payload, summarization_message_limit=32000
        )
    with pytest.raises(ContractError):
        A08Policy(max_summarization_characters=32001)
    with pytest.raises(ContractError):
        InputPolicy(max_message_characters=32000)
    with pytest.raises(ContractError):
        AgentBudgetPolicy(max_classification_characters=64000)
    with pytest.raises(ContractError):
        GraphPorts(
            doc,
            "LIVE",
            payload_builder=AgentBudgetPolicy().payload,
            message_limits=AgentBudgetPolicy().message_limits(),
        )
    ex = SimulatedExecutor(payload_builder=A08Policy().payload)
    with pytest.raises(ContractError, match="S49_PROMPT_BUDGET"):
        ex.invoke({"agent": "summarization", "messages": [{"content": "x" * 16001}]}, doc)
    assert ex.calls == 0


def test_a08_unicode_json_unit():
    doc = verify_snapshot(authored('Author "quoted" \n é resistance.', "v2-unicode"))
    req = protocol.request("summarization", doc, {"chunks": []}, {})
    policy = A08Policy()
    assert "\\u00e9" in req["messages"][1]["content"]
    assert policy.budget(req, doc)["message_characters"] == sum(
        len(m["content"]) for m in req["messages"]
    )
    assert policy.payload(req, doc)["messages"] == req["messages"]

"""S43 contextual envelopes, S37-v2 classification parser, explicit S49 identities."""

import json
from dataclasses import asdict, replace
from datetime import datetime
from typing import Any, cast

from s37_gcp.config import MODEL_SHA256, RUNTIME_COMMIT, Settings
from s37_gcp.protocol import request as base_request
from s43_m.agents import parse as contextual_parse
from s43_m.agents import request as contextual_request

from aries.classification.contracts import ClassificationResult
from aries.contracts import ContractError
from aries.extraction.contracts import ExtractionResult
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint
from aries.summarization.baseline import sentences
from aries.summarization.contracts import SummaryResult

from . import SCHEMA

CONTEXT_REFERENCE_CONTRACT = "s49-exact-context-reference-v2"
EXTRACTION_INSTRUCTION = (
    " S49 extraction evidence contract v3: every mention and event field must be exactly "
    "prepared_text or normalized_title, the keys of untrusted_document. field is a "
    "canonical source-field identifier, never an entity name, category, event type, "
    "quote, context chunk id or list of fields. quote must be a nonempty exact literal "
    "substring occurring exactly once in that source field of the original document. "
    "Retrieved context cannot supply document evidence. Copy prepared_id and "
    "snapshot_sha256 from the envelope unchanged. For both negation and uncertainty, "
    "use exactly explicit or not_detected, never null. Only location_index and "
    "date_index may be null. Preserve qualifiers and return empty mentions/events "
    "arrays when no supported extraction exists; never invent evidence or identifiers."
    " Format examples are synthetic schema fragments, not document evidence: "
    'valid unsupported extraction is {"mentions":[],"events":[]}; a valid mention uses '
    '{"category":"microorganism","field":"prepared_text","quote":"Organism X"} '
    "only when Organism X occurs exactly once in prepared_text. Invalid examples include "
    'an empty quote, a paraphrased quote, field="Organism X", or an event with no linked '
    "mention. An event quote must itself be one complete literal document clause, and every "
    "mention_indices entry must refer to a mention contained within that same clause."
)
REFERENCE_INSTRUCTION = (
    " S49 context reference contract: context_references may contain only exact objects "
    "from allowed_context_references in the user envelope. Copy each id and sha256 "
    "verbatim as one pair; never calculate, transform, abbreviate, replace or invent "
    "either value. Include only pairs actually consulted and return [] when none were "
    "consulted. Any other pair invalidates the entire response."
)


def context_references(context: dict[str, Any]) -> list[dict[str, str]]:
    """Project the only context identities that a model response may cite."""
    chunks = context.get("chunks")
    if not isinstance(chunks, list):
        raise ContractError("INVALID_CONTEXT_ENVELOPE")
    result: list[dict[str, str]] = []
    for chunk in chunks:
        if not isinstance(chunk, dict):
            raise ContractError("INVALID_CONTEXT_ENVELOPE")
        identity = {"id": chunk.get("id"), "sha256": chunk.get("sha256")}
        if any(
            not isinstance(value, str)
            or len(value) != 64
            or any(character not in "0123456789abcdef" for character in value)
            for value in identity.values()
        ):
            raise ContractError("INVALID_CONTEXT_ENVELOPE")
        result.append(cast(dict[str, str], identity))
    if len({fingerprint(value) for value in result}) != len(result):
        raise ContractError("INVALID_CONTEXT_ENVELOPE")
    return result


def configuration() -> dict[str, Any]:
    return {
        "schema": SCHEMA,
        "settings": asdict(Settings()),
        "expected_model_sha256": MODEL_SHA256,
        "expected_runtime_commit": RUNTIME_COMMIT,
        "classification_parser": "s37-final-quotes-v2",
        "contextual_parser": "s43-with-s49-identity-and-complete-summary-units",
        "context_reference_contract": CONTEXT_REFERENCE_CONTRACT,
        "extraction_evidence_contract": "s49-explicit-source-fields-v3",
        "observed_model": None,
        "observed_runtime": None,
        "retries": 0,
        "fallback": False,
    }


def request(
    agent: str, doc: PreparedDocument, context: dict[str, Any], upstream: dict[str, Any]
) -> dict[str, Any]:
    value = contextual_request(agent, doc, context, upstream)
    envelope = json.loads(value["messages"][1]["content"])
    envelope["allowed_context_references"] = context_references(context)
    value["messages"][0]["content"] += REFERENCE_INSTRUCTION
    if agent == "extraction":
        value["messages"][0]["content"] += EXTRACTION_INSTRUCTION
    value["messages"][1]["content"] = json.dumps(envelope, ensure_ascii=True, sort_keys=True)
    if agent == "summarization":
        value["messages"][0]["content"] += (
            " S49: select complete literal sentences or the entire field. Never shorten a "
            "sentence to remove a negative or uncertain clause. This is model-selected "
            "evidence summarization, not permission to add factual prose."
        )
    # Messages are reused, but neither the prompt wrapper nor the agent is S37's
    # original classifier. Its fixed three-document allowlist remains untouched.
    return {"agent": agent, "protocol": SCHEMA, "messages": value["messages"]}


def http_payload(request: dict[str, Any], doc: PreparedDocument) -> dict[str, Any]:
    value = base_request(doc, Settings())
    value["messages"] = request["messages"]
    if sum(len(m["content"]) for m in value["messages"]) > 16000:
        raise ContractError("S49_PROMPT_BUDGET")
    return cast(dict[str, Any], value)


def parse(
    agent: str,
    wire: str,
    doc: PreparedDocument,
    context: dict[str, Any],
    upstream: dict[str, Any],
    instant: datetime,
) -> tuple[dict[str, Any], list[Any]]:
    value, refs = contextual_parse(
        agent,
        wire,
        doc,
        context,
        upstream,
        instant,
        fingerprint({"protocol": SCHEMA, "agent": agent}),
    )
    if agent == "classification":
        classification = replace(
            ClassificationResult.from_mapping(value),
            classifier_id="s49-contextual-llama",
            classifier_version=SCHEMA,
        )
        classification.validate(doc)
        return classification.to_mapping(), refs
    # S43's literal parser validates the selection and relations. S49 assigns a
    # separate method identity: a real LLM never impersonates the lexical baseline.
    classification = ClassificationResult.from_mapping(upstream["classification"])
    if agent == "extraction":
        extraction = replace(
            ExtractionResult.from_mapping(value), method="s49-llm-selection", version=SCHEMA
        )
        ids = {
            m.mention_id: fingerprint(
                [
                    extraction.prepared.snapshot_sha256,
                    extraction.method,
                    extraction.version,
                    m.category,
                    asdict(m.evidence),
                    m.rule_id,
                ]
            )
            for m in extraction.mentions
        }
        extraction = replace(
            extraction,
            mentions=tuple(replace(m, mention_id=ids[m.mention_id]) for m in extraction.mentions),
            events=tuple(
                replace(
                    e,
                    event_id=fingerprint(
                        [
                            extraction.prepared.snapshot_sha256,
                            extraction.method,
                            extraction.version,
                            e.rule_id,
                            asdict(e.evidence),
                        ]
                    ),
                    mention_ids=tuple(ids[i] for i in e.mention_ids),
                    location_id=ids[e.location_id] if e.location_id else None,
                    date_id=ids[e.date_id] if e.date_id else None,
                )
                for e in extraction.events
            ),
        )
        extraction.validate(doc, classification)
        return extraction.to_mapping(), refs
    extraction = ExtractionResult.from_mapping(upstream["extraction"])
    summary = replace(
        SummaryResult.from_mapping(value), method="s49-llm-evidence-summary", version=SCHEMA
    )
    summary.validate(doc, classification, extraction, authorized=True)
    # Literal substring alone can remove a negation. Require whole sentence units
    # (or the entire field) for this conservative model-selected summary protocol.
    for item in summary.evidence:
        text = getattr(doc, item.span.field) or ""
        allowed = {(s.span.start, s.span.end) for s in sentences(text, item.span.field)}
        allowed.add((0, len(text)))
        if (item.span.start, item.span.end) not in allowed:
            raise ContractError("SUMMARY_REQUIRES_COMPLETE_LITERAL_UNIT")
    return summary.to_mapping(), refs

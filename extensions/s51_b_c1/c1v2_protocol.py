"""C1-v2 agent protocol: A05 uses the S37-v2 direct contract; A06/A08 keep S49.

C1-v1 composed the S37-v2 classification prompt ("exactly these six keys" and three
direct examples) with the S43 instruction to wrap the answer in
{"result", "context_references"}, while its parser accepted only the wrapper. C1 has
no retrieval, so C1-v2 sends A05 the S37-v2 request unchanged and validates it with
the unchanged S37-v2 parser. S37, S43 and S49 are reused, never modified.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime
from typing import Any

from s37_gcp.config import InferenceError, Settings
from s37_gcp_v2.protocol import PROMPT_VERSION, parse_final
from s37_gcp_v2.protocol import request as s37v2_request
from s49.protocol import parse as s49_parse
from s49.protocol import request as s49_request

from aries.contracts import ContractError
from aries.preprocessing import PreparedDocument

PROTOCOL = "s51-c1-v2-a05-s37-direct-v1"
CLASSIFIER_ID = "s51-c1-v2-s37-direct-llama"
A05_PROMPT_VERSION = PROMPT_VERSION


def _no_retrieval(context: dict[str, Any]) -> None:
    # C1 is the no-RAG condition: no retrieved context may reach any agent.
    if context != {"chunks": []}:
        raise ContractError("S51_C1_V2_RETRIEVAL_FORBIDDEN")


def request(
    agent: str, doc: PreparedDocument, context: dict[str, Any], upstream: dict[str, Any]
) -> dict[str, Any]:
    _no_retrieval(context)
    if agent != "classification":
        return s49_request(agent, doc, context, upstream)
    # The exact S37-v2 messages; S49 http_payload rebuilds the same S37 request around them.
    messages = s37v2_request(doc, Settings())["messages"]
    return {"agent": agent, "protocol": PROTOCOL, "messages": messages}


def parse(
    agent: str,
    wire: str,
    doc: PreparedDocument,
    context: dict[str, Any],
    upstream: dict[str, Any],
    instant: datetime,
) -> tuple[dict[str, Any], list[Any]]:
    _no_retrieval(context)
    if agent != "classification":
        return s49_parse(agent, wire, doc, context, upstream, instant)
    try:
        parsed = parse_final(wire, doc, Settings(), instant)
    except InferenceError as error:
        # Fixed S37 validation code only: structural metadata, never response content.
        raise ContractError(f"S51_C1_V2_A05_REJECTED:{error.code}") from None
    result = replace(parsed, classifier_id=CLASSIFIER_ID, classifier_version=PROTOCOL)
    result.validate(doc)
    return result.to_mapping(), []

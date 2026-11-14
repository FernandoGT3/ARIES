"""Versioned C1-v3 prompts: H1 (A06) and H3 (A08), appended to the unchanged S49 request.

The C1-v2 request (`c1v2_protocol.request` -> `s49.protocol.request`, no retrieval) is
reused byte for byte; only an addendum is appended to its system message and the
request carries the C1-v3 prompt identity. The response contract and the canonical
parsers do not change. Every example is synthetic ("Organism X", "Drug Y", ...); no
E23 text appears here. Categories are the current six (no `disease`, no H2b).
"""

from __future__ import annotations

from typing import Any

from s49.protocol import http_payload
from s51_b_c1.c1v2_protocol import request as c1v2_request

from aries.contracts import ContractError
from aries.extraction.contracts import CATEGORIES
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint

H1_PROMPT_ID = "s51-c1v3-h1-a06-prompt-v1"
H3_PROMPT_ID = "s51-c1v3-h3-a08-prompt-v1"
AGENT_PROMPTS = {"extraction": H1_PROMPT_ID, "summarization": H3_PROMPT_ID}

H1 = (
    " C1-v3 extraction guidance (H1). Task: extract every mention and event that the "
    "document itself states about antimicrobial resistance (AMR), quoting it exactly. "
    "Central AMR content to look for: named microorganisms; antimicrobial drugs or drug "
    "classes; resistance phenotypes, resistance genes and resistance mechanisms; human, "
    "animal, food or environmental settings; places; dates. "
    "Categories (use only these six): "
    "microorganism = a named bacterium, fungus, virus or parasite, or a named group of them; "
    "antimicrobial = a named antimicrobial drug or drug class; "
    "resistance = a phrase stating resistance, non-susceptibility, multidrug resistance, a "
    "resistance gene or a resistance mechanism; "
    "one_health = a phrase naming a human, animal, food, agricultural or environmental "
    "setting, source or population; "
    "location = a named place, region or country; "
    "date = a stated date, month, year or period. "
    "Event types: outbreak = the text reports a cluster or outbreak of cases, infections or "
    "colonizations; resistance_detection = the text reports that resistance was detected, "
    "identified or confirmed in isolates, samples, patients, animals or sites; "
    "surveillance = the text reports a monitoring, screening or surveillance activity or "
    "its findings. Events remain textual candidates, never confirmations. "
    "Grounding: extract only what the text states; do not infer, translate, generalize or "
    "complete. When the document contains such content, extract it: return empty arrays "
    "only when no quotable mention exists. "
    "Copying: copy each quote character by character from the source field, including "
    "case, spacing, punctuation and every hyphen character exactly as it appears (a "
    "non-breaking hyphen stays a non-breaking hyphen); never retype or normalize. "
    "Sources: both normalized_title and prepared_text are document fields. A quote must "
    "occur exactly once in its field: when a term occurs more than once in prepared_text "
    "but exactly once in normalized_title, quote it with field normalized_title; when it "
    "is not unique in either field, omit that mention. "
    "Events: the event quote is one complete clause of a single field, and mention_indices "
    "may list only mentions whose quotes lie inside that same clause of that same field; "
    "never link a mention from another sentence or field. location_index and date_index, "
    "when not null, must also appear in mention_indices. "
    "JSON: one object, no duplicate keys, no comments, no text outside the JSON; "
    "context_references is a top-level key next to result, never inside result. "
    "Synthetic example (placeholders, not document evidence), for a prepared_text "
    '"Organism X resistant to Drug Y was detected in Region Z in 2030." gives '
    '{"result":{"prepared_id":"<copy>","snapshot_sha256":"<copy>","mentions":['
    '{"category":"microorganism","field":"prepared_text","quote":"Organism X"},'
    '{"category":"resistance","field":"prepared_text","quote":"resistant to Drug Y"},'
    '{"category":"antimicrobial","field":"prepared_text","quote":"Drug Y"},'
    '{"category":"location","field":"prepared_text","quote":"Region Z"},'
    '{"category":"date","field":"prepared_text","quote":"2030"}],"events":['
    '{"event_type":"resistance_detection","field":"prepared_text","quote":'
    '"Organism X resistant to Drug Y was detected in Region Z in 2030.",'
    '"mention_indices":[0,1,2,3,4],"location_index":3,"date_index":4,'
    '"negation":"not_detected","uncertainty":"not_detected"}]},"context_references":[]}. '
    'A document with no AMR content gives {"result":{"prepared_id":"<copy>",'
    '"snapshot_sha256":"<copy>","mentions":[],"events":[]},"context_references":[]}.'
)
H3 = (
    " C1-v3 summarization guidance (H3). Select at most 3 evidence items, in document "
    "order, totaling at most 1200 characters. Each quote must be exactly one complete "
    "sentence of its field, copied character by character from its first character through "
    "its final punctuation (or the entire normalized_title); never a fragment, never two or "
    "more sentences in one quote, never joined, shortened or reworded. Keep every hyphen "
    "character exactly as in the source. Prefer sentences that state the AMR findings "
    "listed in upstream.extraction, with their qualifiers, negations, uncertainty, place, "
    "period and population. status is SUMMARIZED when at least one sentence is selected. "
    "JSON: one object, no duplicate keys, no text outside the JSON; context_references "
    "is a top-level key next to result, never inside result. Synthetic example "
    "(placeholders, not document evidence), for a prepared_text "
    '"Organism X was found in two hospitals. It may be resistant to Drug Y in some isolates." '
    "gives "
    '{"result":{"prepared_id":"<copy>","snapshot_sha256":"<copy>","status":"SUMMARIZED",'
    '"evidence":[{"field":"prepared_text","quote":"Organism X was found in two hospitals."},'
    '{"field":"prepared_text","quote":"It may be resistant to Drug Y in some isolates."}]},'
    '"context_references":[]}.'
)
ADDENDA = {"extraction": H1, "summarization": H3}
# Guard against drift: the H1 definitions name exactly the current contract categories.
if not all(f"{category} =" in H1 for category in CATEGORIES) or "disease" in H1:
    raise ContractError("C1V3_H1_CATEGORY_DRIFT")


def request(agent: str, doc: PreparedDocument, upstream: dict[str, Any]) -> dict[str, Any]:
    """C1-v2 request (S49 envelope, no retrieval) with the C1-v3 addendum appended."""
    if agent not in AGENT_PROMPTS:
        raise ContractError("C1V3_AGENT_NOT_IN_SCOPE")
    value = c1v2_request(agent, doc, {"chunks": []}, upstream)
    messages = [dict(message) for message in value["messages"]]
    messages[0]["content"] += ADDENDA[agent]
    return {"agent": agent, "protocol": AGENT_PROMPTS[agent], "messages": messages}


def payload(stage_request: dict[str, Any], doc: PreparedDocument) -> dict[str, Any]:
    """The unchanged S49 HTTP payload (16,000-character budget) around these messages."""
    return http_payload(stage_request, doc)


def request_sha256(stage_payload: dict[str, Any]) -> str:
    """Same identity as the sealed C1-v2 `request_sha256`: the fingerprint of the payload."""
    return fingerprint(stage_payload)


def prompt_identity() -> dict[str, Any]:
    return {
        "a06": {"id": H1_PROMPT_ID, "addendum_sha256": fingerprint(H1)},
        "a08": {"id": H3_PROMPT_ID, "addendum_sha256": fingerprint(H3)},
    }

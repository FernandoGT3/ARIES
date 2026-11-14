"""C1-v3 validation variants as pure functions over one retained response (E1 sections 6-8).

- P: the unchanged C1-v2 validator (`c1v2_protocol.parse`), the authority on acceptance.
- V2: only U+2010/U+2011 -> U+002D, one character for one, on the quote and on the source
  field, only after an exact `EVIDENCE_NOT_FOUND`, only with a unique occurrence. The
  accepted evidence is the source text at that position; the match is audited as
  `MATCH_AFTER_TYPOGRAPHIC_NORMALIZATION`, never as a literal copy.
- V1 (A06 only): element-by-element acceptance with whole-event cascade; original order
  kept, indices remapped; everything discarded -> `REJECTED_ALL_DISCARDED`.

The envelope is never repaired: invalid JSON, duplicate keys, wrong outer or result keys,
identity or budget problems reject the response in every variant. Every variant ends in
the canonical parser and receives the same C1-v3 producer identity; the variant, the
discards and the V2 audit live only in the audit record, never inside the result.
"""

from __future__ import annotations

import json
import re
from copy import deepcopy
from dataclasses import asdict, replace
from datetime import datetime
from typing import Any

from s37_gcp.config import InferenceError
from s37_gcp.transport import strict_json
from s37_gcp_v2.protocol import locate
from s51_b_c1.c1v2_protocol import parse as c1v2_parse

from aries.classification.contracts import ClassificationResult
from aries.contracts import ContractError
from aries.extraction.contracts import CATEGORIES, ExtractionResult
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint
from aries.summarization.contracts import SummaryResult

from .binding import A06_METHOD, A06_VERSION, A08_METHOD, A08_VERSION

V1_RULES = "s51-c1v3-v1-partial-acceptance-v1"
V2_RULES = "s51-c1v3-v2-hyphen-normalization-v1"
VARIANTS = ("P", "P+V2", "P+V1", "P+V1+V2")
A08_VALIDATOR = {"P": "original", "P+V2": "V2", "P+V1": "original", "P+V1+V2": "V2"}
ACCEPTED, PARTIAL = "ACCEPTED", "PARTIAL"
REJECTED, ALL_DISCARDED = "REJECTED", "REJECTED_ALL_DISCARDED"
MATCH = "MATCH_AFTER_TYPOGRAPHIC_NORMALIZATION"
HYPHENS = str.maketrans({"‐": "-", "‑": "-"})
EVENT_TYPES = {"outbreak", "resistance_detection", "surveillance"}
QUALIFIER_VALUES = {"explicit", "not_detected"}
MENTION_KEYS = {"category", "field", "quote"}
EVENT_KEYS = {
    "event_type",
    "field",
    "quote",
    "mention_indices",
    "location_index",
    "date_index",
    "negation",
    "uncertainty",
}
# The same limited qualifier check as the S43 parser (C1-v2), applied per event.
QUALIFIERS = (
    ("negation", r"\b(not|no|never)\b"),
    ("uncertainty", r"\b(possible|possibly|suspected|may|might)\b"),
)
AGENT = {"A06": "extraction", "A08": "summarization"}
NO_CONTEXT: dict[str, Any] = {"chunks": []}


def _code(name: str) -> str:
    return f"U+{ord(name):04X}"


def typographic_match(document: PreparedDocument, field: str, quote: str) -> dict[str, Any]:
    """V2 on one quote whose exact comparison returned `EVIDENCE_NOT_FOUND`."""
    text = getattr(document, field) or ""
    plain_text, plain_quote = text.translate(HYPHENS), quote.translate(HYPHENS)
    record: dict[str, Any] = {
        "rules": V2_RULES,
        "field": field,
        "model_quote": quote,
        "verdict_before": "EVIDENCE_NOT_FOUND",
        "mapping": {"U+2010": "U+002D", "U+2011": "U+002D"},
    }
    start = plain_text.find(plain_quote)
    if start < 0:
        return {**record, "verdict_after": "EVIDENCE_NOT_FOUND"}
    # Overlapping occurrences are ambiguous too, as in the exact locator.
    if plain_text.find(plain_quote, start + 1) >= 0:
        return {**record, "verdict_after": "AMBIGUOUS_AFTER_NORMALIZATION"}
    end = start + len(quote)
    source = text[start:end]
    differences = [
        {"offset": i, "quote": _code(q), "source": _code(s)}
        for i, (q, s) in enumerate(zip(quote, source, strict=True))
        if q != s
    ]
    if not differences or source.translate(HYPHENS) != plain_quote:
        raise ContractError("C1V3_V2_INTERNAL_INCONSISTENCY")
    return {
        **record,
        "verdict_after": MATCH,
        "start": start,
        "end": end,
        "source_text": source,
        # Every position the mapping touched, then the positions where the two differ.
        "quote_positions": [i for i, c in enumerate(quote) if c in "\u2010\u2011"],
        "source_positions": [start + i for i, c in enumerate(source) if c in "\u2010\u2011"],
        "differences": differences,
    }


def _exact(document: PreparedDocument, field: object, quote: object) -> tuple[str, Any]:
    try:
        return "OK", locate(document, field, quote)
    except InferenceError as error:
        return str(error.code), None


def _canonical(
    agent: str,
    wire: str,
    document: PreparedDocument,
    upstream: dict[str, Any],
    instant: datetime,
) -> tuple[dict[str, Any] | None, str | None]:
    try:
        value, _ = c1v2_parse(agent, wire, document, NO_CONTEXT, deepcopy(upstream), instant)
        return value, None
    except ContractError as error:
        return None, str(error)


def _envelope(wire: object, agent: str) -> dict[str, Any] | None:
    """The decoded response when its envelope is unambiguous, else None (never repaired)."""
    if not isinstance(wire, str) or len(wire.encode()) > 131072:
        return None
    try:
        decoded = strict_json(wire)
    except InferenceError:
        return None
    if not isinstance(decoded, dict) or set(decoded) != {"result", "context_references"}:
        return None
    if decoded["context_references"] != []:
        return None
    result = decoded["result"]
    lists = ("mentions", "events") if agent == "extraction" else ("evidence",)
    keys = {"prepared_id", "snapshot_sha256"} | (
        set(lists) if agent == "extraction" else {"status", "evidence"}
    )
    if not isinstance(result, dict) or set(result) != keys:
        return None
    if not all(isinstance(result[name], list) for name in lists):
        return None
    # The canonical budgets are envelope rules: V1 never brings a response under them.
    limits = {"mentions": 100, "events": 30, "evidence": 3}
    if any(len(result[name]) > limits[name] for name in lists):
        return None
    return decoded


def _wire(decoded: dict[str, Any]) -> str:
    return json.dumps(decoded, ensure_ascii=False, separators=(",", ":"))


def _apply_v2(
    decoded: dict[str, Any], document: PreparedDocument, groups: tuple[str, ...]
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Replace only uniquely matched quotes by the source text at that position."""
    candidate = deepcopy(decoded)
    audit: list[dict[str, Any]] = []
    for group in groups:
        for index, element in enumerate(candidate["result"][group]):
            if not isinstance(element, dict):
                continue
            field, quote = element.get("field"), element.get("quote")
            verdict, _ = _exact(document, field, quote)
            if verdict != "EVIDENCE_NOT_FOUND" or not isinstance(field, str):
                continue
            record = typographic_match(document, field, str(quote))
            audit.append({"group": group, "index": index, **record})
            if record["verdict_after"] == MATCH:
                element["quote"] = record["source_text"]
    return candidate, audit


def _mention_violations(document: PreparedDocument, value: object) -> tuple[list[str], Any]:
    if not isinstance(value, dict) or set(value) != MENTION_KEYS:
        return ["MENTION_SCHEMA"], None
    violations = []
    if not isinstance(value["category"], str) or value["category"] not in CATEGORIES:
        violations.append("MENTION_CATEGORY")
    verdict, located = _exact(document, value["field"], value["quote"])
    if verdict != "OK":
        violations.append(f"MENTION_EVIDENCE:{verdict}")
    return violations, located


def _event_violations(
    document: PreparedDocument,
    value: object,
    mentions: list[dict[str, Any]],
) -> tuple[list[str], list[int], Any]:
    """Violations of one event, plus the discarded mentions it depends on (cascade)."""
    if not isinstance(value, dict) or set(value) != EVENT_KEYS:
        return ["EVENT_SCHEMA"], [], None
    violations: list[str] = []
    if value["event_type"] not in EVENT_TYPES:
        violations.append("EVENT_TYPE")
    if value["negation"] not in QUALIFIER_VALUES or value["uncertainty"] not in QUALIFIER_VALUES:
        violations.append("EVENT_QUALIFIER_VALUE")
    verdict, located = _exact(document, value["field"], value["quote"])
    if verdict != "OK":
        violations.append(f"EVENT_EVIDENCE:{verdict}")
    if isinstance(value["quote"], str):
        for attribute, pattern in QUALIFIERS:
            if re.search(pattern, value["quote"], re.I) and value[attribute] != "explicit":
                violations.append(f"EVENT_QUALIFIER_OMITTED:{attribute}")
    indices = value["mention_indices"]
    if not isinstance(indices, list) or any(type(i) is not int for i in indices):
        return [*violations, "EVENT_MENTION_INDEX"], [], located
    links = list(indices)
    for key in ("location_index", "date_index"):
        if value[key] is not None:
            links.append(value[key])
    if any(type(i) is not int or not 0 <= i < len(mentions) for i in links):
        return [*violations, "EVENT_MENTION_INDEX"], [], located
    if not indices:
        violations.append("EVENT_NO_LINKED_MENTION")
    if len(set(indices)) != len(indices):
        violations.append("EVENT_DUPLICATE_LINK")
    cascade = sorted({i for i in links if mentions[i]["discarded"]})
    if cascade:
        violations.append("EVENT_CASCADE_DISCARDED_MENTION")
    if located is not None:
        for i in indices:
            span = mentions[i]["located"]
            if span is not None and not (
                span["field"] == located["field"]
                and located["start"] <= span["start"] < span["end"] <= located["end"]
            ):
                violations.append(f"EVENT_LINK_NOT_LOCAL:{i}")
    for key, category in (("location_index", "location"), ("date_index", "date")):
        target = value[key]
        if target is not None and (
            target not in indices or mentions[target]["category"] != category
        ):
            violations.append(f"EVENT_ATTRIBUTE_UNSUPPORTED:{key}")
    return violations, cascade, located


def _apply_v1(
    decoded: dict[str, Any], document: PreparedDocument
) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, int]]:
    """Discard invalid mentions, then every event that is invalid or depends on one."""
    result = decoded["result"]
    mentions: list[dict[str, Any]] = []
    discards: list[dict[str, Any]] = []
    seen: set[tuple[Any, ...]] = set()
    for index, value in enumerate(result["mentions"]):
        violations, located = _mention_violations(document, value)
        if located is not None and not violations:
            identity = (value["category"], located["field"], located["start"], located["end"])
            if identity in seen:
                violations.append("MENTION_DUPLICATE")
            seen.add(identity)
        category = value.get("category") if isinstance(value, dict) else None
        mentions.append(
            {
                "discarded": bool(violations),
                "located": located,
                "category": category,
            }
        )
        if violations:
            discards.append(
                {
                    "group": "mentions",
                    "index": index,
                    "violations": violations,
                    "element_sha256": fingerprint(value),
                }
            )
    kept_events: list[dict[str, Any]] = []
    spans: set[tuple[Any, ...]] = set()
    remap: dict[int, int] = {}
    for old in range(len(mentions)):
        if not mentions[old]["discarded"]:
            remap[old] = len(remap)
    for index, value in enumerate(result["events"]):
        violations, cascade, located = _event_violations(document, value, mentions)
        if located is not None and not violations:
            span = (located["field"], located["start"], located["end"])
            if span in spans:
                violations.append("EVENT_DUPLICATE")
            spans.add(span)
        if violations:
            discards.append(
                {
                    "group": "events",
                    "index": index,
                    "violations": violations,
                    "cascade_from_mentions": cascade,
                    "element_sha256": fingerprint(value),
                }
            )
            continue
        event = dict(value)
        event["mention_indices"] = [remap[i] for i in value["mention_indices"]]
        for key in ("location_index", "date_index"):
            if value[key] is not None:
                event[key] = remap[value[key]]
        kept_events.append(event)
    candidate = deepcopy(decoded)
    candidate["result"]["mentions"] = [
        value
        for value, state in zip(result["mentions"], mentions, strict=True)
        if not state["discarded"]
    ]
    candidate["result"]["events"] = kept_events
    counts = {
        "mentions_proposed": len(result["mentions"]),
        "events_proposed": len(result["events"]),
        "mentions_kept": len(candidate["result"]["mentions"]),
        "events_kept": len(kept_events),
    }
    return candidate, discards, counts


def reidentify_extraction(
    value: dict[str, Any], document: PreparedDocument, classification: ClassificationResult
) -> dict[str, Any]:
    """The C1-v3 producer identity, with ids recomputed exactly as S49 does."""
    extraction = replace(
        ExtractionResult.from_mapping(value), method=A06_METHOD, version=A06_VERSION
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
    extraction.validate(document, classification)
    return extraction.to_mapping()


def reidentify_summary(
    value: dict[str, Any], document: PreparedDocument, upstream: dict[str, Any]
) -> dict[str, Any]:
    summary = replace(SummaryResult.from_mapping(value), method=A08_METHOD, version=A08_VERSION)
    summary.validate(
        document,
        ClassificationResult.from_mapping(upstream["classification"]),
        ExtractionResult.from_mapping(upstream["extraction"]),
        authorized=True,
    )
    return summary.to_mapping()


def _verdict(value: dict[str, Any] | None, reason: str | None) -> dict[str, Any]:
    return {"accepted": value is not None, "reason": reason}


def evaluate_a06(
    wire: str,
    document: PreparedDocument,
    upstream: dict[str, Any],
    instant: datetime,
    variant: str,
) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    """One A06 variant over one retained response: (C1-v3 result or None, audit record)."""
    if variant not in VARIANTS:
        raise ContractError("C1V3_UNKNOWN_VARIANT")
    original, reason = _canonical("extraction", wire, document, upstream, instant)
    audit: dict[str, Any] = {
        "stage": "A06",
        "variant": variant,
        "validator": {
            "canonical": "s51-c1-v2-canonical-parser",
            "v1": V1_RULES if "V1" in variant else None,
            "v2": V2_RULES if "V2" in variant else None,
        },
        "response_sha256": fingerprint(wire),
        "verdict_original": _verdict(original, reason),
        "typographic": [],
        "discards": [],
        "counts": None,
        "v1_residual_rejection": False,
    }
    decoded = _envelope(wire, "extraction")
    candidate_wire, final, final_reason = wire, original, reason
    discards: list[dict[str, Any]] = []
    counts: dict[str, int] | None = None
    if "V2" in variant:
        audit["verdict_after_v2"] = audit["verdict_original"]
    if decoded is not None and variant != "P":
        candidate = decoded
        if "V2" in variant:
            candidate, audit["typographic"] = _apply_v2(candidate, document, ("mentions", "events"))
            if any(item["verdict_after"] == MATCH for item in audit["typographic"]):
                candidate_wire = _wire(candidate)
                final, final_reason = _canonical(
                    "extraction", candidate_wire, document, upstream, instant
                )
                audit["verdict_after_v2"] = _verdict(final, final_reason)
        if "V1" in variant:
            filtered, discards, counts = _apply_v1(candidate, document)
            if discards:
                candidate_wire = _wire(filtered)
            final, final_reason = _canonical(
                "extraction", candidate_wire, document, upstream, instant
            )
            audit["v1_residual_rejection"] = final is None
    audit["discards"], audit["counts"] = discards, counts
    if final is None:
        status = REJECTED
        result = None
    elif counts is not None and discards and counts["mentions_kept"] + counts["events_kept"] == 0:
        status, final_reason, result = ALL_DISCARDED, "V1_ALL_PROPOSED_ELEMENTS_DISCARDED", None
    else:
        status = PARTIAL if discards else ACCEPTED
        classification = ClassificationResult.from_mapping(upstream["classification"])
        result = reidentify_extraction(final, document, classification)
    audit["status"] = status
    audit["reason"] = final_reason
    audit["upstream_kind"] = (
        None
        if result is None
        else "EMPTY"
        if not result["mentions"] and not result["events"]
        else "PARTIAL"
        if status == PARTIAL
        else "COMPLETE"
    )
    audit["typographic_matches"] = sum(
        1 for t in audit["typographic"] if t["verdict_after"] == MATCH
    )
    audit["result_sha256"] = None if result is None else result["result_sha256"]
    return result, audit


def evaluate_a08(
    wire: str,
    document: PreparedDocument,
    upstream: dict[str, Any],
    instant: datetime,
    validator: str,
) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    """The A08 validator of a variant (original or V2) over the retained A08 response."""
    if validator not in {"original", "V2"}:
        raise ContractError("C1V3_UNKNOWN_A08_VALIDATOR")
    original, reason = _canonical("summarization", wire, document, upstream, instant)
    audit: dict[str, Any] = {
        "stage": "A08",
        "validator": validator,
        "response_sha256": fingerprint(wire),
        "verdict_original": _verdict(original, reason),
        "typographic": [],
    }
    final, final_reason = original, reason
    decoded = _envelope(wire, "summarization")
    if validator == "V2":
        if decoded is not None:
            candidate, audit["typographic"] = _apply_v2(decoded, document, ("evidence",))
            if any(item["verdict_after"] == MATCH for item in audit["typographic"]):
                final, final_reason = _canonical(
                    "summarization", _wire(candidate), document, upstream, instant
                )
        audit["verdict_after_v2"] = _verdict(final, final_reason)
    result = None if final is None else reidentify_summary(final, document, upstream)
    audit["status"] = REJECTED if result is None else ACCEPTED
    audit["reason"] = final_reason
    audit["summary_status"] = None if result is None else result["status"]
    audit["typographic_matches"] = sum(
        1 for t in audit["typographic"] if t["verdict_after"] == MATCH
    )
    audit["result_sha256"] = None if result is None else result["result_sha256"]
    return result, audit


def evaluate_all_a06(
    wire: str, document: PreparedDocument, upstream: dict[str, Any], instant: datetime
) -> dict[str, tuple[dict[str, Any] | None, dict[str, Any]]]:
    return {
        variant: evaluate_a06(wire, document, upstream, instant, variant) for variant in VARIANTS
    }

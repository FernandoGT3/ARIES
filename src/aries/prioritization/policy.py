"""Política prospectiva ordinal de revisão; não calcula risco sanitário."""

import re
from dataclasses import dataclass

from aries.contracts import ContractError
from aries.extraction.contracts import ExtractionResult
from aries.extraction.rules import EVENT_PATTERNS

METHOD = "conservative-review"
VERSION = "amr-evidence-v1"
STATES = ("NO_SUPPORTED_SIGNAL", "AMR_MENTION_REVIEW", "AMR_EVENT_CANDIDATE_REVIEW")
LIMITATIONS = (
    "EXPERIMENTAL_REVIEW_PRIORITY_NOT_HEALTH_RISK",
    "LEXICAL_ABSENCE_NOT_AMR_ABSENCE",
    "LEXICAL_MENTIONS_NOT_NORMALIZED",
    "LIMITED_ENGLISH_GRAMMAR_AND_CROSS_SENTENCE_CONTEXT",
    "REPEATED_MENTIONS_NOT_INDEPENDENT_EVIDENCE",
    "CANDIDATE_EVENTS_NOT_CONFIRMED",
    "HUMAN_VALIDATION_NOT_PERFORMED",
)


@dataclass(frozen=True)
class EventReview:
    event_id: str
    negation: str
    uncertainty: str
    reason_code: str


@dataclass(frozen=True)
class TriageDecision:
    review_priority: int
    mention_ids: tuple[str, ...]
    event_reviews: tuple[EventReview, ...]
    reason_code: str


def decide(extraction: ExtractionResult) -> TriageDecision:
    """Recebe extração já validada; revalida afirmação na cláusula, sem gerar eventos."""
    if (extraction.method, extraction.version) != ("rule-extractor", "limited-en-v1"):
        raise ContractError("priority: método de extração não suportado por esta política")
    mentions = {m.mention_id: m for m in extraction.mentions if m.category == "resistance"}
    reviews = []
    patterns = dict(EVENT_PATTERNS)
    for event in sorted(extraction.events, key=lambda e: e.event_id):
        local_amr = any(mid in mentions for mid in event.mention_ids)
        match = re.fullmatch(patterns[event.event_type], event.text, re.I)
        groups = match.groupdict() if match else {}
        if event.negation == "explicit" or groups.get("negative"):
            reason = "NEGATED_EVENT"
        elif event.uncertainty == "explicit" or groups.get("uncertain"):
            reason = "UNCERTAIN_EVENT"
        elif event.event_type not in {"resistance_detection", "surveillance"} or not local_amr:
            reason = "NO_DIRECT_AMR_RELATION"
        elif match is None:
            reason = "AFFIRMATION_NOT_SUPPORTED_BY_GRAMMAR"
        else:
            reason = "AFFIRMATIVE_AMR_EVENT"
        reviews.append(EventReview(event.event_id, event.negation, event.uncertainty, reason))
    priority = (
        2 if any(e.reason_code == "AFFIRMATIVE_AMR_EVENT" for e in reviews) else int(bool(mentions))
    )
    return TriageDecision(
        priority,
        tuple(sorted(mentions)),
        tuple(reviews),
        (
            "NO_SUPPORTED_RESISTANCE_MENTION",
            "RESISTANCE_MENTION_ONLY",
            "SUPPORTED_AFFIRMATIVE_AMR_EVENT",
        )[priority],
    )

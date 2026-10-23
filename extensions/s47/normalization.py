"""Small local lexical vocabulary, complementary to immutable S32 evidence."""

from dataclasses import asdict, dataclass
from typing import Any
from unicodedata import normalize as unicode_normalize

from aries.classification.contracts import ClassificationResult
from aries.contracts import ContractError
from aries.extraction.contracts import ExtractionResult
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint

VERSION = "s47-lexical-v1"


@dataclass(frozen=True)
class Term:
    identifier: str
    name: str
    category: str
    aliases: tuple[str, ...]
    justification: str = "Local engineering equivalence; existing S32 lexicon, not an ontology ID"


TERMS = (
    Term("aries:ecoli", "Escherichia coli", "microorganism", ("Escherichia coli", "E. coli")),
    Term("aries:saureus", "Staphylococcus aureus", "microorganism", ("Staphylococcus aureus",)),
    Term("aries:colistin", "colistin", "antimicrobial", ("colistin",)),
    Term("aries:blakpc", "blaKPC", "resistance", ("blaKPC",)),
    Term("aries:blandm", "blaNDM", "resistance", ("blaNDM",)),
)
# Short abbreviations are intentionally unresolved; never invent candidate identities.
AMBIGUOUS = {"sa", "ec", "ab"}


def key(text: str) -> str:
    return unicode_normalize("NFC", text).casefold()


def vocabulary() -> dict[str, Any]:
    return {"version": VERSION, "terms": [asdict(t) for t in TERMS]}


def resolve(text: str, category: str) -> tuple[str, list[str]]:
    if key(text) in AMBIGUOUS:
        return "AMBIGUOUS", []
    if category not in {t.category for t in TERMS}:
        return "INCOMPATIBLE", []
    matches = [
        t.identifier for t in TERMS if t.category == category and key(text) in map(key, t.aliases)
    ]
    return ("NORMALIZED" if len(matches) == 1 else "AMBIGUOUS" if matches else "UNKNOWN"), matches


def normalize(
    document: PreparedDocument, classification: ClassificationResult, extraction: ExtractionResult
) -> dict[str, Any]:
    extraction.validate(document, classification)
    return {
        "schema": VERSION,
        "vocabulary_sha256": fingerprint(vocabulary()),
        "extraction_sha256": extraction.to_mapping()["result_sha256"],
        "mentions": [
            {
                "original": asdict(m),
                "status": resolve(m.text, m.category)[0],
                "canonical_ids": resolve(m.text, m.category)[1],
            }
            for m in extraction.mentions
        ],
        "events": [asdict(event) for event in extraction.events],
        "scientific_validation": "NOT_PERFORMED",
    }


def validate(value: dict[str, Any], extraction: ExtractionResult) -> None:
    """Verify stored decisions/references; never invoke the normalization agent."""
    if (
        set(value)
        != {
            "schema",
            "vocabulary_sha256",
            "extraction_sha256",
            "mentions",
            "events",
            "scientific_validation",
        }
        or value["schema"] != VERSION
        or value["vocabulary_sha256"] != fingerprint(vocabulary())
        or value["extraction_sha256"] != extraction.to_mapping()["result_sha256"]
        or fingerprint(value["events"]) != fingerprint([asdict(e) for e in extraction.events])
        or value["scientific_validation"] != "NOT_PERFORMED"
        or len(value["mentions"]) != len(extraction.mentions)
    ):
        raise ContractError("NORMALIZATION_LINEAGE_MISMATCH")
    for item, mention in zip(value["mentions"], extraction.mentions, strict=True):
        status, identifiers = resolve(mention.text, mention.category)
        if item != {"original": asdict(mention), "status": status, "canonical_ids": identifiers}:
            raise ContractError("NORMALIZATION_DECISION_MISMATCH")

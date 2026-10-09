"""Vocabulário prospectivo limitado; nenhuma regra selecionada pelos labels reais."""

import re
from dataclasses import asdict
from datetime import date

from aries.classification.contracts import ClassificationResult, EvidenceSpan, PreparedReference
from aries.extraction.contracts import CandidateEvent, ExtractionResult, Mention
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint

# Normalização é somente o alias explícito abaixo, não ligação a uma ontologia.
VOCABULARY: dict[str, dict[str, tuple[str, ...]]] = {
    "microorganism": {
        "Escherichia coli": ("Escherichia coli", "E. coli"),
        "Klebsiella pneumoniae": ("Klebsiella pneumoniae", "K. pneumoniae"),
        "Staphylococcus aureus": ("Staphylococcus aureus", "S. aureus"),
        "Salmonella": ("Salmonella",),
        "Acinetobacter baumannii": ("Acinetobacter baumannii", "A. baumannii"),
        "Pseudomonas aeruginosa": ("Pseudomonas aeruginosa", "P. aeruginosa"),
    },
    "antimicrobial": {
        "antibiotic": ("antibiotic", "antibiotics"),
        "carbapenem": ("carbapenem", "carbapenems"),
        "colistin": ("colistin",),
        "ciprofloxacin": ("ciprofloxacin",),
        "penicillin": ("penicillin", "penicillins"),
        "cephalosporin": ("cephalosporin", "cephalosporins"),
    },
    "resistance": {
        "antimicrobial resistance": ("antimicrobial resistance",),
        "antibiotic resistance": ("antibiotic resistance",),
        "carbapenem resistance": ("carbapenem resistance", "carbapenem-resistant"),
        "multidrug-resistant": ("multidrug-resistant",),
        "blaKPC": ("blaKPC",),
        "blaNDM": ("blaNDM",),
        "mcr-1": ("mcr-1",),
    },
    "one_health": {
        "human": ("human", "humans"),
        "animal": ("animal", "animals", "livestock", "poultry"),
        "environment": ("environmental", "wastewater", "sewage"),
    },
    "location": {name: (name,) for name in ("Brazil", "France", "Germany", "Portugal", "Europe")},
}
PATHOGENS = "|".join(re.escape(x) for x in VOCABULARY["microorganism"])
RESISTANCE = r"(?:antimicrobial resistance|antibiotic resistance|carbapenem resistance)"
PLACES = "|".join(VOCABULARY["location"])
QUALIFIER = r"(?:(?P<negative>No evidence of|No) |(?P<uncertain>Possible|Suspected) )?"
ATTRIBUTES = rf"(?: in (?P<place>{PLACES}))?(?: on (?P<date>\d{{4}}-\d{{2}}-\d{{2}}))?"
EVENT_PATTERNS = (
    (
        "outbreak",
        QUALIFIER
        + rf"(?:an? )?outbreak of (?P<subject>{PATHOGENS})(?: was reported)?"
        + ATTRIBUTES,
    ),
    (
        "resistance_detection",
        rf"(?P<subject>{RESISTANCE}) was (?:(?P<negative>not) )?(?:(?P<uncertain>possibly) )?detected(?: in (?P<organism>{PATHOGENS}))?"
        + ATTRIBUTES,
    ),
    (
        "surveillance",
        rf"Surveillance of (?P<subject>{RESISTANCE}) was (?:(?P<negative>not) )?conducted"
        + ATTRIBUTES,
    ),
)


class RuleExtractor:
    method = "rule-extractor"
    version = "limited-en-v1"

    def extract(
        self, document: PreparedDocument, classification: ClassificationResult
    ) -> ExtractionResult:
        classification.validate(document)
        reference = PreparedReference.of(document)
        mentions: list[Mention] = []
        events: list[CandidateEvent] = []
        # Idioma não inferido: somente declaração explícita English.
        if document.language in {"en", "eng"}:
            for field in ("normalized_title", "prepared_text"):
                text = getattr(document, field) or ""
                candidates: list[tuple[int, int, str, str, str]] = []
                for category, vocabulary in VOCABULARY.items():
                    for normalized, aliases in vocabulary.items():
                        for alias in aliases:
                            for match in re.finditer(
                                r"(?<![\w-])" + re.escape(alias) + r"(?![\w-])", text, re.I
                            ):
                                candidates.append(
                                    (
                                        match.start(),
                                        match.end(),
                                        category,
                                        normalized,
                                        "lexicon:" + normalized,
                                    )
                                )
                for match in re.finditer(r"(?<![\w-])\d{4}-\d{2}-\d{2}(?![\w-])", text):
                    try:
                        date.fromisoformat(match[0])
                    except ValueError:
                        continue
                    candidates.append((match.start(), match.end(), "date", match[0], "iso-date"))
                accepted: list[tuple[int, int]] = []
                for start, end, category, normalized, rule in sorted(
                    candidates, key=lambda c: (c[0], -(c[1] - c[0]), c[2], c[4])
                ):
                    if any(start < b and a < end for a, b in accepted):
                        continue
                    accepted.append((start, end))
                    span = EvidenceSpan(field=field, start=start, end=end)
                    mid = fingerprint(
                        [
                            reference.snapshot_sha256,
                            self.method,
                            self.version,
                            category,
                            asdict(span),
                            rule,
                        ]
                    )
                    mentions.append(Mention(mid, category, text[start:end], span, normalized, rule))
                # Somente frases completas da gramática; coocorrência não cria relação.
                for sentence in re.finditer(r"[^.!?\n]+", text):
                    if sentence.end() < len(text) and text[sentence.end()] == "?":
                        continue
                    clause = sentence[0].strip()
                    offset = sentence.start() + len(sentence[0]) - len(sentence[0].lstrip())
                    for event_type, pattern in EVENT_PATTERNS:
                        event_match = re.fullmatch(pattern, clause, re.I)
                        if event_match is None:
                            continue
                        groups = event_match.groupdict()
                        span = EvidenceSpan(field=field, start=offset, end=offset + len(clause))
                        related = [
                            m
                            for m in mentions
                            if m.evidence.field == field
                            and span.start <= m.evidence.start < m.evidence.end <= span.end
                        ]
                        location = next(
                            (m.mention_id for m in related if m.category == "location"), None
                        )
                        when = next((m.mention_id for m in related if m.category == "date"), None)
                        if groups.get("date") and when is None:
                            continue  # Data impossível não sustenta evento dessa gramática.
                        rule = "clause:" + event_type
                        eid = fingerprint(
                            [
                                reference.snapshot_sha256,
                                self.method,
                                self.version,
                                rule,
                                asdict(span),
                            ]
                        )
                        events.append(
                            CandidateEvent(
                                eid,
                                event_type,
                                clause,
                                span,
                                tuple(m.mention_id for m in related),
                                location,
                                when,
                                "explicit" if groups.get("negative") else "not_detected",
                                "explicit" if groups.get("uncertain") else "not_detected",
                                rule,
                            )
                        )
        result = ExtractionResult(
            reference,
            classification.result_sha256,
            self.method,
            self.version,
            tuple(mentions),
            tuple(events),
        )
        result.validate(document, classification)
        return result

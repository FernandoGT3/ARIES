"""ENGINEERING BASELINE; regras lexicais experimentais, sem validade científica medida."""

import re
from collections.abc import Callable
from datetime import datetime, timezone

from aries.classification.contracts import (
    GUIDE_VERSION,
    TASK_VERSION,
    ClassificationResult,
    Decision,
    EvidenceSpan,
    Label,
    PreparedReference,
)
from aries.preprocessing import PreparedDocument

_AMR = re.compile(
    r"\b(?:antimicrobial resistance|antibiotic resistance|resistência antimicrobiana|resistência a antibióticos)\b",
    re.IGNORECASE,
)
_AMBIGUOUS = re.compile(r"\b(?:AMR|One Health|Saúde Única)\b", re.IGNORECASE)
_LANGUAGE = re.compile(r"(?:pt|por|en|eng)(?:-(?:[A-Za-z]{2}|[0-9]{3}))?", re.IGNORECASE)


class RuleBaselineClassifier:
    classifier_id = "rule-baseline"
    version = "rule-baseline-v1"
    configuration_version = "rules-pt-en-v1"
    task_version = TASK_VERSION
    label_guide_version = GUIDE_VERSION

    def __init__(self, *, now: Callable[[], datetime] = lambda: datetime.now(timezone.utc)) -> None:
        self.now = now

    def classify(self, document: PreparedDocument) -> ClassificationResult:
        reference = PreparedReference.of(document)
        decision, label = Decision.ABSTAINED, None
        evidence: tuple[EvidenceSpan, ...] = ()
        body = document.prepared_text
        if document.language is None or not _LANGUAGE.fullmatch(document.language):
            reason = "UNSUPPORTED_OR_UNKNOWN_LANGUAGE"
        elif body is None or not body.strip():
            reason = "INSUFFICIENT_CONTENT"
        elif any(warning.endswith(":markup_preserved") for warning in document.warnings):
            reason = "UNSUPPORTED_MARKUP"
        elif match := _AMR.search(body):
            decision, label, reason = Decision.CLASSIFIED, Label.RELEVANT, "EXPLICIT_AMR_PHRASE"
            evidence = (EvidenceSpan(field="prepared_text", start=match.start(), end=match.end()),)
        elif _AMR.search(document.normalized_title or ""):
            reason = "TITLE_ONLY_SIGNAL"
        elif _AMBIGUOUS.search(body) or _AMBIGUOUS.search(document.normalized_title or ""):
            reason = "AMBIGUOUS_SCOPE"
        else:
            decision, label, reason = Decision.CLASSIFIED, Label.IRRELEVANT, "NO_RULE_MATCH"
            # Intervalo examinado, não prova científica da ausência de resistência.
            evidence = (EvidenceSpan(field="prepared_text", start=0, end=len(body)),)
        result = ClassificationResult(
            prepared=reference,
            classifier_id=self.classifier_id,
            classifier_version=self.version,
            configuration_version=self.configuration_version,
            task_version=self.task_version,
            label_guide_version=self.label_guide_version,
            decision=decision,
            label=label,
            reason_code=reason,
            evidence=evidence,
            created_at=self.now(),
        )
        result.validate(document)
        return result

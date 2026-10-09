"""Seleção prospectiva v1: sentenças literais, até três trechos/1200 caracteres."""

import re

from aries.classification.contracts import ClassificationResult, EvidenceSpan, PreparedReference
from aries.extraction.contracts import ExtractionResult
from aries.preprocessing import PreparedDocument
from aries.summarization.contracts import SummaryEvidence, SummaryResult


def sentences(text: str, field: str = "prepared_text") -> tuple[SummaryEvidence, ...]:
    """Não separa dentro de aspas/parênteses nem abreviações comuns; ignora cauda incompleta."""
    result = []
    start = 0
    stack: list[str] = []
    pairs = {"(": ")", "[": "]", "{": "}", "“": "”", "‘": "’"}
    for i, char in enumerate(text):
        apostrophe = (
            char == "'"
            and i > 0
            and text[i - 1].isalnum()
            and ((i + 1 < len(text) and text[i + 1].isalnum()) or not stack)
        )
        if char in {'"', "'"} and not apostrophe:
            if stack and stack[-1] == char:
                stack.pop()
            else:
                stack.append(char)
        elif char in pairs:
            stack.append(pairs[char])
        elif stack and char == stack[-1]:
            stack.pop()
        if stack or char not in ".!?\"'”’)]}":
            continue
        prefix = text[start : i + 1].rstrip("\"'”’)]}")
        if not prefix.endswith((".", "!", "?")):
            continue
        if i + 1 < len(text) and not text[i + 1].isspace():
            continue
        if re.search(
            r"(?:\b[A-Za-z]|\b(?:Dr|Mr|Mrs|Ms|Prof|vs|etc|al)|\be\.g|\bi\.e)\.$", prefix, re.I
        ):
            continue
        left = start + len(text[start : i + 1]) - len(text[start : i + 1].lstrip())
        if left < i + 1:
            result.append(
                SummaryEvidence(
                    text[left : i + 1], EvidenceSpan(field=field, start=left, end=i + 1)
                )
            )
        start = i + 1
    return tuple(result)


class ExtractiveBaseline:
    method = "extractive-baseline"
    version = "sentence-en-v1"

    def summarize(
        self,
        document: PreparedDocument,
        classification: ClassificationResult,
        extraction: ExtractionResult,
        *,
        authorized: bool,
    ) -> SummaryResult:
        extraction.validate(document, classification)
        selected: list[SummaryEvidence] = []
        if not authorized:
            status = "TEXT_NOT_AUTHORIZED"
        elif (
            not (document.prepared_text or "").strip()
            and not (document.normalized_title or "").strip()
        ):
            status = "TEXT_UNAVAILABLE"
        elif document.language not in {"en", "eng"}:
            status = "UNSUPPORTED_LANGUAGE"
        else:
            candidates = sentences(document.prepared_text or "")

            def score(e: SummaryEvidence) -> tuple[int, int]:
                count = sum(
                    e.span.start <= m.evidence.start < m.evidence.end <= e.span.end
                    for m in extraction.mentions
                    if m.evidence.field == e.span.field
                )
                return -count, e.span.start

            seen = set()
            for candidate in sorted(candidates, key=score):
                key = candidate.text.casefold()
                if (
                    key in seen
                    or len(candidate.text) + sum(len(e.text) + 2 for e in selected) > 1200
                ):
                    continue
                selected.append(candidate)
                seen.add(key)
                if len(selected) == 3:
                    break
            selected.sort(key=lambda e: e.span.start)
            # Título completo somente como fallback; sem recorte ou nova redação.
            title = document.normalized_title or ""
            if not selected and title.strip() and len(title.strip()) <= 1200:
                left = len(title) - len(title.lstrip())
                selected.append(
                    SummaryEvidence(
                        title.strip(),
                        EvidenceSpan(field="normalized_title", start=left, end=len(title.rstrip())),
                    )
                )
            status = "SUMMARIZED" if selected else "NO_SUITABLE_SENTENCE"

        def covered(span: EvidenceSpan) -> bool:
            return any(
                e.span.field == span.field and e.span.start <= span.start < span.end <= e.span.end
                for e in selected
            )

        result = SummaryResult(
            PreparedReference.of(document),
            classification.result_sha256,
            extraction.to_mapping()["result_sha256"],
            self.method,
            self.version,
            status,
            tuple(selected),
            tuple(m.mention_id for m in extraction.mentions if covered(m.evidence)),
            tuple(e.event_id for e in extraction.events if covered(e.evidence)),
        )
        result.validate(document, classification, extraction, authorized=authorized)
        return result

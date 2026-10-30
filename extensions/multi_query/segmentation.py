"""Pinned WordPiece segmentation with exact character coverage and pure replay."""

from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Any

from s48.embedding import ARTIFACTS, descriptor
from s48.retrieval import query_text
from tokenizers import Tokenizer

from aries.contracts import ContractError
from aries.extraction.workflow import file_hash
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint
from aries.summarization.baseline import sentences

VERSION = "wordpiece-covered-spans-v1"


@dataclass(frozen=True)
class Policy:
    useful_tokens: int = 210
    overlap_tokens: int = 35
    max_segments: int = 24
    max_characters: int = 60000
    max_total_tokens: int = 6000
    top_k: int = 3
    max_hits: int = 3
    rrf_k: int = 60

    def __post_init__(self) -> None:
        if any(type(v) is not int for v in asdict(self).values()) or not (
            32 <= self.useful_tokens <= 254
            and 0 <= self.overlap_tokens < self.useful_tokens // 2
            and 1 <= self.max_segments <= 32
            and 1 <= self.max_characters <= 60000
            and 1 <= self.max_total_tokens <= 8192
            and 1 <= self.top_k <= 3
            and 0 <= self.max_hits <= 3
            and self.rrf_k == 60
        ):
            raise ContractError("MULTI_QUERY_POLICY_BUDGET")


class Segmenter:
    def __init__(self, tokenizer_path: Path) -> None:
        if file_hash(tokenizer_path) != ARTIFACTS["tokenizer.json"]:
            raise ContractError("TOKENIZER_ARTIFACT_MISMATCH")
        self.tokenizer = Tokenizer.from_file(str(tokenizer_path))
        self.tokenizer.no_truncation()
        self.tokenizer.no_padding()
        self.identity = {
            "artifact_sha256": ARTIFACTS["tokenizer.json"],
            "configuration_sha256": fingerprint(self.tokenizer.to_str()),
            "special_tokens": True,
            "truncation": False,
            "offset_unit": "unicode-codepoint",
        }

    def split(self, doc: PreparedDocument, policy: Policy) -> list[dict[str, Any]]:
        text = query_text(doc)
        if len(text) > policy.max_characters:
            raise ContractError("QUERY_CHARACTER_BUDGET")
        if not text.strip():
            return []
        # Short queries use precisely the historical title + newline + body input.
        whole = self.tokenizer.encode(text)
        boundaries = [s.span.end for s in sentences(text, "prepared_text")]
        result: list[dict[str, Any]] = []
        start, total = 0, 0
        while start < len(text):
            remaining = text[start:]
            tokens = self.tokenizer.encode(remaining, add_special_tokens=False)
            end = len(text)
            if (
                not (start == 0 and len(whole.ids) <= 256)
                and len(tokens.ids) > policy.useful_tokens
            ):
                end = start + tokens.offsets[policy.useful_tokens - 1][1]
                preferred = [b for b in boundaries if start < b <= end]
                if preferred:
                    candidate = preferred[-1]
                    if (
                        len(self.tokenizer.encode(text[start:candidate]).ids)
                        >= policy.useful_tokens // 2 + 2
                    ):
                        end = candidate
            # WordPiece may split inside a word; verify the actual substring again.
            while end > start and len(self.tokenizer.encode(text[start:end]).ids) > 256:
                end -= 1
            if end <= start:
                raise ContractError("QUERY_SEGMENT_NO_PROGRESS")
            encoded = self.tokenizer.encode(text[start:end])
            total += len(encoded.ids)
            if len(result) >= policy.max_segments or total > policy.max_total_tokens:
                raise ContractError("QUERY_SEGMENT_OR_TOKEN_BUDGET")
            spans = []
            offset = 0
            for field in ("normalized_title", "prepared_text"):
                value = getattr(doc, field) or ""
                if not value:
                    continue
                if offset:
                    offset += 1  # query_text separator, not primary document evidence
                a, b = max(start, offset), min(end, offset + len(value))
                if a < b:
                    spans.append({"field": field, "start": a - offset, "end": b - offset})
                offset += len(value)
            value = {
                "version": VERSION,
                "policy": asdict(policy),
                "document_id": doc.source_document_id,
                "document_version": doc.source_document_version,
                "raw_sha256": doc.input_sha256,
                "prepared_id": doc.prepared_id,
                "prepared_sha256": doc.output_sha256,
                "query_sha256": fingerprint(text),
                "tokenizer": self.identity,
                "encoder": descriptor(),
                "order": len(result),
                "start": start,
                "end": end,
                "field_spans": spans,
                "text": text[start:end],
                "text_sha256": fingerprint(text[start:end]),
                "tokens_with_specials": len(encoded.ids),
            }
            result.append({**value, "segment_id": fingerprint(value)})
            if end == len(text):
                break
            offsets = self.tokenizer.encode(text[start:end], add_special_tokens=False).offsets
            following = end
            if policy.overlap_tokens and len(offsets) > policy.overlap_tokens:
                following = start + offsets[-policy.overlap_tokens][0]
            if following <= start:
                raise ContractError("QUERY_SEGMENT_NO_PROGRESS")
            start = following
        return result


def projection(doc: PreparedDocument, segment: dict[str, Any]) -> PreparedDocument:
    """Retrieval-only view; never passed to an agent or admitted as primary evidence."""
    return replace(doc, normalized_title=None, prepared_text=segment["text"])

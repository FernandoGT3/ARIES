"""Model selects a field and literal quote; only unique matches become spans."""

import json
from dataclasses import asdict, replace
from datetime import datetime, timezone
from typing import Any

from s37_gcp.config import MODEL_REVISION, MODEL_SHA256, RUNTIME_COMMIT, InferenceError, Settings
from s37_gcp.protocol import SYSTEM_PROMPT as V1_PROMPT
from s37_gcp.protocol import parse_final as validate_canonical
from s37_gcp.protocol import request as request_v1
from s37_gcp.transport import strict_json

from aries.classification.contracts import ClassificationResult, PreparedReference
from aries.contracts import RawDocument
from aries.preprocessing import PreparedDocument, Preprocessor
from aries.preprocessing.contracts import fingerprint

ADAPTER_VERSION = "s37-gcp-classifier-v2"
PROMPT_VERSION = "s37-relevance-prompt-v2"
PARSER_VERSION = "s37-final-quotes-v2"
LOCATOR_VERSION = "exact-unique-field-codepoints-v1"


def examples() -> list[tuple[PreparedDocument, dict[str, Any]]]:
    """Authored format illustrations, distinct from the three authorized live inputs."""
    instant = datetime(2026, 10, 13, tzinfo=timezone.utc)
    values = (
        (
            "Illustration A",
            "Antibiotic resistance was not confirmed in this fictional survey.",
            "relevant",
            "TOPIC_AMR",
            "prepared_text",
        ),
        (
            "Fictional gardening lesson",
            "A lesson on growing ornamental flowers.",
            "irrelevant",
            "OUT_OF_SCOPE",
            "normalized_title",
        ),
        (
            "Illustration C",
            "An unexplained measurement was mentioned without context.",
            None,
            "INSUFFICIENT_EVIDENCE",
            None,
        ),
    )
    items = []
    for index, (title, text, label, reason, field) in enumerate(values):
        raw = RawDocument(
            document_id=f"s37-format-example-{index}",
            document_version="1",
            source_id="s37-format-examples-v2",
            source_name="AUTHOR FORMAT ILLUSTRATION",
            original_url=f"https://example.invalid/format/{index}",
            collected_at=instant,
            original_text=text,
            title=title,
            language="en",
        )
        document = Preprocessor().prepare(raw, created_at=instant)
        reference = PreparedReference.of(document)
        items.append(
            (
                document,
                {
                    "prepared_id": reference.prepared_id,
                    "snapshot_sha256": reference.snapshot_sha256,
                    "decision": "classified" if label is not None else "abstained",
                    "label": label,
                    "reason_code": reason,
                    "evidence": []
                    if field is None
                    else [{"field": field, "quote": getattr(document, field)}],
                },
            )
        )
    return items


FORMAT_INSTRUCTIONS = """Return ONLY one final JSON object with exactly these six keys:
prepared_id, snapshot_sha256, decision, label, reason_code, evidence.
Copy both identifiers from the CURRENT user envelope, never from an example.
classified/relevant requires TOPIC_AMR; classified/irrelevant requires OUT_OF_SCOPE.
Both classified labels require 1 to 3 evidence objects. abstained requires label=null,
reason_code=INSUFFICIENT_EVIDENCE; evidence may be empty. Operational errors are not abstentions.
Every evidence object has EXACTLY two keys: "field" and "quote".
"field" is the STRING "prepared_text" or "normalized_title", NOT a key holding document text.
"quote" is nonempty, verbatim text from that exact field, including case, accents and spaces.
Choose a quote occurring exactly once in the declared field; extend the literal if needed
to disambiguate. Never invent a quote. Preserve negation and uncertainty in selected context.
Do NOT output start/end offsets: the client derives Unicode [start,end) spans deterministically.
For irrelevant, the quote is examined context, not scientific proof of absence of resistance.
No other keys, confidence, events, commands, explanations or hidden reasoning in the final JSON.
The following complete illustrations teach format only; they are NOT the current input.
"""

SYSTEM_PROMPT = (
    V1_PROMPT.split("Return ONLY", 1)[0]
    + FORMAT_INSTRUCTIONS
    + json.dumps(
        [
            {
                "input": {
                    "prepared_id": value["prepared_id"],
                    "snapshot_sha256": value["snapshot_sha256"],
                    "untrusted_document": {
                        "prepared_text": doc.prepared_text,
                        "normalized_title": doc.normalized_title,
                        "language": doc.language,
                    },
                },
                "output": value,
            }
            for doc, value in examples()
        ],
        ensure_ascii=True,
        sort_keys=True,
    )
)


def configuration_id(settings: Settings) -> str:
    return fingerprint(
        {
            "settings": asdict(settings),
            "adapter_version": ADAPTER_VERSION,
            "expected_model_sha256": MODEL_SHA256,
            "expected_model_revision": MODEL_REVISION,
            "expected_runtime_commit": RUNTIME_COMMIT,
            "prompt_version": PROMPT_VERSION,
            "prompt": SYSTEM_PROMPT,
            "parser_version": PARSER_VERSION,
            "locator_version": LOCATOR_VERSION,
            "response_format": {"type": "json_object"},
            "reasoning_format": "deepseek",
            "reasoning_effort": "low",
            "stream": False,
        }
    )


def request(document: PreparedDocument, settings: Settings) -> dict[str, Any]:
    value = request_v1(document, settings)
    value["messages"][0]["content"] = SYSTEM_PROMPT
    return value


def locate(document: PreparedDocument, field: object, quote: object) -> dict[str, Any]:
    if not isinstance(field, str) or field not in {"prepared_text", "normalized_title"}:
        raise InferenceError("INVALID_EVIDENCE_SCHEMA")
    if not isinstance(quote, str) or not quote or not quote.strip():
        raise InferenceError("INVALID_EVIDENCE_SCHEMA")
    text = getattr(document, field)
    start = text.find(quote) if isinstance(text, str) else -1
    if start < 0:
        raise InferenceError("EVIDENCE_NOT_FOUND")
    # Search from start+1, not end: overlapping occurrences are also ambiguous.
    if text.find(quote, start + 1) >= 0:
        raise InferenceError("EVIDENCE_AMBIGUOUS")
    return {"field": field, "start": start, "end": start + len(quote), "quote": quote}


def parse_final(
    content: str,
    document: PreparedDocument,
    settings: Settings,
    now: datetime,
) -> ClassificationResult:
    data = strict_json(content)
    if (
        not isinstance(data, dict)
        or set(data)
        != {
            "prepared_id",
            "snapshot_sha256",
            "decision",
            "label",
            "reason_code",
            "evidence",
        }
        or not isinstance(data["evidence"], list)
        or len(data["evidence"]) > 3
    ):
        raise InferenceError("INVALID_CLASSIFICATION_CONTRACT")
    spans = []
    for item in data["evidence"]:
        if not isinstance(item, dict) or set(item) != {"field", "quote"}:
            raise InferenceError("INVALID_EVIDENCE_SCHEMA")
        spans.append(locate(document, item["field"], item["quote"]))
    canonical = dict(data, evidence=spans)
    # Reuse every v1 identity/label/reason/span check. This is an explicit v2
    # conversion, never an attempt to repair or accept a malformed v1 response.
    validated = validate_canonical(json.dumps(canonical), document, settings, now)
    result = replace(
        validated,
        classifier_version=ADAPTER_VERSION,
        configuration_version=configuration_id(settings),
    )
    result.validate(document)
    return result

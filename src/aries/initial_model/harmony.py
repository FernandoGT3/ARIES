"""Renderização explícita e projeção final; análise interna permanece apenas em memória."""

import json
from typing import Any

from aries.initial_model.control import canonical
from aries.initial_model.semantics import OutputValidationError
from aries.initial_model.semantics import output_require as require

START = "<|start|>"
END = "<|end|>"
CHANNEL = "<|channel|>"
MESSAGE = "<|message|>"
RETURN = "<|return|>"
PROBE_INPUT = {"text": "Three paper triangles are on an empty desk. This is artificial text."}
PROBE_TASK = 'Technical transport probe only. Return final JSON {"status":"ok","count":3}.'
PROBE_SCHEMA = {
    "type": "object",
    "properties": {"status": {"const": "ok"}, "count": {"const": 3}},
    "required": ["status", "count"],
    "additionalProperties": False,
}


def render(task: str, item: dict[str, Any], schema: dict[str, Any]) -> str:
    # JSON escapes preserve decoded data, but prevent document-supplied Harmony delimiters.
    data = canonical({"document": item, "output_schema": schema}).decode().replace("<", "\\u003c")
    system = "Reasoning: medium\n\n# Valid channels: analysis, final. Channel must be included."
    return (
        START
        + "system"
        + MESSAGE
        + system
        + END
        + START
        + "developer"
        + MESSAGE
        + task
        + END
        + START
        + "user"
        + MESSAGE
        + data
        + END
        + START
        + "assistant"
    )


def strict_json(raw: str) -> dict[str, Any]:
    def pairs(items: list[tuple[str, Any]]) -> dict[str, Any]:
        require(len(items) == len({key for key, _ in items}), "S29_DUPLICATE_JSON_KEY")
        return dict(items)

    def invalid_constant(_: str) -> None:
        require(False, "S29_INVALID_FINAL_JSON", "syntax_malformed_count")

    try:
        value = json.loads(raw, object_pairs_hook=pairs, parse_constant=invalid_constant)
    except OutputValidationError:
        raise
    except (ValueError, TypeError):
        raise OutputValidationError("S29_INVALID_FINAL_JSON", "syntax_malformed_count") from None
    require(isinstance(value, dict), "S29_FINAL_OBJECT_REQUIRED", "schema_validation_failure_count")
    assert isinstance(value, dict)
    return value


def final_json(raw: str) -> dict[str, Any]:
    """Aceita apenas analysis opcional seguido de final e EOG; nunca retorna analysis."""
    suffix = " [end of text]\n"
    stream = raw.rstrip("\n") + "\n"
    require(stream.endswith(suffix), "S29_MISSING_EOG")
    stream = stream[: -len(suffix)]
    prefix = CHANNEL + "analysis" + MESSAGE
    if stream.startswith(prefix):
        boundary = END + START + "assistant"
        require(stream.count(boundary) == 1, "S29_INVALID_HARMONY_SEQUENCE")
        _, stream = stream.split(boundary, 1)
    prefix = CHANNEL + "final" + MESSAGE
    require(stream.startswith(prefix) and stream.endswith(RETURN), "S29_FINAL_CHANNEL_REQUIRED")
    final = stream[len(prefix) : -len(RETURN)]
    require("<|" not in final, "S29_UNEXPECTED_CONTROL_TOKEN")
    return strict_json(final)


def probe_response(value: dict[str, Any]) -> None:
    require(
        set(value) == {"status", "count"}
        and value["status"] == "ok"
        and type(value["count"]) is int
        and value["count"] == 3,
        "S29_PROBE_SCHEMA",
        "schema_validation_failure_count",
    )


def item_response(value: dict[str, Any], item: dict[str, Any]) -> None:
    require(
        set(value) == {"label", "needs_review", "review_reason", "rationale", "evidence"},
        "S29_FINAL_FIELDS",
        "schema_validation_failure_count",
    )
    require(
        type(value["needs_review"]) is bool, "S29_REVIEW_TYPE", "schema_validation_failure_count"
    )
    require(
        value["label"] in ("relevant", "irrelevant", None)
        and value["review_reason"] in (None, "INSUFFICIENT_OR_AMBIGUOUS_EVIDENCE"),
        "S29_LABEL_REASON_ENUM",
        "schema_validation_failure_count",
    )
    require(
        isinstance(value["rationale"], str) and 1 <= len(value["rationale"]) <= 1000,
        "S29_RATIONALE_SCHEMA",
        "schema_validation_failure_count",
    )
    spans = value["evidence"]
    require(
        isinstance(spans, list) and len(spans) <= 20,
        "S29_EVIDENCE_SCHEMA",
        "schema_validation_failure_count",
    )
    for span in spans:
        require(
            isinstance(span, dict) and set(span) == {"field", "start", "end"},
            "S29_SPAN_FIELDS",
            "schema_validation_failure_count",
        )
        require(
            span["field"] in ("prepared_text", "normalized_title")
            and type(span["start"]) is int
            and type(span["end"]) is int
            and span["start"] >= 0
            and span["end"] >= 1,
            "S29_SPAN_SCHEMA",
            "schema_validation_failure_count",
        )
    require(
        (value["label"] is None and value["review_reason"] == "INSUFFICIENT_OR_AMBIGUOUS_EVIDENCE")
        if value["needs_review"]
        else (value["label"] in ("relevant", "irrelevant") and value["review_reason"] is None),
        "S29_REVIEW_COUPLING",
    )
    require(bool(value["rationale"].strip()), "S29_RATIONALE")
    require(bool(spans) or value["needs_review"], "S29_EVIDENCE")
    for span in spans:
        field = span["field"]
        require(
            isinstance(item.get(field), str) and span["start"] < span["end"] <= len(item[field]),
            "S29_SPAN_BOUNDS",
        )

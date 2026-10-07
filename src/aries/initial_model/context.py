"""Gate de capacidade dos inputs S25; não chama inferência, não altera documentos."""

from typing import Any

from aries.initial_model.control import configuration, digest, require
from aries.initial_model.executor import GptOssExecutor
from aries.initial_model.harmony import render
from aries.machine_executor.executor import check_real_rights
from aries.provisional_labeling.contracts import PASSES, Source


def output_schema() -> dict[str, Any]:
    return {
        "type": "object",
        "properties": {
            "label": {"enum": ["relevant", "irrelevant", None]},
            "needs_review": {"type": "boolean"},
            "review_reason": {"enum": [None, "INSUFFICIENT_OR_AMBIGUOUS_EVIDENCE"]},
            "rationale": {"type": "string", "minLength": 1, "maxLength": 1000},
            "evidence": {
                "type": "array",
                "maxItems": 20,
                "items": {
                    "type": "object",
                    "properties": {
                        "field": {"enum": ["prepared_text", "normalized_title"]},
                        "start": {"type": "integer", "minimum": 0},
                        "end": {"type": "integer", "minimum": 1},
                    },
                    "required": ["field", "start", "end"],
                    "additionalProperties": False,
                },
            },
        },
        "required": ["label", "needs_review", "review_reason", "rationale", "evidence"],
        "additionalProperties": False,
    }


def item_prompt(request: dict[str, Any], index: int) -> str:
    # S25 PROMPT remains byte-for-byte unchanged; this explicit transport instruction
    # scopes the one stateless call. Application envelope/identities are not model-generated.
    task = (
        request["prompt"]
        + "\n"
        + request["protocol_texts"]["task_guide"]
        + "\n"
        + request["protocol_texts"]["annotation_protocol"]
    )
    task += (
        "\nTRANSPORT S29: nesta chamada isolada processe somente o item fornecido. "
        "Retorne no canal final somente label, needs_review, review_reason, rationale e evidence. "
        "O futuro coordenador de execução compõe o envelope S25 de 60 registros. "
        "Não emita IDs, campos de proveniência ou raciocínio interno."
    )
    return render(task, request["items"][index]["input"], output_schema())


def check_context(
    source: Source, requests: dict[str, Any], executor: GptOssExecutor
) -> dict[str, Any]:
    require(set(requests) == set(PASSES), "S29_BOTH_ORDERS_REQUIRED")
    original = digest(requests)
    rows: dict[str, int] = {}
    orders = []
    for pass_id in PASSES:
        request = requests[pass_id]
        check_real_rights(source, request, pass_id)
        order = [r["input"]["example_id"] for r in request["items"]]
        require(len(order) == len(set(order)) == 60, "S29_MEMBERSHIP")
        orders.append(order)
        for index, item in enumerate(request["items"]):
            count = executor.count_tokens(item_prompt(request, index))
            require(type(count) is int and count > 0, "S29_EXACT_TOKENIZER_REQUIRED")
            key = item["input"]["example_id"]
            if key in rows:
                require(rows[key] == count, "S29_ORDER_CHANGED_PROMPT")
            rows[key] = count
    require(
        len(rows) == 60 and set(orders[0]) == set(orders[1]) and orders[0] != orders[1],
        "S29_PRESENTATIONS_MEMBERSHIP",
    )
    require(digest(requests) == original, "S29_INPUT_MUTATED")
    c = configuration()
    maximum = max(rows.values())
    over = sum(n + c["max_output_tokens"] > c["context_tokens"] for n in rows.values())
    return {
        "schema_version": "s29-context-capacity-v1",
        "status": "PASS" if over == 0 else "FAIL",
        "documents_checked": 60,
        "presentations_checked": 2,
        "tokenizer_calls": 120,
        "max_input_tokens": maximum,
        "reserved_output_tokens": c["max_output_tokens"],
        "max_total_projected_tokens": maximum + c["max_output_tokens"],
        "effective_context": c["context_tokens"],
        "over_limit": over,
        "truncation": False,
        "inference_executed": False,
        "descriptor_sha256": digest(executor.describe()),
        "requests_sha256": original,
    }

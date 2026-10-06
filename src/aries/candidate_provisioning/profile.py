"""Configuração fixa antes do primeiro probe; nenhuma busca de hiperparâmetros."""

from typing import Any

from aries.machine_executor.benchmark import benchmark
from aries.machine_executor.contracts import PARAMETERS


def configuration() -> dict[str, Any]:
    c = dict.fromkeys((*PARAMETERS, "backend_options", "model_options"))
    result: dict[str, Any] = dict(c)
    result.update(
        temperature=0.2,
        top_p=0.9,
        top_k=40,
        seed=11,
        max_output_tokens=512,
        context_tokens=8192,
        stop=[],
        grammar="JSON_SCHEMA_PER_TASK_V1",
        batch=512,
        quantization="Q4_K_M",
        precision="GGUF Q4_K_M; KV f16",
        device="CPU",
        threads=8,
        gpu_layers=0,
        backend_options={
            "timeout_seconds": 300,
            "retry_count": 0,
            "repeat_penalty": 1.0,
            "min_p": 0.0,
            "samplers": ["top_k", "top_p", "temperature"],
            "ubatch": 512,
            "threads_batch": 8,
            "context_shift": False,
            "offline": True,
            "warmup": False,
            "transport": "completion-cli-chatml-v1",
            "parse": "strict-json-no-repair",
        },
    )
    return result


def benchmark_transport() -> dict[str, Any]:
    """Freeze the future wire schema/rendering without running any case."""
    span = {
        "type": "object",
        "properties": {
            "field": {"type": "string", "enum": ["normalized_title", "prepared_text"]},
            "start": {"type": "integer", "minimum": 0},
            "end": {"type": "integer", "minimum": 1},
        },
        "required": ["field", "start", "end"],
        "additionalProperties": False,
    }
    return {
        "version": "s27-benchmark-transport-v1",
        "prompt_rendering": "ChatML explicit system=prompt_text(); user=canonical JSON input; assistant generation prefix; no model-specific default system prompt",
        "input_serialization": "json.dumps(input,ensure_ascii=True,sort_keys=True,separators=(',',':'))",
        "json_schema": {
            "type": "object",
            "properties": {
                "label": {"enum": ["relevant", "irrelevant", None]},
                "needs_review": {"type": "boolean"},
                "evidence": {"type": "array", "items": span, "minItems": 1, "maxItems": 20},
                "rationale_rule": {"type": "string", "enum": sorted(benchmark()["rules"])},
            },
            "required": ["label", "needs_review", "evidence", "rationale_rule"],
            "additionalProperties": False,
        },
        "post_validation": "Unchanged S26 assess; bounds, null/abstention coupling and exact fixture comparison remain mandatory",
        "context_overflow": "FAIL_NO_TRUNCATION_NO_CONTEXT_SHIFT",
        "stop": "GGUF EOG; max_output exhaustion is failure; no additional stop strings",
        "reasoning": "NOT_APPLICABLE_NO_HIDDEN_REASONING_REQUESTED",
        "malformed": "FAIL_NO_REPAIR_NO_RETRY",
        "probe_scope": "minimal alternate JSON schema only; full benchmark schema not executed in S27",
    }

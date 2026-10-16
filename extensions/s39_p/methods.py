"""Registro fechado; transporte de fixture nunca abre socket ou instancia HttpTransport."""

import json
from dataclasses import asdict, dataclass
from typing import Any

from s37_gcp.config import MODEL_SHA256, RUNTIME_COMMIT, InferenceError, Settings
from s37_gcp.transport import Reply
from s37_gcp_v2.adapter import LlamaClassifier
from s37_gcp_v2.protocol import ADAPTER_VERSION, PARSER_VERSION, PROMPT_VERSION, configuration_id

from aries.classification import RuleBaselineClassifier
from aries.classification.contracts import Classifier, object_fields
from aries.contracts import ContractError

SCENARIOS = ("standard", "disagree", "invalid", "timeout", "unexpected")


@dataclass(frozen=True)
class Method:
    name: str
    mode: str
    scenario: str = "standard"

    def __post_init__(self) -> None:
        if (self.name, self.mode) not in {
            ("RULE_BASELINE", "EXECUTE"),
            ("LLM_EXPERIMENTAL", "SIMULATED"),
            ("LLM_EXPERIMENTAL", "HISTORICAL_REPLAY"),
            ("LLM_EXPERIMENTAL", "LIVE_BLOCKED"),
            ("LLM_EXPERIMENTAL", "NOT_EXECUTED"),
        } or self.scenario not in SCENARIOS:
            raise ContractError("METHOD_NOT_REGISTERED")
        if self.mode != "SIMULATED" and self.scenario != "standard":
            raise ContractError("SCENARIO_REQUIRES_SIMULATION")

    def descriptor(self) -> dict[str, Any]:
        baseline = self.name == "RULE_BASELINE"
        return {
            **asdict(self),
            "registry_version": "s39-method-registry-v1",
            "classifier_id": "rule-baseline" if baseline else "s37-gcp-llama",
            "classifier_version": RuleBaselineClassifier.version if baseline else ADAPTER_VERSION,
            "configuration_version": RuleBaselineClassifier.configuration_version
            if baseline
            else configuration_id(Settings()),
            "configuration": {"rules": "rules-pt-en-v1"} if baseline else asdict(Settings()),
            "task_version": RuleBaselineClassifier.task_version,
            "label_guide_version": RuleBaselineClassifier.label_guide_version,
            "output_contract": "ClassificationResult/1",
            "prompt_version": None if baseline else PROMPT_VERSION,
            "parser_version": None if baseline else PARSER_VERSION,
            "expected_model_sha256": None if baseline else MODEL_SHA256,
            "expected_runtime_commit": None if baseline else RUNTIME_COMMIT,
            "simulation_version": "s39-wire-fixtures-v1" if self.mode == "SIMULATED" else None,
        }

    @classmethod
    def from_mapping(cls, value: dict[str, Any]) -> "Method":
        try:
            method = cls(value["name"], value["mode"], value["scenario"])
        except (KeyError, TypeError) as error:
            raise ContractError("INVALID_METHOD") from error
        if value != method.descriptor():
            raise ContractError("METHOD_VERSION_OR_CONFIGURATION_MISMATCH")
        return method


class SyntheticTransport:
    """SIMULAÇÃO DE CLASSIFICADOR LLM, respostas autorais; zero tokens/modelo reais."""

    def __init__(self, scenario: str) -> None:
        self.scenario = scenario

    def request(self, method: str, path: str, payload: dict[str, Any] | None = None) -> Reply:
        if (method, path) != ("POST", "/v1/chat/completions") or payload is None:
            raise ContractError("SIMULATION_OPERATION_NOT_ALLOWED")
        if self.scenario == "timeout":
            raise InferenceError("READ_TIMEOUT")
        if self.scenario == "unexpected":
            raise RuntimeError("synthetic unexpected failure")
        envelope = json.loads(payload["messages"][1]["content"])
        text = envelope["untrusted_document"]["prepared_text"]
        abstain = text.startswith("AMR was")
        relevant = text.startswith("Synthetic study") and self.scenario != "disagree"
        content = {
            "prepared_id": envelope["prepared_id"],
            "snapshot_sha256": envelope["snapshot_sha256"],
            "decision": "abstained" if abstain else "classified",
            "label": None if abstain else "relevant" if relevant else "irrelevant",
            "reason_code": "INSUFFICIENT_EVIDENCE"
            if abstain
            else "TOPIC_AMR"
            if relevant
            else "OUT_OF_SCOPE",
            "evidence": [] if abstain else [{"field": "prepared_text", "quote": text}],
        }
        if self.scenario == "invalid":
            content.pop("label")
        return Reply(
            {
                "model": "gpt-oss-20b",
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {"role": "assistant", "content": json.dumps(content)},
                    }
                ],
            },
            0.0,
            0.0,
        )  # Valores da interface fake; não publicados como telemetria observada.


def instantiate(method: Method) -> Classifier:
    if method.name == "RULE_BASELINE":
        return RuleBaselineClassifier()
    if method.mode == "SIMULATED":
        return LlamaClassifier(SyntheticTransport(method.scenario), Settings())
    raise ContractError("METHOD_HAS_NO_EXECUTOR_IN_THIS_INCREMENT")


def check_identity(result: Any, descriptor: dict[str, Any]) -> None:
    for key, attribute in (
        ("classifier_id", "classifier_id"),
        ("classifier_version", "classifier_version"),
        ("configuration_version", "configuration_version"),
        ("task_version", "task_version"),
        ("label_guide_version", "label_guide_version"),
    ):
        if getattr(result, attribute) != descriptor[key]:
            raise ContractError("RESULT_METHOD_IDENTITY_MISMATCH")


def method_list(values: object) -> list[Method]:
    if not isinstance(values, list) or not 1 <= len(values) <= 2:
        raise ContractError("ONE_OR_TWO_METHODS_REQUIRED")
    result = [
        Method.from_mapping(object_fields(v, set(Method("RULE_BASELINE", "EXECUTE").descriptor())))
        for v in values
    ]
    if len({m.name for m in result}) != len(result):
        raise ContractError("DUPLICATE_METHOD")
    return result

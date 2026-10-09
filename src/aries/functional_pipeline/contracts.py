"""Read model privado; contratos científicos anteriores permanecem independentes."""

from collections import Counter
from copy import deepcopy
from dataclasses import asdict, dataclass
from typing import Any

from aries.classification import RuleBaselineClassifier
from aries.classification.contracts import ClassificationResult, PreparedReference
from aries.contracts import ContractError
from aries.extraction.contracts import ExtractionResult
from aries.extraction.rules import RuleExtractor
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint
from aries.prioritization.contracts import PriorityAssessment
from aries.prioritization.workflow import queue_for
from aries.summarization.baseline import ExtractiveBaseline
from aries.summarization.contracts import SummaryResult

SCHEMA = "functional-integration-v1"
STAGES = ("preparation", "classification", "extraction", "summarization", "prioritization")
MODES = ("OFFLINE_PIPELINE_EXECUTION", "EXISTING_RESULTS_CONSOLIDATION")


def stage(value: dict[str, Any] | None, error: str | None = None) -> dict[str, Any]:
    return {
        "status": "SUCCEEDED" if value is not None else "FAILED" if error else "SKIPPED",
        "error_code": error,
        "result": value,
    }


@dataclass(frozen=True)
class FunctionalAnalysisResult:
    document_id: str
    document_version: str
    prepared_id: str
    source: dict[str, Any]
    rights_reference: str
    stages: dict[str, Any]

    def to_mapping(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def of(cls, context: dict[str, Any], prepared: PreparedDocument) -> "FunctionalAnalysisResult":
        return cls(
            prepared.source_document_id,
            prepared.source_document_version,
            prepared.prepared_id,
            context["source"],
            context["rights_reference"],
            {name: stage(None) for name in STAGES},
        )

    @classmethod
    def from_mapping(cls, value: dict[str, Any]) -> "FunctionalAnalysisResult":
        try:
            return cls(**value)
        except TypeError as error:
            raise ContractError("integration: contrato inválido") from error

    def validate(self, context: dict[str, Any], prepared: PreparedDocument) -> None:
        expected = self.of(context, prepared).to_mapping()
        actual = self.to_mapping()
        if {k: v for k, v in actual.items() if k != "stages"} != {
            k: v for k, v in expected.items() if k != "stages"
        } or set(self.stages) != set(STAGES):
            raise ContractError("integration: identidade/contexto divergente")
        failed = False
        values: dict[str, Any] = {}
        for name in STAGES:
            item = self.stages[name]
            if set(item) != {"status", "error_code", "result"}:
                raise ContractError("integration: etapa inválida")
            if failed:
                if item != stage(None):
                    raise ContractError("integration: sucessor de falha não pode executar")
                continue
            if item["status"] == "FAILED":
                if item != stage(None, name.upper() + "_FAILED_OR_INVALID"):
                    raise ContractError("integration: falha sem código válido")
                failed = True
                continue
            if item["status"] != "SUCCEEDED" or item["error_code"] is not None:
                raise ContractError("integration: etapa ausente sem falha antecedente")
            value = item["result"]
            if name == "preparation":
                PreparedReference.from_mapping(value).validate(prepared)
            elif name == "classification":
                values[name] = ClassificationResult.from_mapping(value)
                values[name].validate(prepared)
                baseline = RuleBaselineClassifier
                if (
                    value["classifier_id"],
                    value["classifier_version"],
                    value["configuration_version"],
                    value["task_version"],
                    value["label_guide_version"],
                ) != (
                    baseline.classifier_id,
                    baseline.version,
                    baseline.configuration_version,
                    baseline.task_version,
                    baseline.label_guide_version,
                ):
                    raise ContractError("integration: baseline de classificação incompatível")
            elif name == "extraction":
                values[name] = ExtractionResult.from_mapping(value)
                values[name].validate(prepared, values["classification"])
                if (value["method"], value["version"]) != (
                    RuleExtractor.method,
                    RuleExtractor.version,
                ):
                    raise ContractError("integration: extrator incompatível")
            elif name == "summarization":
                values[name] = SummaryResult.from_mapping(value)
                values[name].validate(
                    prepared, values["classification"], values["extraction"], authorized=True
                )
                if (value["method"], value["version"]) != (
                    ExtractiveBaseline.method,
                    ExtractiveBaseline.version,
                ):
                    raise ContractError("integration: sumarizador incompatível")
            else:
                PriorityAssessment.from_mapping(value).validate(
                    prepared,
                    values["classification"],
                    values["extraction"],
                    values["summarization"],
                    authorized=True,
                )


def logical_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result = deepcopy(rows)
    for row in result:
        value = row["stages"]["classification"]["result"]
        if value is not None:
            del value["created_at"]  # já excluído do hash canônico S12
    return sorted(result, key=lambda r: r["prepared_id"])


def aggregates(rows: list[dict[str, Any]]) -> tuple[dict[str, Any], dict[str, Any]]:
    if len({r["prepared_id"] for r in rows}) != len(rows) or not rows:
        raise ContractError("integration: conjunto vazio/duplicado")
    priority_rows = []
    labels: Counter[str] = Counter()
    scores: Counter[str] = Counter()
    extractions: Counter[str] = Counter()
    summaries: Counter[str] = Counter()
    mentions = events = spans = errors = 0
    for row in rows:
        steps = row["stages"]
        c, e, s, p = (steps[n]["result"] for n in STAGES[1:])
        errors += any(v["status"] == "FAILED" for v in steps.values())
        if c:
            labels[c["label"] or "abstained"] += 1
        if e:
            extractions[e["state"]] += 1
            mentions += len(e["mentions"])
            events += len(e["events"])
        if s:
            summaries[s["status"]] += 1
            spans += len(s["evidence"])
        if p:
            scores[str(p["decision"]["review_priority"])] += 1
        priority_rows.append(
            {
                "prepared_id": row["prepared_id"],
                "assessment": p,
                "state": p["state"] if p else "PROCESSING_ERROR",
                "error_code": None if p else "UPSTREAM_OR_PRIORITY_FAILURE",
            }
        )
    queue = queue_for(priority_rows)
    return queue, {
        "documents": len(rows),
        "sources": dict(Counter(r["source"]["source_name"] for r in rows)),
        "labels": dict(labels),
        "extractions": dict(extractions),
        "mentions": mentions,
        "candidate_events": events,
        "summaries": dict(summaries),
        "evidence_spans": spans,
        "scores": {str(i): scores[str(i)] for i in range(3)},
        "review_candidates": len(queue["review_items"]),
        "error_count": errors,
        "alert_authorized": False,
        "scientific_evaluation": "NOT_PERFORMED",
        "logical_sha256": fingerprint({"items": logical_rows(rows), "queue": queue}),
    }

"""Comparação offline independente do classifier; fixtures não são benchmark científico."""

from collections.abc import Mapping, Sequence
from typing import Any

from aries.classification.contracts import ClassificationResult, Decision, Label
from aries.classification.corpus import AnnotationStatus, Corpus, Split
from aries.contracts import ContractError
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint


def _ratio(numerator: int, denominator: int) -> dict[str, int | float | None]:
    return {
        "value": numerator / denominator if denominator else None,
        "numerator": numerator,
        "denominator": denominator,
    }


def evaluate(
    corpus: Corpus,
    predictions: Sequence[ClassificationResult],
    documents: Mapping[str, PreparedDocument],
    *,
    split: Split | None = None,
) -> dict[str, Any]:
    """Recusa predições faltantes/duplicadas/incompatíveis; nunca assume negativo."""
    corpus.validate(documents)
    if split is not None and not isinstance(split, Split):
        raise ContractError("evaluation: split inválido")
    partitioned = any(item.split is not None for item in corpus.examples)
    if partitioned != (split is not None):
        raise ContractError("evaluation: seleção de split precisa ser explícita")
    examples = [item for item in corpus.examples if split is None or item.split == split]
    if not examples:
        raise ContractError("evaluation: partição vazia")
    if corpus.provenance == "human" and any(
        item.annotation_status not in {AnnotationStatus.ADJUDICATED, AnnotationStatus.NEEDS_REVIEW}
        for item in examples
    ):
        raise ContractError("evaluation: anotação humana ainda não adjudicada")
    indexed = {}
    policies = set()
    for result in predictions:
        if not isinstance(result, ClassificationResult):
            raise ContractError("evaluation: resultado inválido/erro operacional")
        key = result.prepared.prepared_id
        if key in indexed:
            raise ContractError("evaluation: predição duplicada")
        if (
            result.task_version != corpus.task_version
            or result.label_guide_version != corpus.label_guide_version
        ):
            raise ContractError("evaluation: tarefa/guia incompatível")
        document = documents.get(key)
        if document is None:
            raise ContractError("evaluation: snapshot ausente")
        result.validate(document)
        indexed[key] = result
        policies.add(
            (result.classifier_id, result.classifier_version, result.configuration_version)
        )
    if set(indexed) != {item.prepared.prepared_id for item in examples} or len(policies) != 1:
        raise ContractError("evaluation: predições incompletas/extras ou políticas misturadas")
    matrix = {
        label.value: {column: 0 for column in ("relevant", "irrelevant", "abstained")}
        for label in Label
    }
    unresolved = 0
    for item in examples:
        if item.label is None:
            unresolved += 1
            continue
        prediction = indexed[item.prepared.prepared_id]
        column = (
            prediction.label.value if prediction.label is not None else Decision.ABSTAINED.value
        )
        matrix[item.label.value][column] += 1
    support = {label: sum(row.values()) for label, row in matrix.items()}
    total = sum(support.values())
    abstained = sum(row["abstained"] for row in matrix.values())
    per_class: dict[str, Any] = {}
    for label in Label:
        name = label.value
        other = Label.IRRELEVANT.value if label == Label.RELEVANT else Label.RELEVANT.value
        tp, fp = matrix[name][name], matrix[other][name]
        fn, withheld = matrix[name][other], matrix[name]["abstained"]
        per_class[name] = {
            "support": support[name],
            "true_positive": tp,
            "false_positive": fp,
            "false_negative": fn,
            "abstained_gold": withheld,
            "precision": _ratio(tp, tp + fp),
            "recall_including_abstentions": _ratio(tp, support[name]),
            "f1_including_abstentions": _ratio(2 * tp, 2 * tp + fp + fn + withheld),
        }
    f1_values = [row["f1_including_abstentions"]["value"] for row in per_class.values()]
    overall_classified = sum(result.decision == Decision.CLASSIFIED for result in predictions)
    classifier, version, configuration = next(iter(policies))
    return {
        "evaluation_version": "relevance-evaluation-v1",
        "purpose": "engineering_fixture_check"
        if corpus.provenance == "synthetic"
        else "offline_reference_comparison",
        "corpus_sha256": fingerprint(corpus.to_mapping()),
        "corpus_id": corpus.corpus_id,
        "corpus_version": corpus.corpus_version,
        "task_version": corpus.task_version,
        "label_guide_version": corpus.label_guide_version,
        "classifier_id": classifier,
        "classifier_version": version,
        "configuration_version": configuration,
        "split": split,
        "example_count": len(examples),
        "eligible_count": total,
        "overall_classified_count": overall_classified,
        "overall_abstained_count": len(examples) - overall_classified,
        "overall_coverage": _ratio(overall_classified, len(examples)),
        "overall_abstention_rate": _ratio(len(examples) - overall_classified, len(examples)),
        "metric_population": "resolved references; overall_* includes unresolved references",
        "unresolved_gold_count": unresolved,
        "class_distribution": support,
        "classified_count": total - abstained,
        "abstained_count": abstained,
        "coverage": _ratio(total - abstained, total),
        "abstention_rate": _ratio(abstained, total),
        "confusion_matrix": matrix,
        "per_class": per_class,
        "macro_f1_including_abstentions": (
            sum(float(value) for value in f1_values if value is not None) / len(Label)
            if all(value is not None for value in f1_values)
            else None
        ),
        "missed_relevant_count": matrix["relevant"]["irrelevant"] + matrix["relevant"]["abstained"],
        "undefined_denominator_policy": "null; macro requires both class F1 values",
        "result_fingerprints": {
            item.prepared.prepared_id: item.result_sha256 for item in predictions
        },
    }

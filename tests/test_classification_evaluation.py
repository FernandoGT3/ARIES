"""Métricas calculadas manualmente em exemplos sintéticos; sem benchmark científico."""

from dataclasses import replace

import pytest
from test_classification_corpus import fixtures

from aries.classification.contracts import ClassificationResult, Decision, EvidenceSpan, Label
from aries.classification.corpus import AnnotationStatus, Split
from aries.classification.evaluation import evaluate
from aries.contracts import ContractError


def prediction(example, document, label):
    return ClassificationResult(
        prepared=example.prepared,
        classifier_id="synthetic-predictor",
        classifier_version="test-v1",
        configuration_version="test-config-v1",
        task_version=example.task_version,
        label_guide_version=example.label_guide_version,
        decision=Decision.CLASSIFIED if label is not None else Decision.ABSTAINED,
        label=label,
        reason_code="SYNTHETIC_EXPECTATION",
        evidence=(EvidenceSpan(field="prepared_text", start=0, end=len(document.prepared_text)),)
        if label is not None
        else (),
        created_at=document.created_at,
    )


def sample():
    corpus, docs = fixtures()
    corpus = replace(corpus, examples=tuple(corpus.examples[i] for i in (0, 1, 2, 8)))
    labels = (Label.RELEVANT, None, Label.RELEVANT, Label.IRRELEVANT)
    predictions = [
        prediction(item, docs[item.prepared.prepared_id], label)
        for item, label in zip(corpus.examples, labels, strict=True)
    ]
    return corpus, predictions, docs


def test_metrics_denominators_confusion_and_abstention_hand_calculated():
    corpus, predictions, docs = sample()
    report = evaluate(corpus, predictions, docs)
    assert report["purpose"] == "engineering_fixture_check"
    assert report["confusion_matrix"] == {
        "relevant": {"relevant": 1, "irrelevant": 0, "abstained": 1},
        "irrelevant": {"relevant": 1, "irrelevant": 1, "abstained": 0},
    }
    assert report["coverage"] == {"value": 0.75, "numerator": 3, "denominator": 4}
    assert report["abstention_rate"]["value"] == 0.25
    relevant = report["per_class"]["relevant"]
    assert relevant["precision"]["value"] == 0.5
    assert relevant["recall_including_abstentions"]["value"] == 0.5
    assert relevant["f1_including_abstentions"]["value"] == 0.5
    assert relevant["false_negative"] == 1 and relevant["abstained_gold"] == 1
    assert relevant["false_negative_classified"] == 0
    assert report["per_class"]["irrelevant"]["f1_including_abstentions"]["value"] == pytest.approx(
        2 / 3
    )
    assert report["macro_f1_including_abstentions"] == pytest.approx(7 / 12)
    assert report["missed_relevant_count"] == 1
    assert report["class_distribution"] == {"relevant": 2, "irrelevant": 2}
    assert report["corpus_version"] == corpus.corpus_version and len(report["corpus_sha256"]) == 64
    wrong = replace(
        predictions[1],
        decision=Decision.CLASSIFIED,
        label=Label.IRRELEVANT,
        evidence=(
            EvidenceSpan(
                field="prepared_text",
                start=0,
                end=len(docs[corpus.examples[1].prepared.prepared_id].prepared_text),
            ),
        ),
    )
    changed = evaluate(corpus, [predictions[0], wrong, *predictions[2:]], docs)
    assert changed["per_class"]["relevant"]["false_negative"] == 1
    assert changed["per_class"]["relevant"]["abstained_gold"] == 0
    assert changed["missed_relevant_count"] == 1


def test_undefined_values_not_silently_zero_and_unknown_gold_excluded():
    corpus, docs = fixtures()
    item = corpus.examples[3]  # needs_review; sem rótulo binário.
    unresolved = replace(corpus, examples=(item,))
    report = evaluate(unresolved, [prediction(item, docs[item.prepared.prepared_id], None)], docs)
    assert report["eligible_count"] == 0 and report["unresolved_gold_count"] == 1
    assert report["overall_coverage"]["value"] == 0
    assert report["overall_abstention_rate"]["value"] == 1
    assert report["coverage"] == {"value": None, "numerator": 0, "denominator": 0}
    assert report["macro_f1_including_abstentions"] is None
    positive = corpus.examples[0]
    classified = evaluate(
        replace(corpus, examples=(positive,)),
        [prediction(positive, docs[positive.prepared.prepared_id], Label.RELEVANT)],
        docs,
    )
    assert classified["per_class"]["irrelevant"]["precision"]["value"] is None
    assert classified["macro_f1_including_abstentions"] is None


@pytest.mark.parametrize(
    "failure",
    [
        "missing",
        "extra",
        "duplicate",
        "mixed_model",
        "task",
        "guide",
        "snapshot",
        "operational_error",
    ],
)
def test_evaluation_rejects_invalid_comparisons(failure):
    corpus, predictions, docs = sample()
    if failure == "missing":
        predictions.pop()
    elif failure == "extra":
        extra = fixtures()[0].examples[3]
        predictions.append(prediction(extra, docs[extra.prepared.prepared_id], None))
    elif failure == "duplicate":
        predictions.append(predictions[0])
    elif failure == "mixed_model":
        predictions[0] = replace(predictions[0], classifier_version="different")
    elif failure in {"task", "guide"}:
        predictions[0] = replace(
            predictions[0],
            **{"task_version" if failure == "task" else "label_guide_version": "different"},
        )
    elif failure == "snapshot":
        key = corpus.examples[0].prepared.prepared_id
        docs[key] = replace(docs[key], prepared_text="altered input")
    else:
        predictions[0] = None
    with pytest.raises(ContractError):
        evaluate(corpus, predictions, docs)


def test_partition_requires_explicit_selection_and_draft_not_gold():
    corpus, predictions, docs = sample()
    partitioned = replace(
        corpus, examples=tuple(replace(item, split=Split.TEST) for item in corpus.examples)
    )
    with pytest.raises(ContractError):
        evaluate(partitioned, predictions, docs)
    assert evaluate(partitioned, predictions, docs, split=Split.TEST)["eligible_count"] == 4
    with pytest.raises(ContractError):
        evaluate(partitioned, predictions, docs, split=Split.TRAIN)
    with pytest.raises(ContractError):
        evaluate(corpus, predictions, docs, split=Split.TEST)
    # Apenas um caso de contrato com identidade pseudônima de teste; não anotação real.
    draft = replace(
        corpus.examples[0],
        provenance="human",
        annotation_status=AnnotationStatus.DRAFT,
        annotator_id="test-only-reviewer",
    )
    human_fixture = replace(corpus, provenance="human", examples=(draft,))
    with pytest.raises(ContractError, match="adjudicada"):
        evaluate(human_fixture, predictions[:1], docs)


@pytest.mark.parametrize(
    "labels,expected_matrix,coverage,positive,negative,macro",
    [
        ((Label.RELEVANT, Label.IRRELEVANT), ((1, 0, 0), (0, 1, 0)), 1, (1, 1, 1), (1, 1, 1), 1),
        (
            (Label.RELEVANT, Label.RELEVANT),
            ((1, 0, 0), (1, 0, 0)),
            1,
            (0.5, 1, 2 / 3),
            (None, 0, None),
            None,
        ),
        (
            (Label.IRRELEVANT, Label.IRRELEVANT),
            ((0, 1, 0), (0, 1, 0)),
            1,
            (None, 0, None),
            (0.5, 1, 2 / 3),
            None,
        ),
        ((Label.IRRELEVANT, Label.RELEVANT), ((0, 1, 0), (1, 0, 0)), 1, (0, 0, 0), (0, 0, 0), 0),
        ((None, Label.IRRELEVANT), ((0, 0, 1), (0, 1, 0)), 0.5, (None, 0, None), (1, 1, 1), None),
        ((Label.RELEVANT, None), ((1, 0, 0), (0, 0, 1)), 0.5, (1, 1, 1), (None, 0, None), None),
        ((None, None), ((0, 0, 1), (0, 0, 1)), 0, (None, 0, None), (None, 0, None), None),
    ],
)
def test_primary_metric_edge_cases(labels, expected_matrix, coverage, positive, negative, macro):
    corpus, docs = fixtures()
    corpus = replace(corpus, examples=(corpus.examples[0], corpus.examples[2]))
    predictions = [
        prediction(item, docs[item.prepared.prepared_id], label)
        for item, label in zip(corpus.examples, labels, strict=True)
    ]
    report = evaluate(corpus, predictions, docs)
    assert report["evaluation_version"] == "relevance-evaluation-v2"
    assert report["evaluation_status"] == "complete"
    assert report["error_count"] == report["overall_error_count"] == 0
    assert report["eligible_count"] == report["classified_count"] + report["abstained_count"] == 2
    assert report["coverage"]["value"] == coverage
    assert report["coverage"]["denominator"] == 2
    assert report["abstention_rate"]["value"] == 1 - coverage
    for name, row, values in zip(
        ("relevant", "irrelevant"), expected_matrix, (positive, negative), strict=True
    ):
        assert tuple(report["confusion_matrix"][name].values()) == row
        stats = report["per_class"][name]
        for metric, expected in zip(
            ("precision", "recall_including_abstentions", "f1_including_abstentions"),
            values,
            strict=True,
        ):
            actual = stats[metric]["value"]
            assert actual is None if expected is None else actual == pytest.approx(expected)
        assert (
            stats["false_negative"]
            == stats["false_negative_classified"] + stats["false_negative_abstained"]
        )
        assert stats["false_negative_abstained"] == stats["abstained_gold"] == row[2]
        assert stats["recall_including_abstentions"]["denominator"] == 1
    assert report["macro_f1_including_abstentions"] == macro
    assert report["missed_relevant_count"] == report["per_class"]["relevant"]["false_negative"]
    assert report == evaluate(corpus, predictions, docs)
    assert report == evaluate(corpus, list(reversed(predictions)), docs)


@pytest.mark.parametrize("index", [0, 2])
@pytest.mark.parametrize("label", [Label.RELEVANT, Label.IRRELEVANT, None])
def test_single_gold_class_absent_class_and_null_f1(index, label):
    corpus, docs = fixtures()
    item = corpus.examples[index]
    corpus = replace(corpus, examples=(item,))
    report = evaluate(corpus, [prediction(item, docs[item.prepared.prepared_id], label)], docs)
    present = item.label.value
    absent = "irrelevant" if present == "relevant" else "relevant"
    assert report["class_distribution"] == {present: 1, absent: 0}
    assert report["per_class"][absent]["recall_including_abstentions"] == {
        "value": None,
        "numerator": 0,
        "denominator": 0,
    }
    assert report["per_class"][absent]["f1_including_abstentions"]["value"] is None
    assert report["macro_f1_including_abstentions"] is None
    if label is None or label != item.label:
        assert report["per_class"][present]["precision"]["value"] is None
        assert report["per_class"][present]["f1_including_abstentions"]["value"] is None


def test_operational_errors_keep_full_population_and_suppress_metrics():
    corpus, predictions, docs = sample()
    failed = corpus.examples[0].prepared.prepared_id
    report = evaluate(
        corpus, predictions[1:], docs, operational_errors={failed: "CLASSIFICATION_FAILED"}
    )
    assert report["evaluation_status"] == "incomplete"
    assert report["purpose"] == "engineering_diagnostic" and report["metrics"] is None
    assert report["eligible_count"] == 4
    assert report["classified_count"] == 2 and report["abstained_count"] == 1
    assert report["error_count"] == report["overall_error_count"] == 1
    assert report["operational_errors"] == {failed: "CLASSIFICATION_FAILED"}
    assert (
        "coverage" not in report and "per_class" not in report and "confusion_matrix" not in report
    )
    assert report == evaluate(
        corpus, predictions[1:], docs, operational_errors={failed: "CLASSIFICATION_FAILED"}
    )
    # Remover a falha do manifesto não é uma correção; a lista incompleta continua recusada.
    with pytest.raises(ContractError):
        evaluate(corpus, predictions[1:], docs)
    all_errors = {item.prepared.prepared_id: "CLASSIFICATION_FAILED" for item in corpus.examples}
    failed_run = evaluate(corpus, [], docs, operational_errors=all_errors)
    assert failed_run["error_count"] == failed_run["eligible_count"] == 4
    assert failed_run["classified_count"] == failed_run["abstained_count"] == 0
    assert failed_run["classifier_id"] is None and failed_run["metrics"] is None


def test_unresolved_reference_error_also_makes_comparison_incomplete():
    corpus, docs = fixtures()
    resolved, unknown = corpus.examples[0], corpus.examples[3]
    corpus = replace(corpus, examples=(resolved, unknown))
    predictions = [prediction(resolved, docs[resolved.prepared.prepared_id], Label.RELEVANT)]
    report = evaluate(
        corpus,
        predictions,
        docs,
        operational_errors={unknown.prepared.prepared_id: "CLASSIFICATION_FAILED"},
    )
    assert report["eligible_count"] == report["classified_count"] == 1
    assert report["error_count"] == 0 and report["overall_error_count"] == 1
    assert report["evaluation_status"] == "incomplete" and report["metrics"] is None
    assert "coverage" not in report


@pytest.mark.parametrize(
    "errors",
    [
        {},
        {"unknown": "CLASSIFICATION_FAILED"},
        {"unknown": "private error text"},
        [],
        {"unknown": None},
    ],
)
def test_operational_errors_require_exact_partition_and_safe_codes(errors):
    corpus, predictions, docs = sample()
    with pytest.raises(ContractError):
        evaluate(corpus, predictions[1:], docs, operational_errors=errors)


def test_same_snapshot_cannot_be_both_result_and_error():
    corpus, predictions, docs = sample()
    with pytest.raises(ContractError):
        evaluate(
            corpus,
            predictions,
            docs,
            operational_errors={predictions[0].prepared.prepared_id: "CLASSIFICATION_FAILED"},
        )

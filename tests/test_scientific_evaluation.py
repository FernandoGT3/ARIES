"""Scientific evaluation gate: no reference or failed run never becomes a score."""

import json
from dataclasses import replace
from pathlib import Path

from test_classification_corpus import fixtures
from test_classification_evaluation import prediction

from aries.classification.contracts import Label
from aries.classification.corpus import AnnotationStatus
from aries.classification.scientific import evaluate_reference


def test_unresolved_reference_is_not_evaluated():
    corpus, documents = fixtures()
    item = corpus.examples[3]
    corpus = replace(corpus, examples=(item,))
    report = evaluate_reference(
        corpus,
        [prediction(item, documents[item.prepared.prepared_id], None)],
        documents,
    )
    assert report["status"] == "NOT_EVALUATED"
    assert report["reason"] == "NO_RESOLVED_REFERENCE"
    assert report["resolved_reference_count"] == 0
    assert report["evaluation_report"] is None


def test_synthetic_reference_remains_engineering_only():
    corpus, documents = fixtures()
    item = corpus.examples[0]
    corpus = replace(corpus, examples=(item,))
    report = evaluate_reference(
        corpus,
        [prediction(item, documents[item.prepared.prepared_id], Label.RELEVANT)],
        documents,
    )
    assert report["status"] == "ENGINEERING_ONLY"
    assert report["publication_claim_allowed"] is False
    assert report["evaluation_report"]["purpose"] == "engineering_fixture_check"


def test_human_reference_metrics_still_require_study_gates():
    corpus, documents = fixtures()
    item = replace(
        corpus.examples[0],
        provenance="human",
        annotation_status=AnnotationStatus.ADJUDICATED,
        annotator_id="reviewer-A",
    )
    corpus = replace(corpus, provenance="human", examples=(item,))
    report = evaluate_reference(
        corpus,
        [prediction(item, documents[item.prepared.prepared_id], Label.RELEVANT)],
        documents,
    )
    assert report["status"] == "REFERENCE_EVALUATED"
    assert report["reason"] == "HUMAN_REFERENCE_REQUIRES_STUDY_GATES"
    assert report["publication_claim_allowed"] is False
    assert report["evaluation_report"]["purpose"] == "offline_reference_comparison"


def test_operational_error_suppresses_partial_metrics():
    corpus, documents = fixtures()
    item = corpus.examples[0]
    corpus = replace(corpus, examples=(item,))
    report = evaluate_reference(
        corpus,
        [],
        documents,
        operational_errors={item.prepared.prepared_id: "CLASSIFICATION_FAILED"},
    )
    assert report["status"] == "NOT_EVALUATED"
    assert report["reason"] == "OPERATIONAL_ERRORS_PRESENT"
    assert report["evaluation_report"] is None


def test_supplemental_schema_references_canonical_annotations():
    path = Path("config/scientific-evaluation-metadata-v1.schema.json")
    schema = json.loads(path.read_text())
    assert schema["properties"]["schema_version"]["const"] == ("scientific-evaluation-metadata-v1")
    document = schema["$defs"]["document"]
    annotation = document["properties"]["classification_annotation"]
    assert set(annotation["properties"]) == {
        "status",
        "human_annotation_ids",
        "adjudication_id",
    }
    assert "label" not in annotation["properties"]
    assert set(document["properties"]["domain_annotation"]["properties"]) == {
        "amr_categories",
        "one_health_dimensions",
        "entities",
        "events",
    }

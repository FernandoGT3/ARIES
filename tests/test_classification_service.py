"""P4: lineage real de collectors com transportes sintéticos e falhas explícitas."""

import json
from dataclasses import replace

import pytest
from test_classification_corpus import FIXTURES, fixtures
from test_preprocessing import raw
from test_pubmed import QUERY, FakeTransport
from test_pubmed import collector as pubmed_collector
from test_rss import REQUEST, edit
from test_rss import collector as rss_collector

from aries.__main__ import main
from aries.classification import RuleBaselineClassifier
from aries.classification.contracts import ClassificationError, Label
from aries.classification.service import ClassificationService
from aries.collection import CollectionRequest
from aries.contracts import ExecutionStatus
from aries.ingestion import ingest
from aries.persistence.prepared_sqlite import SQLitePreparedDocumentRepository
from aries.persistence.sqlite import SQLiteDocumentRepository
from aries.preprocessing import Preprocessor
from aries.preprocessing.service import PreparationService
from aries.repository import StorageBusy


def test_pubmed_rss_common_preparation_classifier_and_lineage_unchanged(tmp_path):
    raw_path, prepared_path = tmp_path / "raw", tmp_path / "prepared"
    phrase = "O estudo aborda resistência antimicrobiana."
    with (
        SQLiteDocumentRepository(raw_path) as repository,
        SQLitePreparedDocumentRepository(prepared_path) as prepared,
    ):
        pm = ingest(
            pubmed_collector(FakeTransport(abstract=phrase)),
            CollectionRequest(QUERY, 3, 2),
            repository,
        )
        rss = ingest(
            rss_collector(
                edit(lambda root: setattr(root.find("channel/item/description"), "text", phrase))
            ),
            REQUEST,
            repository,
        )
        selected = [(r.document_id, r.document_version) for r in pm.documents + rss.documents]
        prepared_results = PreparationService(repository, prepared).prepare_batch(selected)
        classifier = RuleBaselineClassifier()
        service = ClassificationService(repository, prepared, classifier)
        before_raw, before_prepared = raw_path.read_bytes(), prepared_path.read_bytes()
        results = [service.classify(item.document.prepared_id) for item in prepared_results]
        assert all(item.execution.status == ExecutionStatus.SUCCEEDED for item in results)
        assert results[0].result.label == results[3].result.label == Label.RELEVANT
        for result, origin in zip(results, prepared_results, strict=True):
            result.result.validate(origin.document)
            source = repository.get(
                origin.document.source_document_id, origin.document.source_document_version
            )
            assert origin.document.matches_source(source)
            assert result.execution.source_id == source.source_id
            assert result.execution.component == "aries.classification"
            assert result.execution.processed_count == 1 and result.execution.error_count == 0
            assert (
                result.to_mapping()["classified_count"] + result.to_mapping()["abstained_count"]
                == 1
            )
            replay = service.classify(origin.document.prepared_id)
            assert replay.result.result_id == result.result.result_id
            assert replay.result.result_sha256 == result.result.result_sha256
            assert replay.execution.execution_id != result.execution.execution_id
        assert raw_path.read_bytes() == before_raw and prepared_path.read_bytes() == before_prepared
        replay_p3 = PreparationService(repository, prepared).prepare_batch(selected)
        assert all(item.execution.duplicate_count == 1 for item in replay_p3)


def test_missing_lineage_invalid_classifier_and_operational_error_not_negative(tmp_path):
    class BrokenClassifier(RuleBaselineClassifier):
        def classify(self, document):
            raise ClassificationError()

    class InvalidClassifier(RuleBaselineClassifier):
        def classify(self, document):
            return replace(super().classify(document), task_version="undeclared-task")

    class BusyPreparedRepository:
        def get(self, prepared_id):
            raise StorageBusy()

    with (
        SQLiteDocumentRepository(tmp_path / "raw") as repository,
        SQLitePreparedDocumentRepository(tmp_path / "prepared") as prepared,
    ):
        source = repository.save(raw(original_text="Resistência antimicrobiana.")).document
        document = prepared.save(Preprocessor().prepare(source)).document
        for classifier, code in [
            (BrokenClassifier(), "CLASSIFICATION_FAILED"),
            (InvalidClassifier(), "INVALID_CLASSIFICATION"),
        ]:
            attempt = ClassificationService(repository, prepared, classifier).classify(
                document.prepared_id
            )
            assert attempt.execution.error_code == code and attempt.result is None
            assert attempt.execution.status == ExecutionStatus.FAILED_TERMINAL
            assert (
                attempt.to_mapping()["classified_count"]
                == attempt.to_mapping()["abstained_count"]
                == 0
            )
        busy = ClassificationService(
            repository, BusyPreparedRepository(), RuleBaselineClassifier()
        ).classify(document.prepared_id)
        assert busy.execution.status == ExecutionStatus.FAILED_RETRYABLE and busy.result is None
        missing = ClassificationService(repository, prepared, RuleBaselineClassifier()).classify(
            "missing"
        )
        assert missing.execution.error_code == "PREPARED_DOCUMENT_NOT_FOUND"
        unknown_origin = prepared.save(replace(document, source_document_id="absent")).document
        missing = ClassificationService(repository, prepared, RuleBaselineClassifier()).classify(
            unknown_origin.prepared_id
        )
        assert missing.execution.error_code == "RAW_DOCUMENT_NOT_FOUND"
        invalid = prepared.save(
            replace(document, transformation_version="test-v2", input_sha256="0" * 64)
        ).document
        mismatch = ClassificationService(repository, prepared, RuleBaselineClassifier()).classify(
            invalid.prepared_id
        )
        assert mismatch.execution.error_code == "LINEAGE_MISMATCH" and mismatch.result is None


def test_classify_cli_offline_and_outputs_contain_no_document_text(tmp_path, capsys):
    raw_path, prepared_path = tmp_path / "raw", tmp_path / "prepared"
    with (
        SQLiteDocumentRepository(raw_path) as repository,
        SQLitePreparedDocumentRepository(prepared_path) as prepared,
    ):
        source = repository.save(raw(original_text="Resistência antimicrobiana.")).document
        document = prepared.save(Preprocessor().prepare(source)).document
    args = [
        "classify",
        "--database",
        str(raw_path),
        "--prepared-database",
        str(prepared_path),
        "--prepared-id",
        document.prepared_id,
    ]
    assert main(args) == 0
    output = capsys.readouterr()
    assert not output.err
    result = json.loads(output.out)
    assert result["result"]["label"] == "relevant"
    assert source.original_text not in output.out and source.original_url not in output.out
    assert source.title not in output.out and str(tmp_path) not in output.out
    assert main(args[:-1] + ["missing"]) == 1
    result = json.loads(capsys.readouterr().err)
    assert (
        result["execution"]["error_code"] == "PREPARED_DOCUMENT_NOT_FOUND"
        and result["result"] is None
    )
    raw_path.write_bytes(b"invalid SQLite storage")
    assert main(args) == 1
    output = capsys.readouterr()
    failure = json.loads(output.err)
    assert failure["execution"]["stage"] == "open_storage"
    assert failure["execution"]["status"] == "failed_terminal"
    assert failure["execution"]["processed_count"] == 0
    assert failure["execution"]["error_count"] == 1
    assert failure["result"] is None
    assert str(tmp_path) not in output.err and not output.out
    raw_path.unlink()
    with pytest.raises(SystemExit) as missing_file:
        main(args)
    assert missing_file.value.code == 2
    assert not raw_path.exists()
    capsys.readouterr()
    with pytest.raises(SystemExit) as error:
        main(["classify", "--help"])
    assert error.value.code == 0


def test_evaluation_cli_separate_from_classifier_and_no_fake_scientific_result(tmp_path, capsys):
    corpus, documents = fixtures()
    classifier = RuleBaselineClassifier()
    predictions = [
        classifier.classify(documents[item.prepared.prepared_id]).to_mapping()
        for item in corpus.examples
    ]
    path = tmp_path / "predictions.json"
    path.write_text(json.dumps(predictions))
    args = [
        "evaluate",
        "--corpus",
        str(FIXTURES / "corpus.json"),
        "--prepared-documents",
        str(FIXTURES / "prepared_documents.json"),
        "--predictions",
        str(path),
    ]
    assert main(args) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["purpose"] == "engineering_fixture_check"
    assert report["per_class"]["relevant"]["false_negative"] > 0  # Limitação lexical deliberada.
    assert report["per_class"]["relevant"]["false_positive"] > 0
    path.write_text('[{"invalid": true}]')
    assert main(args) == 1
    output = capsys.readouterr()
    assert json.loads(output.err)["error_code"] == "INVALID_EVALUATION_INPUT"
    assert str(tmp_path) not in output.err


def test_evaluation_cli_reports_operational_failure_without_partial_metrics(tmp_path, capsys):
    corpus, documents = fixtures()
    classifier = RuleBaselineClassifier()
    failed_id = corpus.examples[0].prepared.prepared_id
    predictions = [
        classifier.classify(documents[item.prepared.prepared_id]).to_mapping()
        for item in corpus.examples[1:]
    ]
    predictions_path = tmp_path / "predictions.json"
    predictions_path.write_text(json.dumps(predictions))
    errors_path = tmp_path / "errors.json"
    errors_path.write_text(json.dumps({failed_id: "CLASSIFICATION_FAILED"}))
    args = [
        "evaluate",
        "--corpus",
        str(FIXTURES / "corpus.json"),
        "--prepared-documents",
        str(FIXTURES / "prepared_documents.json"),
        "--predictions",
        str(predictions_path),
        "--operational-errors",
        str(errors_path),
    ]
    assert main(args) == 1
    output = capsys.readouterr()
    assert not output.out
    diagnostic = json.loads(output.err)
    assert diagnostic["evaluation_status"] == "incomplete"
    assert diagnostic["error_count"] == diagnostic["overall_error_count"] == 1
    assert diagnostic["metrics"] is None and "per_class" not in diagnostic
    assert str(tmp_path) not in output.err
    for invalid in ("null", "[]", '{"invalid": "private failure text"}'):
        errors_path.write_text(invalid)
        assert main(args) == 1
        output = capsys.readouterr()
        assert json.loads(output.err)["error_code"] == "INVALID_EVALUATION_INPUT"
        assert not output.out and str(tmp_path) not in output.err

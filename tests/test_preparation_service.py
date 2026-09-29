"""Mesma preparação para PubMed/RSS, execução explícita e falha parcial offline."""

import json
import sqlite3
from dataclasses import asdict, replace
from datetime import timedelta

import pytest
from test_preprocessing import raw
from test_pubmed import QUERY
from test_pubmed import collector as pubmed_collector
from test_rss import REQUEST, WHEN, edit
from test_rss import collector as rss_collector

from aries.__main__ import main
from aries.collection import CollectionRequest
from aries.contracts import ContractError, ExecutionStatus
from aries.ingestion import ingest
from aries.persistence.prepared_sqlite import SQLitePreparedDocumentRepository
from aries.persistence.sqlite import SQLiteDocumentRepository
from aries.preprocessing import Preprocessor
from aries.preprocessing.service import PreparationService
from aries.repository import SaveOutcome, StorageBusy


def test_both_real_collectors_same_preprocessor_lineage_replay_and_raw_history(tmp_path):
    raw_path, prepared_path = tmp_path / "raw", tmp_path / "prepared"
    processor = Preprocessor()
    with (
        SQLiteDocumentRepository(raw_path) as repository,
        SQLitePreparedDocumentRepository(prepared_path) as prepared,
    ):
        pm = ingest(pubmed_collector(when=WHEN), CollectionRequest(QUERY, 3, 2), repository)
        rss = ingest(rss_collector(), REQUEST, repository)
        selections = [(r.document_id, r.document_version) for r in pm.documents + rss.documents]
        snapshots = [repository.get(*selection) for selection in selections]
        before = [asdict(doc) for doc in snapshots]
        service = PreparationService(repository, prepared, preprocessor=processor, now=lambda: WHEN)
        first = service.prepare_batch(selections)
        assert all(r.execution.status == ExecutionStatus.SUCCEEDED for r in first)
        assert all(r.execution.created_count == 1 for r in first)
        assert len({r.document.prepared_id for r in first}) == 6
        assert first[0].document.content_sha256 == first[3].document.content_sha256
        assert first[1].document.prepared_text is first[4].document.prepared_text is None
        assert first[0].document.language == "por" and first[3].document.language == "pt-BR"
        assert first[5].document.prepared_text == "Descrição sintética & Unicode: ação."
        assert snapshots[5].original_text.startswith("<p>")
        for snapshot, result in zip(snapshots, first, strict=True):
            reread = prepared.get(result.document.prepared_id)
            origin = repository.get(reread.source_document_id, reread.source_document_version)
            assert origin == snapshot and reread.matches_source(origin)
            assert result.execution.source_id == origin.source_id
            assert origin.original_url and origin.metadata_json
            assert origin.published_at_raw == snapshot.published_at_raw
            assert result.execution.stage == "prepare_document"
            assert result.execution.component == "aries.preprocessing"
            assert result.execution.component_version == reread.transformation_version
            assert result.execution.configuration_version == reread.configuration_version
            assert result.execution.started_at == result.execution.finished_at == WHEN
        replay = PreparationService(
            repository, prepared, now=lambda: WHEN + timedelta(seconds=1)
        ).prepare_batch(selections)
        assert all(r.outcome == SaveOutcome.UNCHANGED for r in replay)
        assert [r.document for r in replay] == [r.document for r in first]
        assert not (
            {r.execution.execution_id for r in replay} & {r.execution.execution_id for r in first}
        )
        assert all(
            r.execution.duplicate_count == 1 and r.execution.created_count == 0 for r in replay
        )
        changed = ingest(
            rss_collector(
                edit(
                    lambda root: setattr(
                        root.find("channel/item/description"),
                        "text",
                        "Não houve transmissão; 4 µg/mL.",
                    )
                )
            ),
            REQUEST,
            repository,
        )
        receipt = changed.documents[0]
        updated = service.prepare(receipt.document_id, receipt.document_version)
        assert updated.document.source_document_id == first[3].document.source_document_id
        assert updated.document.prepared_id != first[3].document.prepared_id
        assert prepared.get(first[3].document.prepared_id) == first[3].document
        assert [asdict(repository.get(*selection)) for selection in selections] == before

        # Simula futuro componente versionado; não declara uma v2 real implementada.
        class FutureTestPreprocessor(Preprocessor):
            version = "preprocessing-v2-test"

        future = PreparationService(
            repository, prepared, preprocessor=FutureTestPreprocessor()
        ).prepare(*selections[0])
        assert future.document.prepared_id != first[0].document.prepared_id
        assert future.document.content_sha256 == first[0].document.content_sha256
        assert prepared.get(first[0].document.prepared_id) == first[0].document
    with (
        SQLiteDocumentRepository(raw_path) as repository,
        SQLitePreparedDocumentRepository(prepared_path) as prepared,
    ):
        for result in first + (updated, future):
            derived = prepared.get(result.document.prepared_id)
            assert derived.matches_source(
                repository.get(derived.source_document_id, derived.source_document_version)
            )
    for path in (raw_path, prepared_path):
        with sqlite3.connect(path) as db:
            assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            assert db.execute("PRAGMA foreign_key_check").fetchall() == []
            if path == raw_path:
                assert db.execute("SELECT count(*) FROM documents").fetchone()[0] == 6
                assert db.execute("SELECT count(*) FROM document_versions").fetchone()[0] == 7
                assert db.execute("SELECT count(*) FROM document_collections").fetchone()[0] == 7
                assert db.execute("PRAGMA user_version").fetchone()[0] == 1
            else:
                assert db.execute("SELECT count(*) FROM prepared_documents").fetchone()[0] == 8


def test_partial_batch_missing_snapshot_and_replay_are_explicit(tmp_path):
    with (
        SQLiteDocumentRepository(tmp_path / "raw") as repository,
        SQLitePreparedDocumentRepository(tmp_path / "prepared") as prepared,
    ):
        document = repository.save(raw()).document
        selection = document.document_id, document.document_version
        service = PreparationService(repository, prepared)
        results = service.prepare_batch(
            [selection, (document.document_id, "missing-version"), selection]
        )
        assert results[0].outcome == SaveOutcome.CREATED
        assert results[1].execution.status == ExecutionStatus.FAILED_TERMINAL
        assert results[1].execution.error_code == "RAW_DOCUMENT_NOT_FOUND"
        assert results[1].execution.document_id is results[1].document is None
        assert results[1].requested_document_version == "missing-version"
        assert results[1].execution.processed_count == 0 and results[1].execution.error_count == 1
        assert results[2].outcome == SaveOutcome.UNCHANGED
        assert results[0].execution.processed_count == 1
        encoded = json.dumps(results[0].to_mapping())
        assert document.original_text not in encoded and document.title not in encoded
        assert document.original_url not in encoded
        assert results[0].to_mapping()["output_sha256"] == results[0].document.output_sha256
        with pytest.raises(ContractError):
            service.prepare_batch([])
        with pytest.raises(ContractError):
            service.prepare_batch([selection] * 101)
        with pytest.raises(ContractError):
            service.prepare(document.document_id, "")


def test_preparation_contract_failure_and_recoverable_storage_are_not_negative_classification(
    tmp_path,
):
    class InvalidPreprocessor(Preprocessor):
        def prepare(self, document, *, created_at=None):
            return replace(
                super().prepare(document, created_at=created_at), source_document_version="wrong"
            )

    class BusyRepository:
        def save(self, document):
            raise StorageBusy()

    with (
        SQLiteDocumentRepository(tmp_path / "raw") as repository,
        SQLitePreparedDocumentRepository(tmp_path / "prepared") as prepared,
    ):
        document = repository.save(raw()).document
        selection = document.document_id, document.document_version
        invalid = PreparationService(
            repository, prepared, preprocessor=InvalidPreprocessor()
        ).prepare(*selection)
        assert invalid.execution.error_code == "INVALID_PREPARED_DOCUMENT"
        assert invalid.document is None
        busy = PreparationService(repository, BusyRepository()).prepare(*selection)
        assert busy.execution.status == ExecutionStatus.FAILED_RETRYABLE
        assert busy.execution.error_code == "STORAGE_BUSY"
        assert busy.document is None and busy.execution.created_count == 0


def test_cli_single_replay_partial_batch_and_no_corpus_scan(tmp_path, capsys):
    raw_path, prepared_path = tmp_path / "raw", tmp_path / "prepared"
    with SQLiteDocumentRepository(raw_path) as repository:
        document = repository.save(raw()).document
        repository.save(raw(document_id="not-selected"))
    before = raw_path.read_bytes()
    args = [
        "prepare",
        "--database",
        str(raw_path),
        "--prepared-database",
        str(prepared_path),
        "--document",
        document.document_id,
        document.document_version,
    ]
    assert main(args) == 0
    output = capsys.readouterr()
    assert not output.err
    first = json.loads(output.out)["results"][0]
    assert first["created_count"] == 1 and first["persistence_outcome"] == "created"
    assert main(args) == 0
    replay = json.loads(capsys.readouterr().out)["results"][0]
    assert replay["prepared_id"] == first["prepared_id"] and replay["duplicate_count"] == 1
    assert main(args + ["--document", "missing", "v1"] + args[-3:]) == 1
    output = capsys.readouterr()
    assert not output.out
    batch = json.loads(output.err)
    assert batch["batch_status"] == "failed" and len(batch["results"]) == 3
    assert batch["results"][1]["error_code"] == "RAW_DOCUMENT_NOT_FOUND"
    assert batch["results"][2]["status"] == "succeeded"
    assert str(tmp_path) not in output.err and document.original_text not in output.err
    assert raw_path.read_bytes() == before
    with sqlite3.connect(prepared_path) as db:
        assert db.execute("SELECT count(*) FROM prepared_documents").fetchone()[0] == 1


def test_cli_selection_and_paths_validated_before_opening_storage(tmp_path, capsys):
    raw_path, prepared_path = tmp_path / "raw", tmp_path / "prepared"
    with SQLiteDocumentRepository(raw_path):
        pass
    for args in (
        [
            "--database",
            str(tmp_path / "missing"),
            "--prepared-database",
            str(prepared_path),
            "--document",
            "id",
            "v",
        ],
        [
            "--database",
            str(raw_path),
            "--prepared-database",
            str(raw_path),
            "--document",
            "id",
            "v",
        ],
        ["--database", str(raw_path), "--prepared-database", str(prepared_path)],
        ["--database", str(raw_path), "--prepared-database", str(prepared_path)]
        + ["--document", "id", "v"] * 101,
    ):
        with pytest.raises(SystemExit) as exit:
            main(["prepare"] + args)
        assert exit.value.code == 2
        capsys.readouterr()
        assert not prepared_path.exists()
    alias = tmp_path / "alias"
    alias.hardlink_to(raw_path)
    with pytest.raises(SystemExit) as exit:
        main(
            [
                "prepare",
                "--database",
                str(raw_path),
                "--prepared-database",
                str(alias),
                "--document",
                "id",
                "v",
            ]
        )
    assert exit.value.code == 2


def test_cli_open_failure_sanitized_and_help_no_storage(tmp_path, capsys):
    with pytest.raises(SystemExit) as exit:
        main(["prepare", "--help"])
    assert exit.value.code == 0
    capsys.readouterr()
    raw_path = tmp_path / "raw"
    with SQLiteDocumentRepository(raw_path):
        pass
    assert_code = main(
        [
            "prepare",
            "--database",
            str(raw_path),
            "--prepared-database",
            str(tmp_path / "missing" / "private"),
            "--document",
            "id",
            "v",
        ]
    )
    assert assert_code == 1
    output = capsys.readouterr()
    assert json.loads(output.err)["error_code"] == "PERSISTENCE_ERROR"
    assert str(tmp_path) not in output.err

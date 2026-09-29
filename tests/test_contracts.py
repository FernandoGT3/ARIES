"""Verificações offline da fundação P1-01; NFR-001/002/004/005, AO-02/AO-05."""

import json
import unittest
from dataclasses import FrozenInstanceError, replace
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path

from aries.contracts import ContractError, ExecutionRecord, ExecutionStatus, RawDocument

FIXTURE = Path(__file__).parent / "fixtures" / "raw_document.json"


class RawDocumentTests(unittest.TestCase):
    def setUp(self):
        self.payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
        self.document = RawDocument.from_mapping(self.payload)

    def test_preserves_original_provenance_and_hash(self):
        self.assertEqual(self.document.original_text, self.payload["original_text"])
        self.assertEqual(self.document.source_name, self.payload["source_name"])
        self.assertEqual(self.document.original_url, self.payload["original_url"])
        self.assertEqual(self.document.published_at_raw, "2026-06")
        self.assertEqual(self.document.collected_at.utcoffset(), timedelta(hours=-3))
        expected = sha256(self.payload["original_text"].encode("utf-8")).hexdigest()
        self.assertEqual(self.document.content_sha256, expected)

    def test_unknown_empty_and_missing_optional_fields(self):
        unknown = replace(self.document, published_at_raw=None, original_text=None, language=None)
        self.assertIsNone(unknown.published_at_raw)
        self.assertIsNone(unknown.content_sha256)
        self.assertEqual(replace(unknown, original_text="").content_sha256, sha256(b"").hexdigest())
        del self.payload["published_at_raw"]
        self.assertIsNone(RawDocument.from_mapping(self.payload).published_at_raw)

    def test_publication_representation_is_not_reinterpreted(self):
        for value in ("2026", "2026-06", "2026-06-17", "17/06/2026", "2026-06-17T10:00:00-03:00"):
            with self.subTest(value=value):
                self.assertEqual(
                    replace(self.document, published_at_raw=value).published_at_raw, value
                )

    def test_content_changes_do_not_change_supplied_document_identity(self):
        changed = replace(self.document, original_text=self.document.original_text + " ")
        self.assertEqual(changed.document_id, self.document.document_id)
        self.assertNotEqual(changed.content_sha256, self.document.content_sha256)
        self.assertEqual(
            RawDocument.from_mapping(self.payload).content_sha256, self.document.content_sha256
        )

    def test_frozen_document(self):
        with self.assertRaises(FrozenInstanceError):
            self.document.original_text = "alterado"

    def test_rejects_missing_required_fields(self):
        for field in (
            "document_id",
            "document_version",
            "source_id",
            "source_name",
            "original_url",
            "collected_at",
            "original_text",
        ):
            with self.subTest(field=field):
                payload = dict(self.payload)
                del payload[field]
                with self.assertRaises(ContractError):
                    RawDocument.from_mapping(payload)

    def test_rejects_invalid_field_types_and_values(self):
        cases = {
            "document_id": (None, "", 0),
            "document_version": (" ",),
            "source_id": (None,),
            "source_name": (False,),
            "external_id": (0,),
            "title": ([],),
            "language": ("",),
            "published_at_raw": (2026,),
            "original_text": ({}, False, "\ud800"),
            "schema_version": (2, "2"),
            "collected_at": ("bad", "2026-09-28", "2026-09-28T10:00:00", None),
            "original_url": (
                "file:///tmp/x",
                "https:///missing",
                "https://u:p@example.org",
                "https://example.org:bad",
                "https://[bad",
                "https://exa mple.org",
            ),
        }
        for field, values in cases.items():
            for value in values:
                with self.subTest(field=field, value=repr(value)):
                    with self.assertRaises(ContractError):
                        RawDocument.from_mapping({**self.payload, field: value})

    def test_rejects_unknown_fields_and_non_objects(self):
        for payload in ([], None, "text", {**self.payload, "unexpected": "value"}):
            with self.subTest(payload=type(payload).__name__):
                with self.assertRaises(ContractError):
                    RawDocument.from_mapping(payload)

    def test_constructor_also_validates_timezone(self):
        with self.assertRaises(ContractError):
            replace(self.document, collected_at=datetime(2026, 9, 28))

    def test_rejects_unrepresentable_text_and_precision_without_truncation(self):
        for field, value in (
            ("source_id", "\ud800"),
            ("title", "\ud800"),
            ("collected_at", "2026-09-28T10:00:00.123456789-03:00"),
        ):
            with self.subTest(field=field), self.assertRaises(ContractError):
                RawDocument.from_mapping({**self.payload, field: value})


class ExecutionRecordTests(unittest.TestCase):
    def setUp(self):
        self.record = ExecutionRecord(
            execution_id="execution-001",
            stage="validate_document",
            component_version="0.1.0",
            configuration_version="local-validation-v1",
            status=ExecutionStatus.SUCCEEDED,
            started_at=datetime(2026, 9, 28, tzinfo=timezone.utc),
            finished_at=datetime(2026, 9, 28, 0, 0, 1, tzinfo=timezone.utc),
            document_id="synthetic-document-001",
            document_version="fixture-v1",
            source_id="synthetic-local",
        )

    def test_finalized_failure_can_precede_document_identification(self):
        failure = replace(
            self.record,
            status=ExecutionStatus.FAILED_TERMINAL,
            document_id=None,
            document_version=None,
            source_id=None,
            error_code="INVALID_DOCUMENT",
        )
        self.assertEqual(failure.error_code, "INVALID_DOCUMENT")
        self.assertEqual(failure.attempt, 1)

    def test_rejects_inconsistent_execution(self):
        cases = [
            {"attempt": 0},
            {"attempt": True},
            {"attempt": 1.5},
            {"finished_at": self.record.started_at - timedelta(seconds=1)},
            {"started_at": datetime(2026, 9, 28)},
            {"status": "succeeded"},
            {"document_id": None},
            {"document_version": None},
            {"source_id": None},
            {"error_code": "FAILURE"},
            {"status": ExecutionStatus.FAILED_TERMINAL},
            {"component_version": ""},
            {"configuration_version": None},
            {"schema_version": "2"},
        ]
        for changes in cases:
            with self.subTest(changes=changes):
                with self.assertRaises(ContractError):
                    replace(self.record, **changes)

    def test_reexecution_preserves_document_link_and_prior_record(self):
        repeated = replace(self.record, execution_id="execution-002", attempt=2)
        self.assertNotEqual(repeated.execution_id, self.record.execution_id)
        self.assertEqual(repeated.document_id, self.record.document_id)
        self.assertEqual(self.record.attempt, 1)

    def test_optional_counts_preserve_unknown_and_zero(self):
        self.assertIsNone(self.record.processed_count)
        measured = replace(
            self.record,
            component="aries.local",
            processed_count=1,
            created_count=0,
            duplicate_count=1,
            error_count=0,
        )
        self.assertEqual(measured.created_count, 0)
        for field in ("processed_count", "created_count", "duplicate_count", "error_count"):
            for invalid in (-1, True, 1.5):
                with self.subTest(field=field, invalid=invalid), self.assertRaises(ContractError):
                    replace(self.record, **{field: invalid})
        with self.assertRaises(ContractError):
            replace(self.record, error_count=1)

    def test_transient_failure_is_distinct_and_explicit(self):
        failed = replace(
            self.record,
            status=ExecutionStatus.FAILED_RETRYABLE,
            error_code="STORAGE_BUSY",
            error_count=1,
        )
        self.assertEqual(failed.status.value, "failed_retryable")


if __name__ == "__main__":
    unittest.main()

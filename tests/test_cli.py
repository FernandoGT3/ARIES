"""Contrato do comando local: sucesso, erros explícitos e saída sem conteúdo."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from aries.__main__ import MAX_INPUT_BYTES, main

FIXTURE = Path(__file__).parent / "fixtures" / "raw_document.json"


class CliTests(unittest.TestCase):
    def invoke(self, path):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            result = main([str(path)])
        return result, stdout.getvalue(), stderr.getvalue()

    def test_success_links_execution_without_dumping_document(self):
        result, stdout, stderr = self.invoke(FIXTURE)
        self.assertEqual((result, stderr), (0, ""))
        output = json.loads(stdout)
        self.assertEqual(output["status"], "succeeded")
        self.assertEqual(output["source_id"], "synthetic-local")
        self.assertEqual(output["document_version"], "fixture-v1")
        self.assertEqual(len(output["content_sha256"]), 64)
        self.assertGreaterEqual(output["duration_seconds"], 0)
        self.assertNotIn("original_text", output)
        self.assertNotIn("example.org", stdout)

    def test_failures_have_nonzero_exit_and_sanitized_json(self):
        cases = [
            (b"PRIVATE_VALUE", "INVALID_JSON"),
            (b"\xff", "INVALID_JSON"),
            (b"[]", "INVALID_DOCUMENT"),
            (b'{"schema_version":"2","schema_version":"1"}', "INVALID_DOCUMENT"),
            (b'{"external_id":' + b"1" * 5000 + b"}", "INVALID_JSON"),
            (b'{"original_text":"PRIVATE_VALUE"}', "INVALID_DOCUMENT"),
            (b"x" * (MAX_INPUT_BYTES + 1), "INPUT_TOO_LARGE"),
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.json"
            for content, code in cases:
                with self.subTest(code=code):
                    path.write_bytes(content)
                    result, stdout, stderr = self.invoke(path)
                    self.assertEqual((result, stdout), (1, ""))
                    output = json.loads(stderr)
                    self.assertEqual(output["status"], "failed_terminal")
                    self.assertEqual(output["error_code"], code)
                    self.assertIsNone(output["document_id"])
                    self.assertNotIn("PRIVATE_VALUE", stderr)
                    self.assertNotIn(directory, stderr)

    def test_missing_file_is_explicit(self):
        with tempfile.TemporaryDirectory() as directory:
            result, stdout, stderr = self.invoke(Path(directory) / "missing.json")
        self.assertEqual((result, stdout), (1, ""))
        self.assertEqual(json.loads(stderr)["error_code"], "INPUT_UNREADABLE")


class PersistenceCliTests(unittest.TestCase):
    def invoke(self, document, database):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            result = main([str(document), "--database", str(database)])
        return result, stdout.getvalue(), stderr.getvalue()

    def test_store_replay_and_counters(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "aries.db"
            for expected in ("created", "unchanged"):
                result, stdout, stderr = self.invoke(FIXTURE, database)
                self.assertEqual((result, stderr), (0, ""))
                output = json.loads(stdout)
                self.assertEqual(output["persistence_outcome"], expected)
                self.assertEqual(output["stage"], "store_document")
                self.assertEqual(output["processed_count"], 1)
                self.assertEqual(output["created_count"], int(expected == "created"))
                self.assertEqual(output["duplicate_count"], int(expected == "unchanged"))
                self.assertEqual(output["error_count"], 0)
                self.assertNotIn(directory, stdout)
                self.assertNotIn("original_text", output)

    def test_bad_input_does_not_create_database(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "aries.db"
            result, stdout, stderr = self.invoke(Path(directory) / "missing", database)
            self.assertEqual((result, stdout), (1, ""))
            self.assertEqual(json.loads(stderr)["error_code"], "INPUT_UNREADABLE")
            self.assertFalse(database.exists())

    def test_storage_error_has_no_path_or_content(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "missing" / "private.db"
            result, stdout, stderr = self.invoke(FIXTURE, database)
        self.assertEqual((result, stdout), (1, ""))
        output = json.loads(stderr)
        self.assertEqual(output["error_code"], "PERSISTENCE_ERROR")
        self.assertEqual(output["status"], "failed_terminal")
        self.assertEqual(output["error_count"], 1)
        self.assertEqual(output["document_id"], "synthetic-document-001")
        self.assertNotIn("private.db", stderr)


if __name__ == "__main__":
    unittest.main()

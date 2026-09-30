"""Auditoria P3 em S12: NFC permanece sem mudança de política/snapshots."""

import unicodedata
from dataclasses import asdict

from test_preprocessing import raw

from aries.preprocessing import Preprocessor


def test_nfc_composed_decomposed_and_raw_immutability():
    text = "São Paulo; resistência; Escherichia coli; β-lactâmico; Ελληνικά; 日本語."
    decomposed = unicodedata.normalize("NFD", text)
    source = raw(original_text=decomposed)
    before = asdict(source)
    first = Preprocessor().prepare(source)
    second = Preprocessor().prepare(raw(original_text=text))
    assert first.prepared_text == second.prepared_text == text
    assert first.output_sha256 == second.output_sha256
    assert first.input_sha256 != second.input_sha256
    assert asdict(source) == before
    assert first.transformation_version == "preprocessing-v1"
    assert first.configuration_version == "preparation-default-v1"


def test_nfc_does_not_force_compatibility_equivalence():
    text = "µ μ ≥ ≤ α β Ω 10³ CO₂ blaKPC-2; 4 µg/mL; Łódź."
    first = Preprocessor().prepare(raw(original_text=text))
    second = Preprocessor().prepare(raw(original_text=text))
    assert first.prepared_text == second.prepared_text == text
    assert first.content_sha256 == second.content_sha256
    assert first.prepared_text != unicodedata.normalize("NFKC", text)
    assert "µ μ" in first.prepared_text and "10³ CO₂" in first.prepared_text

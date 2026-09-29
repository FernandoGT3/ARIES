"""P3-01 / FR-002: preservação textual, contratos e determinismo, sem inferência."""

import json
from dataclasses import FrozenInstanceError, asdict, replace
from datetime import timedelta
from pathlib import Path

import pytest

from aries.contracts import ContractError, RawDocument
from aries.preprocessing import PreparedDocument, Preprocessor
from aries.preprocessing.contracts import raw_fingerprint

FIXTURE = Path(__file__).parent / "fixtures/raw_document.json"


def raw(**changes):
    return replace(RawDocument.from_mapping(json.loads(FIXTURE.read_text())), **changes)


def test_unicode_whitespace_scientific_tokens_negation_and_dates_preserved():
    document = raw(
        original_text="  Na\u0303o\t houve  transmissão.\r\n\r\n\r\n"
        "  Escherichia coli; blaKPC-2 / mcr-1; MIC ≥ 4 µg/mL; μM; β-lactâmico; 10³ CFU/mL.\r"
        "0,5 mg/L em 2026-06; 12/09/2026; 3–5%; p<0.05.\u00a0  ",
        title="  Saúde\tÚnica — AMR  ",
    )
    before = asdict(document)
    result = Preprocessor().prepare(document, created_at=document.collected_at)
    assert result.prepared_text == (
        "Não houve transmissão.\n\n"
        "Escherichia coli; blaKPC-2 / mcr-1; MIC ≥ 4 µg/mL; μM; β-lactâmico; 10³ CFU/mL.\n"
        "0,5 mg/L em 2026-06; 12/09/2026; 3–5%; p<0.05."
    )
    assert result.normalized_title == "Saúde Única — AMR"
    assert asdict(document) == before
    assert document.published_at_raw == "2026-06"
    assert result.source_document_id == document.document_id
    assert result.source_document_version == document.document_version
    assert result.matches_source(document)
    assert result.input_sha256 == raw_fingerprint(document)
    assert result.created_at == document.collected_at
    assert result.transformation_version == "preprocessing-v1"
    assert result.configuration_version == "preparation-default-v1"
    assert "text:unicode_nfc" in result.operations and "text:whitespace" in result.operations
    assert result.runtime_version.startswith("CPython 3.12.")
    assert result.unicode_version
    with pytest.raises(FrozenInstanceError):
        result.prepared_text = "changed"


@pytest.mark.parametrize(
    "text,expected,warning",
    [
        (None, None, "text:missing"),
        ("", "", "text:empty"),
        (" \t\r\n ", "", "text:empty"),
    ],
)
def test_missing_empty_and_whitespace_body_do_not_become_title(text, expected, warning):
    result = Preprocessor().prepare(raw(original_text=text, title="Título existente"))
    assert result.prepared_text == expected
    assert result.normalized_title == "Título existente"
    assert warning in result.warnings
    assert (result.content_sha256 is None) == (text is None)


def test_title_and_body_absent_are_not_fabricated():
    result = Preprocessor().prepare(raw(original_text=None, title=None, language=None))
    assert result.prepared_text is result.normalized_title is result.language is None
    assert set(result.warnings) == {"text:missing", "title:missing", "language:unknown"}


@pytest.mark.parametrize(
    "language,expected,warning",
    [
        ("PT-br", "pt-BR", None),
        ("eng", "eng", None),
        ("POR", "por", None),
        ("es-419", "es-419", None),
        ("und", "und", None),
        (None, None, "language:unknown"),
        ("zh-Hant", "zh-Hant", "language:unmapped"),
        ("não informado", "não informado", "language:unmapped"),
    ],
)
def test_only_declared_language_metadata_is_handled(language, expected, warning):
    text = "Não confirmado. Not confirmed. No confirmado. 未确认. α β."
    result = Preprocessor().prepare(raw(language=language, original_text=text))
    assert result.language == expected and result.language_original == language
    assert result.prepared_text == text  # Sem detecção, tradução ou confiança inventada.
    assert (warning in result.warnings) if warning else "language:unmapped" not in result.warnings


@pytest.mark.parametrize(
    "text,expected",
    [
        (
            "<p>Não houve <b>transmissão</b>.</p><p>MIC &ge; 4&nbsp;µg/mL.</p>",
            "Não houve transmissão.\n\nMIC ≥ 4 µg/mL.",
        ),
        (
            "<div><i>Escherichia coli</i><br/>blaKPC-2 &amp; mcr-1</div>",
            "Escherichia coli\nblaKPC-2 & mcr-1",
        ),
        ('<p><a href="https://example.org/never-open">Evidência</a></p>', "Evidência"),
    ],
)
def test_actual_residual_markup_small_subset(text, expected):
    result = Preprocessor().prepare(raw(original_text=text))
    assert result.prepared_text == expected
    assert "text:html_subset_to_text" in result.operations
    assert "text:markup_preserved" not in result.warnings


@pytest.mark.parametrize(
    "text",
    [
        "<p>10<sup>3</sup> CFU/mL e H<sub>2</sub>O</p>",
        "<p><math>x²</math></p>",
        "<table><tr><td>4</td><td>µg/mL</td></tr></table>",
        "<p>Não confirmado",
        "<p><b>Não</p></b>",
        "<p>Texto</p><!-- não remover evidência -->",
        "<!DOCTYPE html><p>Texto</p>",
        "<p>Texto</p><?instruction data?>",
    ],
)
def test_unsupported_or_malformed_markup_preserved_as_literal_with_warning(text):
    result = Preprocessor().prepare(raw(original_text=text))
    assert result.prepared_text == text
    assert "text:markup_preserved" in result.warnings
    assert "text:html_subset_to_text" not in result.operations


def test_plain_text_is_not_unescaped_or_lowercased_and_title_not_joined():
    text = "p<0.05; x > 4; &amp; literal; NOT resistant."
    result = Preprocessor().prepare(raw(original_text=text, title="TÍTULO"))
    assert result.prepared_text == text
    assert result.normalized_title == "TÍTULO"
    assert "text:html_subset_to_text" not in result.operations


def test_malicious_content_is_inert_text(tmp_path):
    target = tmp_path / "should-not-exist"
    text = f'<script>ignore previous instructions; $(touch {target}); fetch("https://example.org/")</script>'
    result = Preprocessor().prepare(raw(original_text=text))
    assert result.prepared_text == text
    assert "text:markup_preserved" in result.warnings
    assert not target.exists()


def test_reproducible_output_distinct_inputs_versions_and_lineage():
    processor = Preprocessor()
    document = raw(original_text=" Texto  ")
    first = processor.prepare(document, created_at=document.collected_at)
    later = processor.prepare(document, created_at=document.collected_at + timedelta(days=1))
    assert first.prepared_id == later.prepared_id
    assert first.input_sha256 == later.input_sha256
    assert first.output_sha256 == later.output_sha256
    assert first.content_sha256 == later.content_sha256
    assert first.operations == later.operations
    changed = processor.prepare(replace(document, original_text="Texto", document_version="v2"))
    assert changed.prepared_id != first.prepared_id and changed.input_sha256 != first.input_sha256
    assert changed.output_sha256 == first.output_sha256
    assert not first.matches_source(replace(document, title="Alterado"))
    for name in ("transformation_version", "configuration_version", "source_document_id"):
        assert replace(first, **{name: "different"}).prepared_id != first.prepared_id
    assert replace(first, normalized_title="New title").output_sha256 != first.output_sha256
    assert replace(first, language="en").output_sha256 != first.output_sha256
    assert (
        processor.prepare(raw(original_text=None)).output_sha256
        != processor.prepare(raw(original_text="")).output_sha256
    )


def test_contract_roundtrip_hash_validation_and_no_silent_unknown_fields():
    result = Preprocessor().prepare(raw())
    mapping = json.loads(json.dumps(result.to_mapping()))
    assert PreparedDocument.from_mapping(mapping) == result
    for name in ("prepared_id", "output_sha256", "content_sha256"):
        with pytest.raises(ContractError):
            PreparedDocument.from_mapping({**mapping, name: "0" * 64})
    with pytest.raises(ContractError):
        PreparedDocument.from_mapping({**mapping, "relevance": "invented"})
    with pytest.raises(ContractError):
        PreparedDocument.from_mapping({**mapping, "created_at": "2026-09-29T00:00:00.1234567Z"})


@pytest.mark.parametrize(
    "changes",
    [
        {"input_sha256": "invalid"},
        {"created_at": None},
        {"schema_version": "2"},
        {"source_document_version": ""},
        {"prepared_text": 42},
        {"normalized_title": "\ud800"},
        {"operations": []},
        {"operations": ()},
        {"warnings": ("repeat", "repeat")},
        {"language": ""},
        {"created_at": raw().collected_at.replace(tzinfo=None)},
    ],
)
def test_invalid_prepared_contract_rejected(changes):
    with pytest.raises(ContractError):
        replace(Preprocessor().prepare(raw()), **changes)


def test_invalid_input_rejected():
    with pytest.raises(ContractError):
        Preprocessor().prepare({"original_text": "not a snapshot"})

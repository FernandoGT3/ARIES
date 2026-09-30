"""Schema e leakage conhecidos; não cria partições ou anotadores reais."""

import json
from dataclasses import replace
from pathlib import Path

import pytest

from aries.classification.contracts import PreparedReference
from aries.classification.corpus import (
    AnnotationStatus,
    Corpus,
    LabeledExample,
    Split,
    load_corpus,
    load_prepared_documents,
    read_json,
)
from aries.contracts import ContractError, RawDocument

FIXTURES = Path(__file__).parent / "fixtures/classification"


def fixtures():
    documents = load_prepared_documents(FIXTURES / "prepared_documents.json")
    return load_corpus(FIXTURES / "corpus.json", documents), documents


def test_synthetic_manifest_roundtrip_and_raw_lineage():
    corpus, documents = fixtures()
    assert corpus.provenance == "synthetic" and len(corpus.examples) == 9
    assert all(item.split is None and item.annotator_id is None for item in corpus.examples)
    assert Corpus.from_mapping(json.loads(json.dumps(corpus.to_mapping()))) == corpus
    raw = {
        item["document_id"]: RawDocument.from_mapping(item)
        for item in read_json(FIXTURES / "raw_documents.json")
    }
    for document in documents.values():
        assert document.matches_source(raw[document.source_document_id])
    assert all(
        item.annotation_status in {AnnotationStatus.SYNTHETIC, AnnotationStatus.NEEDS_REVIEW}
        for item in corpus.examples
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"label": "unknown"},
        {"label_guide_version": ""},
        {"annotation_version": ""},
        {"annotator_id": "imaginary-human"},
        {"annotation_status": AnnotationStatus.ADJUDICATED},
        {"annotation_status": AnnotationStatus.NEEDS_REVIEW},
        {"annotated_at": None},
        {"split": "random"},
        {"rationale": ""},
        {"provenance": {}},
    ],
)
def test_invalid_annotation_not_accepted(changes):
    corpus, _ = fixtures()
    with pytest.raises(ContractError):
        replace(corpus.examples[0], **changes)


def test_missing_changed_reference_duplicate_example_and_version_conflict():
    corpus, documents = fixtures()
    example = corpus.examples[0]
    with pytest.raises(ContractError):
        corpus.validate({})
    changed = dict(documents)
    changed[example.prepared.prepared_id] = replace(
        changed[example.prepared.prepared_id], language="de"
    )
    with pytest.raises(ContractError):
        corpus.validate(changed)
    with pytest.raises(ContractError):
        replace(corpus, examples=corpus.examples + (example,))
    with pytest.raises(ContractError):
        replace(corpus, examples=(replace(example, label_guide_version="different"),))
    with pytest.raises(ContractError):
        LabeledExample.from_mapping({**example.to_mapping(), "label": "high_priority"})
    with pytest.raises(ContractError):
        Corpus.from_mapping({**corpus.to_mapping(), "provenance": []})


@pytest.mark.parametrize("relation", ["identity", "exact_text", "known_group"])
def test_cross_partition_related_items_rejected_without_merging(relation):
    corpus, documents = fixtures()
    first, second = corpus.examples[:2]
    original = documents[first.prepared.prepared_id]
    if relation == "known_group":
        second = replace(second, leakage_group_id=first.leakage_group_id)
    else:
        altered = replace(
            original,
            source_document_id=original.source_document_id
            if relation == "identity"
            else "other-source",
            source_document_version="other-version",
        )
        if relation == "identity":
            altered = replace(altered, prepared_text="Changed text about resistance.")
        documents[altered.prepared_id] = altered
        second = replace(
            second,
            prepared=PreparedReference.of(altered),
            evidence=first.evidence if relation == "exact_text" else (),
            label=None,
            annotation_status=AnnotationStatus.NEEDS_REVIEW,
        )
    split_corpus = replace(
        corpus, examples=(replace(first, split=Split.TRAIN), replace(second, split=Split.TEST))
    )
    with pytest.raises(ContractError, match="cruza partições"):
        split_corpus.validate(documents)
    same = replace(
        split_corpus,
        examples=tuple(replace(item, split=Split.TRAIN) for item in split_corpus.examples),
    )
    same.validate(documents)
    assert len(same.examples) == 2  # Sem merge/remoção.


def test_partial_assignment_rejected_no_random_split():
    corpus, _ = fixtures()
    with pytest.raises(ContractError):
        replace(
            corpus, examples=(replace(corpus.examples[0], split=Split.TRAIN), corpus.examples[1])
        )


@pytest.mark.parametrize(
    "payload", [b'{"a":1,"a":2}', b'{"a":NaN}', b"\xff", b"[] trailing", b" " * 1_048_577]
)
def test_json_input_failures_are_explicit_and_sanitized(tmp_path, payload):
    path = tmp_path / "private-path"
    path.write_bytes(payload)
    with pytest.raises(ContractError) as error:
        read_json(path)
    assert str(path) not in str(error.value)


def test_missing_file_and_bad_document_list_rejected(tmp_path):
    with pytest.raises(ContractError):
        read_json(tmp_path / "missing")
    path = tmp_path / "documents"
    path.write_text("{}")
    with pytest.raises(ContractError):
        load_prepared_documents(path)
    document = next(iter(fixtures()[1].values())).to_mapping()
    path.write_text(json.dumps([document, document]))
    with pytest.raises(ContractError):
        load_prepared_documents(path)

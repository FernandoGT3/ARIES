"""Pinned local ONNX sentence encoder. No Hub, downloads, pickle or remote code."""

from importlib.metadata import version
from pathlib import Path
from typing import Any

import numpy as np
from s39_p.storage import private

from aries.contracts import ContractError
from aries.extraction.workflow import file_hash

MODEL = "sentence-transformers/all-MiniLM-L6-v2"
REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
DIMENSION = 384
ARTIFACTS = {
    "onnx/model.onnx": "6fd5d72fe4589f189f8ebc006442dbb529bb7ce38f8082112682524616046452",
    "tokenizer.json": "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037",
    "tokenizer_config.json": "acb92769e8195aabd29b7b2137a9e6d6e25c476a4f15aa4355c233426c61576b",
    "config.json": "953f9c0d463486b10a6871cc2fd59f223b2c70184f49815e7efbcab5d8908b41",
    "1_Pooling/config.json": "4be450dde3b0273bb9787637cfbd28fe04a7ba6ab9d36ac48e92b11e350ffc23",
    "modules.json": "84e40c8e006c9b1d6c122e02cba9b02458120b5fb0c87b746c41e0207cf642cf",
    "sentence_bert_config.json": "fc1993fde0a95c24ec6c022539d41cf6e2f7c9721e5415d6fb6897472a9cd4b7",
}


def descriptor() -> dict[str, Any]:
    return {
        "model_id": MODEL,
        "revision": REVISION,
        "artifacts": ARTIFACTS.copy(),
        "license": "Apache-2.0",
        "dimension": DIMENSION,
        "pooling": "attention-mask-mean",
        "normalization": "L2",
        "max_tokens": 256,
        "truncation": False,
        "prefix": None,
        "query_document_strategy": "same-encoder",
        "provider": "CPUExecutionProvider",
        "threads": 2,
        "batch_size": 1,
        "runtime": {n: version(n) for n in ("onnxruntime", "tokenizers", "numpy")},
    }


def matrix(values: Any, count: int) -> Any:
    try:
        value = np.asarray(values, dtype=np.float32)
    except (TypeError, ValueError) as error:
        raise ContractError("INVALID_EMBEDDING_ARRAY") from error
    if count == 0 and value.size == 0:
        return np.empty((0, DIMENSION), dtype=np.float32)
    if value.shape != (count, DIMENSION) or not np.isfinite(value).all():
        raise ContractError("INVALID_EMBEDDING_SHAPE_OR_VALUE")
    if not np.allclose(np.linalg.norm(value, axis=1), 1.0, atol=1e-5):
        raise ContractError("EMBEDDING_NOT_NORMALIZED")
    return value


class Encoder:
    """Reproduce the model's declared mean pooling + Normalize modules, in CPU."""

    def __init__(self, directory: Path) -> None:
        import onnxruntime as ort  # type: ignore[import-untyped]
        from tokenizers import Tokenizer

        ort.disable_telemetry_events()
        directory = private(directory)
        for name, expected in ARTIFACTS.items():
            if file_hash(private(directory / name)) != expected:
                raise ContractError("MODEL_ARTIFACT_MISMATCH")
        self.identity = descriptor()
        self.tokenizer = Tokenizer.from_file(str(directory / "tokenizer.json"))
        self.tokenizer.no_truncation()
        self.tokenizer.no_padding()
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        self.session = ort.InferenceSession(
            str(directory / "onnx/model.onnx"),
            sess_options=options,
            providers=["CPUExecutionProvider"],
        )
        if {i.name for i in self.session.get_inputs()} != {
            "input_ids",
            "attention_mask",
            "token_type_ids",
        }:
            raise ContractError("MODEL_INPUT_CONTRACT")

    def encode(self, texts: list[str]) -> list[list[float]]:
        result = []
        for text in texts:
            if not isinstance(text, str) or not text.strip():
                raise ContractError("EMPTY_EMBEDDING_INPUT")
            tokens = self.tokenizer.encode(text)
            if len(tokens.ids) > 256:
                raise ContractError("EMBEDDING_TOKEN_BUDGET")
            feed = {
                k: np.asarray([v], dtype=np.int64)
                for k, v in {
                    "input_ids": tokens.ids,
                    "attention_mask": tokens.attention_mask,
                    "token_type_ids": tokens.type_ids,
                }.items()
            }
            hidden = self.session.run(None, feed)[0]
            mask = feed["attention_mask"][..., None].astype(np.float32)
            pooled = (hidden * mask).sum(axis=1) / mask.sum(axis=1)
            norm = np.linalg.norm(pooled, axis=1, keepdims=True)
            if not np.isfinite(norm).all() or (norm == 0).any():
                raise ContractError("INVALID_MODEL_VECTOR")
            result.append((pooled / norm)[0].astype(np.float32).tolist())
        matrix(result, len(texts))
        return result

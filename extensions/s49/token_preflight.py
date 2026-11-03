"""Fail-closed generative token envelope bound to the proven S49 runtime profile."""

from dataclasses import dataclass
from typing import Any, Protocol

from s37_gcp.config import MODEL_SHA256, RUNTIME_COMMIT, Settings

from aries.classification.contracts import object_fields
from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint

SCHEMA = "s49-exact-token-preflight-v1"


class Counter(Protocol):
    identity: dict[str, Any]
    exact: bool

    def count(self, payload: dict[str, Any]) -> int: ...


def contract(counter_identity: dict[str, Any], *, exact: bool) -> dict[str, Any]:
    settings = Settings()
    value = {
        "schema": SCHEMA,
        "counter": counter_identity,
        "exact_required_for_live": True,
        "test_only": not exact,
        "model": settings.model,
        "model_sha256": MODEL_SHA256,
        "runtime_commit": RUNTIME_COMMIT,
        "template": "s37-gcp-chat-completions-json-v1",
        "context_tokens": 32768,
        "max_output_tokens": settings.max_tokens,
        "reasoning_effort": "low",
    }
    return {**value, "sha256": fingerprint(value)}


def validate(value: dict[str, Any]) -> None:
    object_fields(
        value,
        {
            "schema",
            "counter",
            "exact_required_for_live",
            "test_only",
            "model",
            "model_sha256",
            "runtime_commit",
            "template",
            "context_tokens",
            "max_output_tokens",
            "reasoning_effort",
            "sha256",
        },
    )
    expected = contract(value["counter"], exact=not value["test_only"])
    if value != expected:
        raise ContractError("S49_TOKEN_PREFLIGHT_CONTRACT_MISMATCH")


@dataclass
class Preflight:
    specification: dict[str, Any]
    counter: Counter

    def __post_init__(self) -> None:
        validate(self.specification)
        if self.counter.identity != self.specification["counter"]:
            raise ContractError("S49_TOKENIZER_IDENTITY_MISMATCH")

    def check(self, payload: dict[str, Any], consumed_tokens: int) -> dict[str, Any]:
        if not self.counter.exact or self.specification["test_only"]:
            raise ContractError("S49_EXACT_TOKEN_PREFLIGHT_PENDING")
        prompt = self.counter.count(payload)
        if type(prompt) is not int or prompt <= 0:
            raise ContractError("S49_TOKEN_COUNT_INVALID")
        reserve = self.specification["max_output_tokens"]
        if prompt + reserve > self.specification["context_tokens"]:
            raise ContractError("S49_CONTEXT_WINDOW_EXCEEDED")
        return {
            "schema": SCHEMA,
            "payload_sha256": fingerprint(payload),
            "prompt_tokens": prompt,
            "output_reserve_tokens": reserve,
            "context_tokens": self.specification["context_tokens"],
            "session_tokens_before": consumed_tokens,
            "counter": self.counter.identity,
            "status": "PASS",
        }

"""Execução exploratória S51-B local, separada do freeze S51-A."""

from .adapter import (
    BatchAttemptLedger,
    execute_deterministic,
    implementation,
    prepare_llm_preflight,
    reopen_deterministic,
    validate_processing_authorization,
)

__all__ = [
    "BatchAttemptLedger",
    "execute_deterministic",
    "implementation",
    "prepare_llm_preflight",
    "reopen_deterministic",
    "validate_processing_authorization",
]

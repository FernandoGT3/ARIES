"""Explicit, bounded configuration. Secrets are never configuration provenance."""

import math
import re
from dataclasses import asdict, dataclass

from aries.classification.contracts import ClassificationError
from aries.preprocessing.contracts import fingerprint

RUNTIME_COMMIT = "d81235049384534c167caea52b85a694f6103d14"
MODEL_SHA256 = "27cd6c432c7672cb812a92f611cf3ba7bbc35928262bb1e1253ff4ee6ae35901"
MODEL_REVISION = "ef9b12f2ff56c69cf32153a02784e7a3c88bf524"
ADAPTER_VERSION = "s37-gcp-classifier-v1"


class InferenceError(ClassificationError):
    """Only fixed operational codes; no response, URL, document or key in errors."""

    def __init__(self, code: str) -> None:
        self.code = code
        # No automatic inference retry, even when a later human retry could work.
        super().__init__()


@dataclass(frozen=True)
class Settings:
    endpoint: str = "http://127.0.0.1:8080"
    model: str = "gpt-oss-20b"
    connect_timeout: float = 5.0
    read_timeout: float = 180.0
    max_tokens: int = 1024
    max_input_chars: int = 4000
    max_response_bytes: int = 131072
    temperature: float = 0.0
    seed: int = 37
    configuration_version: str = "s37-gcp-settings-v1"

    def __post_init__(self) -> None:
        match = re.fullmatch(r"http://127\.0\.0\.1:([0-9]{1,5})", self.endpoint)
        if match is None or not 1 <= int(match[1]) <= 65535:
            raise InferenceError("INVALID_LOOPBACK_ENDPOINT")
        if self.model != "gpt-oss-20b" or self.configuration_version != "s37-gcp-settings-v1":
            raise InferenceError("INVALID_CONFIGURATION")
        for value, lower, upper in (
            (self.connect_timeout, 0.1, 30),
            (self.read_timeout, 1, 900),
            (self.temperature, 0, 1),
        ):
            if (
                type(value) not in (float, int)
                or not math.isfinite(value)
                or not lower <= value <= upper
            ):
                raise InferenceError("INVALID_CONFIGURATION")
        for value, upper in (
            (self.max_tokens, 2048),
            (self.max_input_chars, 16000),
            (self.max_response_bytes, 1048576),
        ):
            if type(value) is not int or not 1 <= value <= upper:
                raise InferenceError("INVALID_CONFIGURATION")
        if type(self.seed) is not int or not 0 <= self.seed < 2**32:
            raise InferenceError("INVALID_CONFIGURATION")

    @property
    def sha256(self) -> str:
        return fingerprint(asdict(self))

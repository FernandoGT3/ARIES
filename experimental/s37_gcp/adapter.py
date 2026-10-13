"""Classifier port implementation; only exact, authorized synthetic snapshots in v1."""

from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any

from aries.classification.contracts import (
    GUIDE_VERSION,
    TASK_VERSION,
    ClassificationResult,
    PreparedReference,
)
from aries.preprocessing import PreparedDocument

from .config import ADAPTER_VERSION, InferenceError, Settings
from .protocol import completion, configuration_id, parse_final, request
from .synthetic import documents
from .transport import Transport


class LlamaClassifier:
    classifier_id = "s37-gcp-llama"
    version = ADAPTER_VERSION
    task_version = TASK_VERSION
    label_guide_version = GUIDE_VERSION

    def __init__(
        self,
        transport: Transport,
        settings: Settings,
        *,
        now: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
    ) -> None:
        self.transport, self.settings, self.now = transport, settings, now
        self.configuration_version = configuration_id(settings)
        self.last_telemetry: dict[str, Any] = {}

    def classify(self, document: PreparedDocument) -> ClassificationResult:
        self.last_telemetry = {}
        reference = PreparedReference.of(document)
        if reference not in tuple(PreparedReference.of(p) for p in documents()):
            raise InferenceError("INPUT_NOT_AUTHORIZED")
        reply = self.transport.request(
            "POST", "/v1/chat/completions", request(document, self.settings)
        )
        self.last_telemetry = {
            "connect_seconds": reply.connect_seconds,
            "response_seconds": reply.response_seconds,
        }
        content, usage = completion(reply.payload, self.settings)
        self.last_telemetry["usage"] = usage
        return parse_final(content, document, self.settings, self.now())

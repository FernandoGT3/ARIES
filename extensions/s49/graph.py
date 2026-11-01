"""S49 ports for S48 hooks, retaining the single StateGraph built in S42."""

import json
from collections.abc import Callable
from dataclasses import asdict
from datetime import datetime
from typing import Any

from s48.graph import validate_config

from aries.contracts import ContractError
from aries.preprocessing import PreparedDocument

from . import protocol
from .checkpoints import Checkpoints
from .diagnostics import failure
from .executor import Executor, verify_generation


class GraphPorts:
    def __init__(
        self,
        document: PreparedDocument,
        mode: str,
        executor: Executor | None = None,
        gate: Callable[[], None] | None = None,
        *,
        payload_builder: Callable[
            [dict[str, Any], PreparedDocument], dict[str, Any]
        ] = protocol.http_payload,
        summarization_message_limit: int = 16000,
        message_limits: dict[str, int] | None = None,
    ) -> None:
        if (
            type(summarization_message_limit) is not int
            or not 16000 <= summarization_message_limit <= 32000
        ):
            raise ContractError("PROSPECTIVE_MESSAGE_LIMIT_INVALID")
        if summarization_message_limit != 16000 and (
            mode != "SIMULATED" or payload_builder is protocol.http_payload
        ):
            raise ContractError("PROSPECTIVE_INPUT_SIMULATED_ONLY")
        if message_limits is not None:
            if (
                summarization_message_limit != 16000
                or set(message_limits) != {"classification", "extraction", "summarization"}
                or any(
                    type(limit) is not int or not 16000 <= limit <= 32000
                    for limit in message_limits.values()
                )
                or mode != "SIMULATED"
                or payload_builder is protocol.http_payload
            ):
                raise ContractError("PROSPECTIVE_INPUT_SIMULATED_ONLY")
            self.message_limits = dict(message_limits)
        else:
            self.message_limits = {
                "classification": 16000,
                "extraction": 16000,
                "summarization": summarization_message_limit,
            }
        self.summarization_message_limit = self.message_limits["summarization"]
        if mode not in {"SIMULATED", "LIVE"}:
            # S41 historic recordings have a different prompt/task. They cannot
            # stand in for contextual classification, extraction, or summarization.
            raise ContractError("MODE_BLOCKED_OR_REPLAY_INCOMPATIBLE")
        if executor is not None and executor.mode != mode:
            raise ContractError("EXECUTOR_MODE_MISMATCH")
        self.document, self.mode, self.executor, self.gate = document, mode, executor, gate
        if mode != "SIMULATED" and payload_builder is not protocol.http_payload:
            raise ContractError("PROSPECTIVE_INPUT_SIMULATED_ONLY")
        self.payload_builder = payload_builder
        self.checkpoints: Checkpoints | None = None
        self.pending: tuple[dict[str, Any], dict[str, Any]] | None = None

    def validate_config(self, value: dict[str, Any]) -> None:
        validate_config({**value, "mode": "SIMULATED"})
        if value["mode"] != self.mode or (self.mode == "LIVE" and value["failure"] is not None):
            raise ContractError("S49_CONFIGURATION_MISMATCH")

    @staticmethod
    def request(
        agent: str, doc: PreparedDocument, context: dict[str, Any], upstream: dict[str, Any]
    ) -> dict[str, Any]:
        return protocol.request(agent, doc, context, upstream)

    def parse(
        self,
        agent: str,
        wire: str,
        doc: PreparedDocument,
        context: dict[str, Any],
        upstream: dict[str, Any],
        instant: datetime,
        config_hash: str,
    ) -> tuple[dict[str, Any], list[Any]]:
        pending, self.pending = self.pending, None
        journal = getattr(self.executor, "diagnostics", None)
        try:
            parsed, refs = protocol.parse(agent, wire, doc, context, upstream, instant)
        except Exception as error:
            if journal is not None:
                journal.emit({"stage": "parser_error", **failure(error)})
            raise
        if self.checkpoints is not None and pending is not None:
            try:
                request = protocol.request(agent, doc, context, upstream)
                if pending[0] != request:
                    raise ContractError("CHECKPOINT_REQUEST_MISMATCH")
                self.checkpoints.save(
                    agent, wire, context, upstream, instant, pending[1], parsed, refs
                )
            except Exception as error:
                if journal is not None:
                    journal.emit({"stage": "persistence_error", **failure(error)})
                raise
        return parsed, refs

    def invoke(self, request: dict[str, Any]) -> tuple[str, dict[str, Any]]:
        if self.executor is None:
            raise ContractError("REOPEN_CANNOT_EXECUTE")
        envelope = json.loads(request["messages"][1]["content"])
        selected = envelope["retrieved_context"]["chunks"]
        references = protocol.context_references({"chunks": selected})
        if envelope.get("allowed_context_references") != references:
            raise ContractError("CONTEXT_REFERENCE_ALLOWLIST_MISMATCH")
        if self.gate is not None:
            self.gate()
        result = self.executor.invoke(request, self.document)
        access = {
            "generation": asdict(result),
            "included": references,
            "sent_to_endpoint": references if result.endpoint_sent else [],
            "retrieval_consumed": bool(selected) and result.endpoint_sent,
            "interpretation": "TRANSMISSION_NOT_CAUSAL_OR_SCIENTIFIC_EVIDENCE",
        }
        self.verify_access(access, request, result.final)
        self.pending = (request, access)
        return result.final, access

    def verify_access(self, access: dict[str, Any], request: dict[str, Any], wire: str) -> None:
        payload = self.payload_builder(request, self.document)
        if payload["messages"] != request["messages"]:
            raise ContractError("PROSPECTIVE_MESSAGES_CHANGED")
        agent = request.get("agent")
        limit = self.message_limits.get(agent, 16000) if isinstance(agent, str) else 16000
        if sum(len(m["content"]) for m in payload["messages"]) > limit:
            raise ContractError("S49_PROMPT_BUDGET")
        result = verify_generation(access["generation"], payload, self.mode)
        envelope = json.loads(request["messages"][1]["content"])
        refs = protocol.context_references({"chunks": envelope["retrieved_context"]["chunks"]})
        if (
            envelope.get("allowed_context_references") != refs
            or access
            != {
                "generation": asdict(result),
                "included": refs,
                "sent_to_endpoint": refs if result.endpoint_sent else [],
                "retrieval_consumed": bool(refs) and result.endpoint_sent,
                "interpretation": "TRANSMISSION_NOT_CAUSAL_OR_SCIENTIFIC_EVIDENCE",
            }
            or result.final != wire
        ):
            raise ContractError("CONTEXT_TRANSMISSION_MISMATCH")

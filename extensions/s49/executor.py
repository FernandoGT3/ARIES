"""Typed generative port using the existing HTTP envelope and S41 killable worker."""

import json
from collections.abc import Callable
from dataclasses import asdict, dataclass
from math import isfinite
from multiprocessing.connection import Connection
from os import getpid
from pathlib import Path
from time import monotonic
from typing import Any, Protocol

from s37_gcp.config import InferenceError, Settings
from s37_gcp.protocol import completion
from s37_gcp.transport import HttpTransport, Reply
from s41_p.supervision import attempt
from s43_m.agents import SyntheticExecutor

from aries.contracts import ContractError
from aries.preprocessing import PreparedDocument
from aries.preprocessing.contracts import fingerprint

from .diagnostics import Journal, failure
from .protocol import http_payload
from .token_preflight import Preflight


@dataclass(frozen=True)
class Generation:
    final: str
    provenance: str
    request_sha256: str
    duration_seconds: float
    usage: dict[str, Any] | None
    endpoint_sent: bool


class Executor(Protocol):
    mode: str

    def invoke(self, request: dict[str, Any], doc: PreparedDocument) -> Generation: ...


class SimulatedExecutor:
    mode = "SIMULATED"

    def __init__(
        self,
        failure: str | None = None,
        agent: str = "classification",
        *,
        payload_builder: Callable[
            [dict[str, Any], PreparedDocument], dict[str, Any]
        ] = http_payload,
        summarization_message_limit: int = 16000,
        message_limits: dict[str, int] | None = None,
        summary_simulation: Callable[[PreparedDocument], dict[str, Any]] | None = None,
    ) -> None:
        if (
            type(summarization_message_limit) is not int
            or not 16000 <= summarization_message_limit <= 32000
        ):
            raise ContractError("PROSPECTIVE_MESSAGE_LIMIT_INVALID")
        if summarization_message_limit != 16000 and payload_builder is http_payload:
            raise ContractError("PROSPECTIVE_BUILDER_REQUIRED")
        if message_limits is not None:
            if (
                summarization_message_limit != 16000
                or set(message_limits) != {"classification", "extraction", "summarization"}
                or any(
                    type(limit) is not int or not 16000 <= limit <= 32000
                    for limit in message_limits.values()
                )
                or payload_builder is http_payload
            ):
                raise ContractError("PROSPECTIVE_MESSAGE_LIMIT_INVALID")
            self.message_limits = dict(message_limits)
        else:
            self.message_limits = {
                "classification": 16000,
                "extraction": 16000,
                "summarization": summarization_message_limit,
            }
        self.summarization_message_limit = self.message_limits["summarization"]
        self.inner = SyntheticExecutor(failure, agent)
        self.payload_builder = payload_builder
        self.summary_simulation = summary_simulation
        self.calls = 0

    def invoke(self, request: dict[str, Any], doc: PreparedDocument) -> Generation:
        began = monotonic()
        payload = self.payload_builder(request, doc)
        if payload["messages"] != request["messages"]:
            raise ContractError("PROSPECTIVE_MESSAGES_CHANGED")
        agent = request.get("agent")
        limit = self.message_limits.get(agent, 16000) if isinstance(agent, str) else 16000
        if sum(len(m["content"]) for m in payload["messages"]) > limit:
            raise ContractError("S49_PROMPT_BUDGET")
        self.calls += 1
        final = self.inner.invoke(request)
        if request.get("agent") == "summarization" and self.summary_simulation is not None:
            wire = json.loads(final)
            wire["result"].update(self.summary_simulation(doc))
            final = json.dumps(wire, ensure_ascii=True)
        # Pass even simulated replies through the real HTTP completion validator.
        wire = {
            "model": Settings().model,
            "choices": [
                {"finish_reason": "stop", "message": {"role": "assistant", "content": final}}
            ],
        }
        content, _ = completion(wire, Settings())
        return Generation(
            content, self.mode, fingerprint(payload), monotonic() - began, None, False
        )


def simulated_worker(
    channel: Connection,
    request: dict[str, Any],
    document: PreparedDocument,
    failure: str | None,
    agent: str,
) -> None:
    """Run the deterministic fixture through the real S41 spawn/IPC boundary."""
    try:
        generation = SimulatedExecutor(failure, agent).invoke(request, document)
        channel.send({"generation": asdict(generation), "error": None, "worker_pid": getpid()})
    except TimeoutError:
        channel.send({"generation": None, "error": "ATTEMPT_DEADLINE", "worker_pid": getpid()})
    except BaseException:
        channel.send({"generation": None, "error": "WORKER_FAILED", "worker_pid": getpid()})
    finally:
        channel.close()


class SpawnSimulatedExecutor:
    """Offline-only proof that S49 works through S41's actual spawn lifecycle.

    This executor never creates an HTTP transport. Its result remains SIMULATED,
    has no token usage, and reports child PIDs only to the in-memory test harness.
    """

    mode = "SIMULATED"

    def __init__(
        self,
        guard: Callable[[], None],
        *,
        timeout: float,
        failure: str | None = None,
        agent: str = "classification",
    ) -> None:
        if type(timeout) not in (float, int) or not isfinite(timeout) or timeout <= 0:
            raise ContractError("INVALID_S49_LIMITS")
        self.guard = guard
        self.timeout = timeout
        self.failure = failure
        self.agent = agent
        self.calls = 0
        self.worker_pids: list[int] = []

    def invoke(self, request: dict[str, Any], doc: PreparedDocument) -> Generation:
        self.calls += 1
        result = attempt(
            doc,
            mode="SIMULATED",
            key_file=None,
            scenario="standard",
            timeout=self.timeout,
            guard=self.guard,
            worker_target=simulated_worker,
            worker_arguments=(request, doc, self.failure, self.agent),
        )
        pid = result.get("worker_pid")
        if type(pid) is not int or pid <= 0:
            raise ContractError("INVALID_WORKER_RESULT")
        self.worker_pids.append(pid)
        if result.get("error") is not None:
            raise InferenceError(result["error"])
        value = result.get("generation")
        if not isinstance(value, dict):
            raise ContractError("INVALID_WORKER_RESULT")
        return Generation(**value)


def worker(
    channel: Connection, payload: dict[str, Any], key_file: Path, diagnostics: bool = False
) -> None:
    """Only final content and usage cross the process boundary, never reasoning."""
    stage = "transport_init"

    def observe(event: dict[str, Any]) -> None:
        nonlocal stage
        stage = event["stage"]
        if diagnostics:
            channel.send({"diagnostic": {**event, "pid": getpid()}})

    try:
        start = monotonic()
        observe({"stage": stage})
        reply: Reply = HttpTransport(
            Settings(), key_file, observer=observe if diagnostics else None
        ).request("POST", "/v1/chat/completions", payload)
        observe(
            {
                "stage": "completion_parse",
                "response_received": True,
                "usage": reply.payload.get("usage") if isinstance(reply.payload, dict) else None,
            }
        )
        content, usage = completion(reply.payload, Settings())
        observe({"stage": "worker_result", "usage": usage, "response_received": True})
        value = asdict(
            Generation(content, "LIVE", fingerprint(payload), monotonic() - start, usage, True)
        )
        stage = "ipc_send"
        channel.send({"generation": value, "error": None})
    except BaseException as error:
        if diagnostics:
            channel.send({"diagnostic": {"stage": stage, "pid": getpid(), **failure(error)}})
        channel.send(
            {
                "generation": None,
                "error": error.code if isinstance(error, InferenceError) else "WORKER_FAILED",
            }
        )
    finally:
        channel.close()


class LiveExecutor:
    """Session owner supplies a re-opening authorization/rights/deadline gate.

    Constructed only by the supervised workload. There is no public CLI capable
    of granting permission, starting a VM, or switching simulation into LIVE.
    """

    mode = "LIVE"

    def __init__(
        self,
        key_file: Path,
        guard: Callable[[], None],
        *,
        timeout: float,
        max_calls: int,
        max_total_tokens: int,
        diagnostics: Journal | None = None,
        token_preflight: Preflight | None = None,
    ) -> None:
        if (
            type(timeout) not in (float, int)
            or not isfinite(timeout)
            or not 0 < timeout <= 185
            or type(max_calls) is not int
            or not 1 <= max_calls <= 3
            or type(max_total_tokens) is not int
            or max_total_tokens <= 0
        ):
            raise ContractError("INVALID_S49_LIMITS")
        self.key_file, self.guard, self.timeout = key_file, guard, timeout
        self.max_calls, self.max_total_tokens = max_calls, max_total_tokens
        self.calls = self.tokens = 0
        self.diagnostics = diagnostics
        self.token_preflight = token_preflight

    def invoke(self, request: dict[str, Any], doc: PreparedDocument) -> Generation:
        try:
            return self._invoke(request, doc)
        except BaseException as error:
            if self.diagnostics is not None:
                self.diagnostics.emit({"stage": "executor_error", **failure(error)})
            raise

    def _invoke(self, request: dict[str, Any], doc: PreparedDocument) -> Generation:
        self.guard()
        if self.calls >= self.max_calls or self.tokens >= self.max_total_tokens:
            raise ContractError("S49_CALL_OR_TOKEN_LIMIT")
        payload = http_payload(request, doc)
        # Conservative byte upper bound avoids an unbudgeted tokenize request.
        bound = sum(len(m["content"].encode()) for m in payload["messages"]) + 1024 + 256
        if bound + self.tokens > self.max_total_tokens or bound > 32768:
            raise ContractError("S49_TOKEN_RESERVE_REQUIRED")
        if self.token_preflight is not None:
            evidence = self.token_preflight.check(payload, self.tokens)
            if (
                evidence["prompt_tokens"] + evidence["output_reserve_tokens"] + self.tokens
                > self.max_total_tokens
            ):
                raise ContractError("S49_SESSION_TOKEN_RESERVE_EXCEEDED")
            if self.diagnostics is not None:
                self.diagnostics.emit({"stage": "token_preflight", "evidence": evidence})
        self.calls += 1  # uncertain transport failure consumes this attempt, never retry
        if self.diagnostics is not None:
            self.diagnostics.attempt = self.calls
            self.diagnostics.agent = request["agent"]
            self.diagnostics.emit({"stage": "attempt_started"})
        result = attempt(
            doc,
            mode="LIVE",
            key_file=self.key_file,
            scenario="standard",
            timeout=self.timeout,
            guard=self.guard,
            worker_target=worker,
            worker_arguments=(payload, self.key_file, self.diagnostics is not None),
            on_diagnostic=self.diagnostics.emit if self.diagnostics else None,
        )
        if result["error"] is not None:
            raise InferenceError(result["error"])
        generation = Generation(**result["generation"])
        usage = generation.usage
        if not isinstance(usage, dict) or any(
            type(usage.get(k)) is not int or usage[k] < 0
            for k in ("prompt_tokens", "completion_tokens")
        ):
            raise ContractError("S49_USAGE_REQUIRED")
        self.tokens += usage["prompt_tokens"] + usage["completion_tokens"]
        if usage["completion_tokens"] > 1024 or self.tokens > self.max_total_tokens:
            raise ContractError("S49_TOKEN_LIMIT")
        return generation


def verify_generation(value: dict[str, Any], payload: dict[str, Any], mode: str) -> Generation:
    result = Generation(**value)
    if (
        result.provenance != mode
        or mode not in {"SIMULATED", "LIVE"}
        or result.request_sha256 != fingerprint(payload)
        or result.endpoint_sent is not (mode == "LIVE")
        or not isinstance(result.final, str)
        or len(result.final.encode()) > 131072
        or not 0 <= result.duration_seconds < 86400
        or (mode == "SIMULATED" and result.usage is not None)
    ):
        raise ContractError("GENERATION_PROVENANCE_MISMATCH")
    if mode == "LIVE":
        usage = result.usage
        if (
            not isinstance(usage, dict)
            or set(usage) != {"prompt_tokens", "completion_tokens", "total_tokens"}
            or any(type(v) is not int or v < 0 for v in usage.values())
            or usage["total_tokens"] != usage["prompt_tokens"] + usage["completion_tokens"]
            or usage["completion_tokens"] > 1024
        ):
            raise ContractError("INVALID_LIVE_USAGE")
    return result

"""Killable worker for one generation; no retry, shell or cloud lifecycle commands."""

import multiprocessing
import time
from collections.abc import Callable
from multiprocessing.connection import Connection
from pathlib import Path
from typing import Any, cast

from s37_gcp.config import InferenceError, Settings
from s37_gcp.transport import HttpTransport, Reply, Transport
from s37_gcp_v2.adapter import LlamaClassifier
from s39_p.methods import SyntheticTransport
from s39_p.workflow import failure_state

from aries.classification.contracts import ClassificationError
from aries.contracts import ContractError
from aries.preprocessing import PreparedDocument

from .contracts import require


class FinalOnlyTransport:
    """Retain final text/usage only, never the optional hidden reasoning field."""

    def __init__(self, inner: Transport) -> None:
        self.inner = inner
        self.final: str | None = None

    def request(self, method: str, path: str, payload: dict[str, Any] | None = None) -> Reply:
        reply = self.inner.request(method, path, payload)
        try:
            content = reply.payload["choices"][0]["message"]["content"]
            if isinstance(content, str):
                self.final = content
        except (TypeError, KeyError, IndexError):
            pass  # Adapter validates the envelope; absence is not converted to a result.
        return reply


def _worker(
    channel: Connection,
    document: PreparedDocument,
    mode: str,
    key_file: Path | None,
    scenario: str,
) -> None:
    try:
        if mode == "SIMULATED":
            if scenario == "hang":
                time.sleep(60)  # Killable test fixture, never an alternative transport.
            inner: Transport = SyntheticTransport("standard" if scenario == "hang" else scenario)
        else:
            require(mode == "LIVE" and key_file is not None, "LIVE_TRANSPORT_NOT_CONFIGURED")
            assert key_file is not None
            inner = HttpTransport(Settings(), key_file)
        transport = FinalOnlyTransport(inner)
        classifier = LlamaClassifier(transport, Settings())
        result, error, state = None, None, "SUCCEEDED"
        try:
            result = classifier.classify(document).to_mapping()
        except ClassificationError as failure:
            error = failure.code
            state = failure_state(error)
        except ContractError:
            state, error = "INVALID_RESPONSE", "INVALID_OUTPUT_SCHEMA"
        channel.send(
            {
                "state": state,
                "error_code": error,
                "result": result,
                "final_content": transport.final,
                "telemetry": classifier.last_telemetry if mode == "LIVE" else None,
            }
        )
    except BaseException:
        channel.send(
            {
                "state": "OPERATIONAL_ERROR",
                "error_code": "WORKER_FAILED",
                "result": None,
                "final_content": None,
                "telemetry": None,
            }
        )
    finally:
        channel.close()


def attempt(
    document: PreparedDocument,
    *,
    mode: str,
    key_file: Path | None,
    scenario: str,
    timeout: float,
    guard: Callable[[], None],
    worker_target: Callable[..., None] | None = None,
    worker_arguments: tuple[Any, ...] = (),
    on_diagnostic: Callable[[dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    """Spawn isolates the worker; external watchdog covers parent/host failure."""
    guard()  # Approval/integrity checked immediately before constructing the worker.
    context = multiprocessing.get_context("spawn")
    receive, send = context.Pipe(duplex=False)
    # Prospective workloads reuse this exact cancellation boundary. Historical callers
    # keep the original worker and arguments; no historical allowlist is broadened.
    worker = context.Process(
        target=worker_target or _worker,
        args=(send, *worker_arguments)
        if worker_target is not None
        else (send, document, mode, key_file, scenario),
    )
    start = time.monotonic()
    completed = False
    phase = "worker_started"
    try:
        worker.start()
        send.close()
        if on_diagnostic is not None:
            on_diagnostic({"stage": "worker_started", "pid": worker.pid})
        while True:
            phase = "supervisor_gate"
            guard()
            phase = "attempt_error"
            if time.monotonic() - start >= timeout:
                raise InferenceError("ATTEMPT_DEADLINE")
            if receive.poll(min(0.05, max(0.0, timeout - (time.monotonic() - start)))):
                try:
                    value = receive.recv()
                except EOFError as error:
                    raise InferenceError("WORKER_FAILED") from error
                require(isinstance(value, dict), "INVALID_WORKER_RESULT")
                if on_diagnostic is not None and set(value) == {"diagnostic"}:
                    require(isinstance(value["diagnostic"], dict), "INVALID_WORKER_RESULT")
                    on_diagnostic(value["diagnostic"])
                    continue
                completed = True
                return cast(dict[str, Any], value)
            if not worker.is_alive():
                raise InferenceError("WORKER_FAILED")
    except BaseException as error:
        if on_diagnostic is not None:
            on_diagnostic(
                {
                    "stage": phase,
                    "code": getattr(error, "code", str(error)),
                    "exception_type": type(error).__name__,
                }
            )
        raise
    finally:
        try:
            if worker.pid is not None:
                if completed and on_diagnostic is not None:
                    worker.join(timeout=min(0.1, max(0, timeout - (time.monotonic() - start))))
                cancelled = worker.is_alive()
                if worker.is_alive():
                    worker.terminate()
                worker.join(timeout=1)
                if worker.is_alive():
                    worker.kill()
                    worker.join(timeout=1)
                require(not worker.is_alive(), "WORKER_CANCELLATION_UNCONFIRMED")
                if on_diagnostic is not None:
                    on_diagnostic(
                        {
                            "stage": "worker_exit",
                            "pid": worker.pid,
                            "exitcode": worker.exitcode,
                            "cancelled_by_parent": cancelled,
                        }
                    )
        finally:
            receive.close()
            send.close()

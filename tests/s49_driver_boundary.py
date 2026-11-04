"""TEST ONLY: external boundaries for the actual -m driver and spawn children.

Loaded by a temporary sitecustomize in an isolated test process. No production
runner imports this module. Network and cloud commands fail closed.
"""

import json
import os
import signal
import socket
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from s37_gcp.config import InferenceError
from s37_gcp.transport import Reply
from s39_p.storage import unseal
from s43_m.agents import AGENTS, SyntheticExecutor
from s48.embedding import Encoder, descriptor
from s49.operational import preflight as concrete_preflight
from test_s49 import Control


def install():
    root = Path(os.environ["ARIES_DRIVER_TEST_ROOT"])

    def record(kind, **value):
        with (root / "events.jsonl").open("a") as stream:
            stream.write(json.dumps({"kind": kind, "pid": os.getpid(), **value}) + "\n")

    def forbidden(*args, **kwargs):
        raise AssertionError("EXTERNAL_IO_FORBIDDEN")

    def encode(self, texts):
        values = []
        for text in texts:
            vector = np.zeros(384, dtype=np.float32)
            vector[0], vector[1] = 1, len(text) / 100
            values.append((vector / np.linalg.norm(vector)).tolist())
        return values

    def encoder(directory):
        value = object.__new__(Encoder)
        value.identity = descriptor()
        return value

    class TestControl(Control):
        mode = "LIVE"  # Exercises the LIVE branch with TEST ONLY responses.

        def execution_window_gate(self):
            record("window-gate")

        def observe(self):
            if getattr(self, "observer", None) is not None:
                self.observer.check()
            return super().observe()

        def open(self, deadline):
            record("open")
            super().open(deadline)

        def close(self, deadline):
            record("close")
            return super().close(deadline)

    def preflight(directory, expected, *, token_preflight=None):
        assert token_preflight is None
        record("preflight")
        dossier = unseal(directory / "dossier.json")
        from aries.preprocessing.contracts import fingerprint

        assert fingerprint(dossier) == expected
        control = TestControl()
        control.config = SimpleNamespace(
            plan_directory=str(directory / "graph-plan"),
            plan_sha256=dossier["graph_plan_sha256"],
            api_key_path=str(directory / "api.key"),
        )
        control.shutdown_plan = None
        control.cloud = SimpleNamespace(
            describe=lambda timeout: {},
            commands=SimpleNamespace(run=lambda command, timeout: record("scheduling")),
        )
        return dossier, control

    class Guard:
        def __init__(self, cloud):
            pass

        def application_command(self, *args):
            return ["TEST_ONLY"]

        def verify_configured(self, *args):
            pass

    def transport(self, method, path, payload=None):
        assert (method, path) == ("POST", "/v1/chat/completions")
        envelope = json.loads(payload["messages"][1]["content"])
        agent = AGENTS[len(envelope["upstream"])]
        record("transport", agent=agent)
        scenario = os.environ.get("ARIES_DRIVER_TEST_FAILURE")
        if self.observer:
            self.observer({"stage": "connect"})
        if scenario == "exit":
            os._exit(7)
        if scenario in {"transport", "timeout", "http"}:
            if scenario == "http" and self.observer:
                self.observer(
                    {"stage": "response_headers", "http_status": 403, "response_received": True}
                )
            raise InferenceError(
                {
                    "transport": "TRANSPORT_FAILED",
                    "timeout": "READ_TIMEOUT",
                    "http": "HTTP_FORBIDDEN",
                }[scenario]
            )
        if self.observer:
            self.observer({"stage": "request_sent", "request_sent": True})
            if (
                scenario in {"a06_parent_sighup", "a06_parent_sigterm", "a06_parent_sigkill"}
                and agent == "extraction"
            ):
                # Wait until the parent durably records the diagnostic before loss.
                output = Path(unseal(root / "dossier.json")["output_directory"])
                for _ in range(100):
                    persisted = [
                        unseal(path)
                        for path in sorted((output / "diagnostics").glob("[0-9]*.json"))
                    ]
                    if any(
                        row["agent"] == "extraction" and row["stage"] == "request_sent"
                        for row in persisted
                    ):
                        break
                    time.sleep(0.05)
                else:
                    raise AssertionError("TEST_ONLY_DIAGNOSTIC_NOT_PERSISTED")
                os.kill(
                    os.getppid(),
                    {
                        "a06_parent_sighup": signal.SIGHUP,
                        "a06_parent_sigterm": signal.SIGTERM,
                        "a06_parent_sigkill": signal.SIGKILL,
                    }[scenario],
                )
                os._exit(0)  # TEST ONLY: model the loss of a controlling supervisor.
            if scenario == "launcher_loss" and agent == "extraction":
                dossier = unseal(root / "dossier.json")
                observation = unseal(Path(dossier["audit_directory"] + "-observer") / "000000.json")
                os.kill(observation["supervisor"]["ppid"], signal.SIGKILL)
                time.sleep(20)  # Guard must cancel; never return a completion.
            if scenario == "a06_worker_timeout" and agent == "extraction":
                time.sleep(20)  # TEST ONLY: parent must cancel this unfinished worker.
            self.observer(
                {"stage": "response_headers", "http_status": 200, "response_received": True}
            )
        content = SyntheticExecutor().invoke({"agent": agent, "messages": payload["messages"]})
        if scenario == "parse":
            content = "invalid json TEST ONLY"
        return Reply(
            {
                "model": "gpt-oss-20b",
                "choices": [
                    {"finish_reason": "stop", "message": {"role": "assistant", "content": content}}
                ],
                "usage": {"prompt_tokens": 100, "completion_tokens": 50, "total_tokens": 150},
            },
            0.01,
            0.01,
        )

    for target, replacement in (
        ("s49.operational.preflight", preflight),
        ("s49.operational.AdministrativeShutdownGuard", Guard),
        ("s49.operational.Encoder", encoder),
        ("s48.embedding.Encoder.encode", encode),
        ("s37_gcp.transport.HttpTransport.request", transport),
        ("s42_p.cloud.GCloud.__init__", forbidden),
    ):
        patch(target, replacement).start()
    scenario = os.environ.get("ARIES_DRIVER_TEST_FAILURE")
    if scenario == "init":

        def bad_init(*args, **kwargs):
            raise InferenceError("PRIVATE_KEY_REQUIRED")

        patch("s49.executor.HttpTransport.__init__", bad_init).start()
    if scenario == "persist":
        from s39_p.storage import save as original_save

        def bad_save(path, value):
            if path.name == "result.json":
                raise OSError("PRIVATE MESSAGE MUST NOT BE RECORDED")
            return original_save(path, value)

        patch("s39_p.storage.save", bad_save).start()
    socket.socket.connect = forbidden
    socket.socket.connect_ex = forbidden

    if os.environ.get("ARIES_DRIVER_CONCRETE") == "1":
        # Restore the actual preflight and use only fake administrative/guest I/O.
        from s49_temporal_boundary import install_concrete

        install_concrete(root, record, concrete_preflight)

"""Private validated-agent checkpoints, never a final graph/session receipt."""

from datetime import datetime
from pathlib import Path
from typing import Any

from s39_p import storage
from s48.governance import verify_snapshot

from aries.classification.contracts import instant_from_json
from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint

from . import protocol

SCHEMA = "s49-validated-agent-checkpoint-v1"


class Checkpoints:
    def __init__(self, graph: Path, plan: dict[str, Any]) -> None:
        self.directory = graph / "agent-checkpoints"
        storage.create(self.directory)
        self.plan = plan
        self.previous: str | None = None

    def save(
        self,
        agent: str,
        wire: str,
        context: dict[str, Any],
        upstream: dict[str, Any],
        instant: datetime,
        access: dict[str, Any],
        parsed: dict[str, Any],
        refs: list[Any],
    ) -> None:
        value = {
            "schema": SCHEMA,
            "plan_sha256": fingerprint(self.plan),
            "agent": agent,
            "previous_sha256": self.previous,
            "provenance": self.plan["config"]["mode"],
            "context": context,
            "upstream": upstream,
            "at": instant.isoformat(),
            "completion": wire,
            "access": access,
            "validated_result": parsed,
            "context_references": refs,
            "state": "CONTRACT_VALIDATED",
            "session_shutdown": "NOT_ATTESTED",
            "scientific_evaluation": "NOT_PERFORMED",
        }
        path = self.directory / f"{agent}.json"
        storage.save(path, value)
        digest = fingerprint(value)
        reopen(path, self.plan, digest)
        self.previous = digest


def reopen(path: Path, plan: dict[str, Any], expected_sha256: str) -> dict[str, Any]:
    """Replay contracts only; the caller supplies the trusted checkpoint digest."""
    from .graph import GraphPorts
    from .workflow import implementation

    value = storage.unseal(path)
    if (
        fingerprint(value) != expected_sha256
        or value["schema"] != SCHEMA
        or value["plan_sha256"] != fingerprint(plan)
        or plan["software"] != implementation()
        or value["provenance"] != plan["config"]["mode"]
        or value["state"] != "CONTRACT_VALIDATED"
        or value["session_shutdown"] != "NOT_ATTESTED"
        or value["scientific_evaluation"] != "NOT_PERFORMED"
    ):
        raise ContractError("AGENT_CHECKPOINT_MISMATCH")
    doc = verify_snapshot(plan["snapshot"])
    request = protocol.request(value["agent"], doc, value["context"], value["upstream"])
    GraphPorts(doc, value["provenance"]).verify_access(
        value["access"], request, value["completion"]
    )
    parsed, refs = protocol.parse(
        value["agent"],
        value["completion"],
        doc,
        value["context"],
        value["upstream"],
        instant_from_json(value["at"]),
    )
    if (
        fingerprint(parsed) != fingerprint(value["validated_result"])
        or refs != value["context_references"]
    ):
        raise ContractError("AGENT_CHECKPOINT_RESULT_MISMATCH")
    return value

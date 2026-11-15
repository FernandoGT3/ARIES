"""C1-v3 execution scope and its aggregate ledger (E1 section 18; ADR-052, item 8).

The scope is one human decision for the whole C1-v3 condition, bound to the frozen E1,
the C1-v3 producer, E23/P13, the sealed Q-v2 stage A, the GCP processing authorization
and the predecessor scope (whose 55 attempts stay recorded there, never reset).

It fixes the conservative E1 ceilings: 85 calls in total (A06 13, A08 39, A08-iso 7,
r2 26; R*r2 excluded), 36 session slots and 435,200 reserved tokens. Every phase
decision is bound to it, and every item is charged in its ledger BEFORE the registry
claim, under an exclusive file lock: the balance is checked and the charge written
atomically, so two sessions can never spend the same last call. A charge is never
released (an interrupted or uncertain item stays consumed, zero retry), and calls saved
by deduplication are never moved to another phase. The ledger is plain sealed files,
rebuildable and auditable from disk.
"""

from __future__ import annotations

import fcntl
import os
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from s39_p import storage
from s41_p.contracts import require
from s51_b_c1_diagnostic.authorization import RETENTION

from aries.classification.contracts import instant_from_json
from aries.extraction.workflow import file_hash
from aries.preprocessing.contracts import fingerprint

from . import binding, phases

SCHEMA = "s51-c1v3-execution-scope-v1"
PURPOSE = "S51_C1V3_E1_EXECUTION_SCOPE"
CHARGE_SCHEMA = "s51-c1v3-scope-charge-v1"
SLOTS_SCHEMA = "s51-c1v3-scope-slots-v1"
# E1 section 18 and section 8: the conservative ceilings, never redistributed.
PHASE_ORDER = ("A06", "A08", "A08_ISO", "R2")
LIMITS: dict[str, Any] = {
    "total_calls": 85,
    "phase_calls": {"A06": 13, "A08": 39, "A08_ISO": 7, "R2": 26},
    "session_slots": 36,
    "reserved_tokens": 435_200,
}
# The C1 GCP v2 authorization is reused by hash only for what it already approved;
# its 69 is the C1 batch-ledger cap and is never consumed nor reset by the C1-v3.
REUSED = (
    "E23_TRANSMISSION_RIGHTS",
    "PROJECT_VM_FIREWALL_AND_TARGET",
    "RUNTIME_IDENTITY",
    "MODEL_IDENTITY",
    "PER_SESSION_LIMITS_3_CALLS_98304_TOKENS",
    "RETENTION",
)
NOT_REUSED = ("C1_BATCH_LEDGER_ATTEMPTS", "C1_BATCH_LEDGER_TOKENS")
RATE_REFERENCE = "HISTORICAL_USD_0.268_PER_HOUR_NOT_CONFIRMED_CURRENT"
COUNTS = (
    "c1_ledger_attempts",
    "c1_ledger_cap",
    "f3_registry_attempts",
    "historical_attempts_total",
)
PREDECESSOR_KEYS = {"reference", "sha256", "status", *COUNTS}
KEYS = {
    "schema",
    "kind",
    "approved_by",
    "reference",
    "provenance",
    "received_at",
    "expires_at",
    "revoked",
    "purpose",
    "e1_sha256",
    "adr",
    "producer_sha256",
    "c1v2_producer_sha256",
    "corpus_sha256",
    "population",
    "stage_a",
    "gcp_authorization_sha256",
    "predecessor_scope",
    "gcp_relation",
    "authorized_phases",
    "authorized_slots",
    "budget",
    "limits",
    "retention",
    "ledger_directory",
    "retry",
    "fallback",
}


def _text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def stage_a_binding(directory: Path) -> dict[str, str]:
    """The sealed Q-v2 stage A this scope relies on (selo and inventory, by file hash)."""
    directory = Path(directory)
    return {
        "directory": str(directory),
        "seal_sha256": file_hash(directory / "seal.json"),
        "inventory_sha256": file_hash(directory / "inventory.json"),
    }


def build(
    corpus: dict[str, Any],
    gcp_authorization: dict[str, Any],
    *,
    stage_a: Path,
    predecessor: dict[str, Any],
    ledger: Path,
    approved_by: str,
    reference: str,
    provenance: str,
    received_at: datetime,
    expires_at: datetime,
    authorized_phases: list[str],
    authorized_slots: int,
    budget_usd: float,
) -> dict[str, Any]:
    value = {
        "schema": SCHEMA,
        "kind": "HUMAN_DECISION",
        "approved_by": approved_by,
        "reference": reference,
        "provenance": provenance,
        "received_at": received_at.isoformat(),
        "expires_at": expires_at.isoformat(),
        "revoked": False,
        "purpose": PURPOSE,
        "e1_sha256": binding.verify_preregistration(),
        "adr": "ADR-052",
        "producer_sha256": fingerprint(binding.implementation()),
        "c1v2_producer_sha256": binding.verify_c1v2_producer(),
        "corpus_sha256": fingerprint(corpus),
        "population": {"P13": list(phases.P13), "P7": list(phases.P7)},
        "stage_a": stage_a_binding(stage_a),
        "gcp_authorization_sha256": fingerprint(gcp_authorization),
        "predecessor_scope": predecessor,
        "gcp_relation": {
            "gcp_authorization_reference": gcp_authorization["reference"],
            "reused": list(REUSED),
            "not_reused": list(NOT_REUSED),
            "additional_calls_approved": LIMITS["total_calls"],
        },
        "authorized_phases": [p for p in PHASE_ORDER if p in authorized_phases],
        "authorized_slots": authorized_slots,
        "budget": {
            "declared_usd_ceiling": budget_usd,
            "rate_reference": RATE_REFERENCE,
            "billing_cutoff": False,
        },
        "limits": LIMITS,
        "retention": RETENTION,
        "ledger_directory": str(storage.private(ledger)),
        "retry": 0,
        "fallback": False,
    }
    validate(value, corpus, gcp_authorization, received_at)
    return value


def validate(
    value: dict[str, Any],
    corpus: dict[str, Any],
    gcp_authorization: dict[str, Any],
    now: datetime,
) -> dict[str, Any]:
    """Admit the scope only if it is the frozen E1 condition, unexpired and unchanged."""
    require(isinstance(value, dict) and set(value) == KEYS, "C1V3_SCOPE_INVALID")
    received = instant_from_json(value["received_at"])
    expires = instant_from_json(value["expires_at"])
    predecessor = value["predecessor_scope"]
    require(
        value["schema"] == SCHEMA
        and value["kind"] == "HUMAN_DECISION"
        and value["purpose"] == PURPOSE
        and all(_text(value[k]) for k in ("approved_by", "reference", "provenance"))
        and value["revoked"] is False
        and received <= now < expires
        and expires <= instant_from_json(gcp_authorization["expires_at"])
        and value["adr"] == "ADR-052"
        and value["limits"] == LIMITS
        and value["retention"] == RETENTION
        and value["retry"] == 0
        and value["fallback"] is False
        and _text(value["ledger_directory"])
        and isinstance(predecessor, dict)
        and set(predecessor) == PREDECESSOR_KEYS
        and predecessor["status"] == "PRESERVED_NOT_RESET"
        and all(type(predecessor[k]) is int and predecessor[k] >= 0 for k in COUNTS)
        and predecessor["historical_attempts_total"]
        == predecessor["c1_ledger_attempts"] + predecessor["f3_registry_attempts"]
        and predecessor["c1_ledger_attempts"] <= predecessor["c1_ledger_cap"] == 69
        and value["gcp_relation"]
        == {
            "gcp_authorization_reference": gcp_authorization["reference"],
            "reused": list(REUSED),
            "not_reused": list(NOT_REUSED),
            "additional_calls_approved": LIMITS["total_calls"],
        }
        and isinstance(value["authorized_phases"], list)
        and bool(value["authorized_phases"])
        and value["authorized_phases"]
        == [p for p in PHASE_ORDER if p in value["authorized_phases"]]
        and type(value["authorized_slots"]) is int
        and 1 <= value["authorized_slots"] <= LIMITS["session_slots"]
        and isinstance(value["budget"], dict)
        and set(value["budget"]) == {"declared_usd_ceiling", "rate_reference", "billing_cutoff"}
        and isinstance(value["budget"]["declared_usd_ceiling"], (int, float))
        and value["budget"]["declared_usd_ceiling"] > 0
        and value["budget"]["rate_reference"] == RATE_REFERENCE
        and value["budget"]["billing_cutoff"] is False,
        "C1V3_SCOPE_INVALID",
    )
    require(value["e1_sha256"] == binding.verify_preregistration(), "C1V3_E1_CHANGED")
    require(
        value["producer_sha256"] == fingerprint(binding.implementation())
        and value["c1v2_producer_sha256"] == binding.verify_c1v2_producer(),
        "C1V3_PRODUCER_CHANGED",
    )
    require(
        value["corpus_sha256"] == fingerprint(corpus)
        and value["population"] == {"P13": list(phases.P13), "P7": list(phases.P7)}
        and value["gcp_authorization_sha256"] == fingerprint(gcp_authorization),
        "C1V3_SCOPE_BINDING_MISMATCH",
    )
    stage = value["stage_a"]
    directory = Path(str(stage.get("directory", ""))) if isinstance(stage, dict) else None
    require(
        directory is not None
        and all((directory / name).is_file() for name in ("seal.json", "inventory.json"))
        and stage == stage_a_binding(directory),
        "C1V3_SCOPE_STAGE_A_CHANGED",
    )
    return value


class ScopeLedger:
    """Exclusive, append-only charges of one scope; never decremented."""

    def __init__(self, scope: dict[str, Any]) -> None:
        self.scope = scope
        self.root = storage.private(Path(scope["ledger_directory"]))
        self.limits = scope["limits"]

    @contextmanager
    def _locked(self) -> Iterator[None]:
        for name in ("", "charges", "slots"):
            path = self.root / name if name else self.root
            path.mkdir(mode=0o700, exist_ok=True)
            require(path.is_dir() and not path.is_symlink(), "C1V3_SCOPE_LEDGER_INVALID")
        handle = os.open(self.root / "lock", os.O_CREAT | os.O_RDWR, 0o600)
        try:
            fcntl.flock(handle, fcntl.LOCK_EX)
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)
            os.close(handle)

    def usage(self) -> dict[str, Any]:
        """Rebuilt from the sealed files: calls per phase, tokens and slots."""
        calls = {phase: 0 for phase in self.limits["phase_calls"]}
        tokens, slots, charges = 0, 0, []
        folder = self.root / "charges"
        for path in sorted(folder.glob("*.json")) if folder.is_dir() else []:
            charge = storage.unseal(path)
            require(charge["schema"] == CHARGE_SCHEMA, "C1V3_SCOPE_LEDGER_INVALID")
            calls[charge["phase"]] += 1
            tokens += charge["prompt_tokens"] + charge["output_reserve_tokens"]
            charges.append(charge)
        folder = self.root / "slots"
        for path in sorted(folder.glob("*.json")) if folder.is_dir() else []:
            record = storage.unseal(path)
            require(record["schema"] == SLOTS_SCHEMA, "C1V3_SCOPE_LEDGER_INVALID")
            slots += record["slots"]
        return {
            "calls": sum(calls.values()),
            "phase_calls": calls,
            "reserved_tokens": tokens,
            "session_slots": slots,
            "charges": charges,
        }

    def charge(
        self,
        phase: str,
        key: str,
        *,
        request_sha256: str,
        prompt_tokens: int,
        output_reserve_tokens: int,
        session_id: str,
        at: datetime,
    ) -> dict[str, Any]:
        """Before the registry claim: check every ceiling and record the call, atomically."""
        require(phase in self.limits["phase_calls"], "C1V3_SCOPE_PHASE_UNKNOWN")
        require(phase in self.scope["authorized_phases"], "C1V3_SCOPE_PHASE_NOT_AUTHORIZED")
        path = self.root / "charges" / f"{phase}--{key}.json"
        with self._locked():
            require(not path.exists(), "C1V3_SCOPE_ITEM_ALREADY_CHARGED")
            used = self.usage()
            require(used["calls"] + 1 <= self.limits["total_calls"], "C1V3_SCOPE_CALLS_EXHAUSTED")
            require(
                used["phase_calls"][phase] + 1 <= self.limits["phase_calls"][phase],
                "C1V3_SCOPE_PHASE_EXHAUSTED",
            )
            require(
                used["reserved_tokens"] + prompt_tokens + output_reserve_tokens
                <= self.limits["reserved_tokens"],
                "C1V3_SCOPE_TOKENS_EXHAUSTED",
            )
            value = {
                "schema": CHARGE_SCHEMA,
                "scope_sha256": fingerprint(self.scope),
                "phase": phase,
                "key": key,
                "request_sha256": request_sha256,
                "prompt_tokens": prompt_tokens,
                "output_reserve_tokens": output_reserve_tokens,
                "session_id": session_id,
                "at": at.isoformat(),
            }
            storage.save(path, value)
            return value

    def reserve_slots(self, campaign_id: str, phase: str, slots: int, at: datetime) -> None:
        """Every assembled slot, reserves included, counts against the 36 slots."""
        require(phase in self.limits["phase_calls"] and slots > 0, "C1V3_SCOPE_SLOTS_INVALID")
        path = self.root / "slots" / f"{campaign_id}.json"
        with self._locked():
            require(not path.exists(), "C1V3_SCOPE_CAMPAIGN_ALREADY_RESERVED")
            ceiling = min(self.limits["session_slots"], self.scope["authorized_slots"])
            require(
                self.usage()["session_slots"] + slots <= ceiling,
                "C1V3_SCOPE_SLOTS_EXHAUSTED",
            )
            storage.save(
                path,
                {
                    "schema": SLOTS_SCHEMA,
                    "scope_sha256": fingerprint(self.scope),
                    "campaign_id": campaign_id,
                    "phase": phase,
                    "slots": slots,
                    "at": at.isoformat(),
                },
            )


def reconcile(scope: dict[str, Any], decisions: list[dict[str, Any]]) -> dict[str, Any]:
    """Charge -> claim -> transport -> retained response -> outcome, per charged item.

    `remote_execution` separates NOT_SENT (no transport mark), UNKNOWN (transport
    started, no retained response: the model may or may not have run) and
    RESPONSE_RETAINED. A charge is never counted as an inference, an UNKNOWN is never
    counted as not executed; nothing is refunded and nothing becomes retryable. Claims
    without a charge are anomalies."""
    from s51_b_c1_diagnostic.registry import Registry

    ledger = ScopeLedger(scope)
    charges = ledger.usage()["charges"]
    registries = {d["phase"]: Registry(d) for d in decisions}
    rows, charged = [], set()
    for charge in charges:
        phase, key = charge["phase"], charge["key"]
        charged.add((phase, key))
        registry = registries.get(phase)
        present: set[str] = set()
        outcome = None
        if registry is not None:
            folder = registry.root / "items" / key
            if folder.is_dir():
                present = {p.name for p in folder.iterdir()}
            if "outcome.json" in present:
                outcome = storage.unseal(folder / "outcome.json")
        # Whether the request may have reached the model: without a transport mark it was
        # never sent; with one and no retained response the remote outcome is UNKNOWN (a
        # timeout or lost connection may still have run the inference).
        transport, retained = "transport.json" in present, "response.json" in present
        remote = "RESPONSE_RETAINED" if retained else "UNKNOWN" if transport else "NOT_SENT"
        if "claim.json" not in present:
            state = "CHARGED_NOT_CLAIMED"
        elif outcome is not None and retained:
            state = f"SENT_{outcome['status']}"
        elif outcome is not None:
            state = (
                "OPERATIONAL_ERROR_REMOTE_UNKNOWN" if transport else "OPERATIONAL_ERROR_NOT_SENT"
            )
        elif retained:
            state = "RESPONSE_RETAINED_NO_OUTCOME"
        elif transport:
            state = "UNCERTAIN"
        else:
            state = "CLAIMED_NO_TRANSPORT"
        rows.append(
            {
                "phase": phase,
                "key": key,
                "charged": True,
                "claimed": "claim.json" in present,
                "transport_started": "transport.json" in present,
                "response_retained": retained,
                "remote_execution": remote,
                "outcome": outcome["status"] if outcome else None,
                "state": state,
            }
        )
    anomalies = [
        {"phase": phase, "key": key, "state": "CLAIMED_NOT_CHARGED"}
        for phase, registry in registries.items()
        for key in registry.items
        if registry.claimed(key) and (phase, key) not in charged
    ]
    states: dict[str, int] = {}
    for row in rows:
        states[row["state"]] = states.get(row["state"], 0) + 1
    return {
        "charged": len(rows),
        "claimed": sum(r["claimed"] for r in rows),
        "transport_started": sum(r["transport_started"] for r in rows),
        "inferences_with_retained_response": sum(r["response_retained"] for r in rows),
        # Charged and consumed, but the request never left this machine.
        "not_sent": sum(r["remote_execution"] == "NOT_SENT" for r in rows),
        # Transport started without a retained response: executed or not is unknown.
        "remote_outcome_unknown": sum(r["remote_execution"] == "UNKNOWN" for r in rows),
        "outcome_not_recorded": sum(r["claimed"] and r["outcome"] is None for r in rows),
        "states": dict(sorted(states.items())),
        "items": rows,
        "anomalies": anomalies,
        "refunds": 0,
    }


def main(argv: list[str] | None = None) -> int:
    """Issue (or, with --dry-run, only preview) the scope; never contacts the cloud.

    The predecessor counts are derived from the sealed records, never typed."""
    import argparse
    import json

    from s51_a.corpus import reopen as reopen_corpus
    from s51_b_c1_diagnostic.registry import Registry
    from s51_b_c1_diagnostic.session import reopen_c1
    from s51_b_c1_operational.driver import failure_code

    from aries.contracts import ContractError

    parser = argparse.ArgumentParser(description="C1-v3 execution scope (no cloud)")
    for name in ("corpus", "c1-batch", "c1-ledger", "gcp-authorization", "f-authorization"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--corpus-sha256", required=True)
    parser.add_argument("--stage-a", type=Path, required=True)
    parser.add_argument("--ledger", type=Path, required=True)
    parser.add_argument("--authorized-phases", required=True, help="comma separated")
    parser.add_argument("--authorized-slots", type=int, required=True)
    parser.add_argument("--budget-usd", type=float, required=True)
    parser.add_argument("--expires-at", required=True)
    parser.add_argument("--approved-by", required=True)
    parser.add_argument("--reference", required=True)
    parser.add_argument("--provenance", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--dry-run", action="store_true")
    a = parser.parse_args(argv)
    try:
        output = storage.private(a.output)
        require(not output.exists(), "OUTPUT_MUST_BE_NEW_AND_INDEPENDENT")
        corpus = reopen_corpus(storage.private(a.corpus))
        require(fingerprint(corpus) == a.corpus_sha256, "C1V3_CORPUS_CHANGED")
        c1 = reopen_c1(storage.private(a.c1_batch), storage.private(a.c1_ledger), corpus)
        gcp = storage.unseal(storage.private(a.gcp_authorization))
        f_registry = Registry(storage.unseal(storage.private(a.f_authorization)))
        c1_attempts = len(c1["ledger"]["attempts"])
        f3_attempts = sum(f_registry.claimed(key) for key in f_registry.items)
        value = build(
            corpus,
            gcp,
            stage_a=a.stage_a,
            predecessor={
                "reference": gcp["reference"],
                "sha256": fingerprint(gcp),
                "c1_ledger_attempts": c1_attempts,
                "c1_ledger_cap": gcp["max_attempts_aggregated"],
                "f3_registry_attempts": f3_attempts,
                "historical_attempts_total": c1_attempts + f3_attempts,
                "status": "PRESERVED_NOT_RESET",
            },
            ledger=a.ledger,
            approved_by=a.approved_by,
            reference=a.reference,
            provenance=a.provenance,
            received_at=datetime.now(timezone.utc),
            expires_at=instant_from_json(a.expires_at),
            authorized_phases=[p.strip() for p in a.authorized_phases.split(",")],
            authorized_slots=a.authorized_slots,
            budget_usd=a.budget_usd,
        )
        if not a.dry_run:
            storage.save(output, value)
    except (ContractError, OSError, ValueError, KeyError) as error:
        print(json.dumps({"status": "FAIL", "code": failure_code(error, "C1V3_SCOPE_FAILED")}))
        return 2
    print(
        json.dumps(
            {
                "status": "C1V3_SCOPE_PREVIEW" if a.dry_run else "C1V3_SCOPE_WRITTEN",
                "scope_sha256": fingerprint(value),
                "scope": value,
                "generation_authorized_by_this_command": False,
            },
            indent=1,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

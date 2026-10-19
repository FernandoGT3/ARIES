"""Explicit limits, session approval and independently supplied control observations."""

import math
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from s37_gcp.config import MODEL_SHA256, RUNTIME_COMMIT, Settings
from s37_gcp_v2.protocol import configuration_id

from aries.classification.contracts import digest, instant_from_json
from aries.contracts import ContractError

PURPOSE = "AUTHOR_SYNTHETIC_CLASSIFICATION_ONLY"
ENVIRONMENT = "aries-llm/us-central1-a/aries-llm-dev"
BINARY_SHA256 = "8b78022d1ac134110e707d87dc9b5087425e32585607ee60474b717759c43cb4"


def require(condition: bool, code: str) -> None:
    if not condition:
        raise ContractError(code)


def number(value: object, *, positive: bool = False) -> None:
    require(
        type(value) in (int, float)
        and math.isfinite(value)  # type: ignore[arg-type]
        and (value > 0 if positive else value >= 0),  # type: ignore[operator]
        "INVALID_NUMERIC_LIMIT",
    )


@dataclass(frozen=True)
class Limits:
    """No defaults: proposals from S40 never become an approval implicitly."""

    max_calls: int
    session_seconds: float
    attempt_seconds: float
    shutdown_reserve_seconds: float
    budget_usd: float
    margin_usd: float
    max_total_tokens: int
    deadline_utc: str
    continue_invalid: bool

    def __post_init__(self) -> None:
        for value in (
            self.session_seconds,
            self.attempt_seconds,
            self.shutdown_reserve_seconds,
            self.budget_usd,
            self.max_total_tokens,
        ):
            number(value, positive=True)
        number(self.margin_usd)
        require(type(self.max_calls) is int and 1 <= self.max_calls <= 3, "CALL_LIMIT")
        require(type(self.max_total_tokens) is int, "TOKEN_LIMIT")
        require(type(self.continue_invalid) is bool, "INVALID_FAILURE_POLICY")
        require(
            self.attempt_seconds + self.shutdown_reserve_seconds < self.session_seconds
            and self.margin_usd < self.budget_usd,
            "INCOMPATIBLE_LIMITS",
        )
        instant_from_json(self.deadline_utc)


@dataclass(frozen=True)
class Approval:
    """Declaration supplied by a responsible operator, not an identity signature."""

    reference: str
    approved_by: str
    plan_sha256: str
    mode: str
    purpose: str
    expires_at: str
    revoked: bool

    def validate(self, plan_hash: str, mode: str, now: datetime) -> None:
        digest(self.plan_sha256)
        require(
            isinstance(self.reference, str)
            and bool(self.reference.strip())
            and isinstance(self.approved_by, str)
            and bool(self.approved_by.strip())
            and self.plan_sha256 == plan_hash
            and self.mode == mode
            and self.purpose == PURPOSE
            and self.revoked is False
            and now < instant_from_json(self.expires_at),
            "AUTHORIZATION_MISSING_INVALID_OR_REVOKED",
        )


@dataclass(frozen=True)
class Observation:
    """Supplied control-port evidence; SIMULATED observations are never guest facts."""

    mode: str
    environment: str
    model_sha256: str
    runtime_commit: str
    binary_sha256: str
    configuration_sha256: str
    context_tokens: int
    prompt_tokens: tuple[int, ...]
    session_cost_bound_usd: float
    safe: bool
    watchdog_armed: bool
    evidence_reference: str

    def validate(self, mode: str, count: int, limits: Limits) -> None:
        number(self.session_cost_bound_usd)
        require(
            self.mode == mode
            and self.environment == ENVIRONMENT
            and self.model_sha256 == MODEL_SHA256
            and self.runtime_commit == RUNTIME_COMMIT
            and self.binary_sha256 == BINARY_SHA256
            and self.configuration_sha256 == configuration_id(Settings())
            and type(self.context_tokens) is int
            and self.context_tokens == 32768
            and self.safe is True
            and self.watchdog_armed is True
            and isinstance(self.evidence_reference, str)
            and bool(self.evidence_reference.strip()),
            "PREFLIGHT_IDENTITY_OR_SECURITY_MISMATCH",
        )
        require(
            len(self.prompt_tokens) == count
            and all(type(n) is int and 0 < n <= 32768 - 1024 for n in self.prompt_tokens)
            and sum(self.prompt_tokens) + count * 1024 <= limits.max_total_tokens,
            "TOKEN_LIMIT",
        )
        require(
            self.session_cost_bound_usd + limits.margin_usd <= limits.budget_usd,
            "BUDGET_LIMIT",
        )


class SessionControl(Protocol):
    """Trusted host boundary; implementations must bound all calls and own watchdog.

    preflight: local/admin check before boot, no generation or start.
    open: arm independent shutdown BEFORE any authorized start/tunnel.
    observe: verify effective identity, token fit, resource thresholds and cost bound.
    close: cancel server work, close owned tunnel, stop, confirm TERMINATED.
    No GCP implementation is shipped in this offline increment.
    """

    mode: str

    def preflight(self) -> Observation: ...
    def open(self, stop_deadline_utc: str) -> None: ...
    def observe(self) -> Observation: ...
    def close(self, deadline_utc: str) -> str: ...

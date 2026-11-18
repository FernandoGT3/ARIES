"""Perfil agendado ``d4-schedule-profile-v1``.

Na versão inicial o perfil só aceita a configuração D4 em ``REPLAY`` da fixture autoral,
com hash e direitos conferidos, um ciclo por disparo e sem intervalo. ``LIVE_COLLECT`` é
recusado no caminho agendado.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from d4_monitoring.cycle import load_config
from s39_p.storage import private

from aries.contracts import ContractError
from aries.extraction.workflow import file_hash
from aries.preprocessing.contracts import fingerprint

from . import AUTHORED_FIXTURE, AUTHORED_FIXTURE_SHA256, PROFILE_SCHEMA
from .slots import Calendar

FIELDS = {"schema", "timezone", "time", "state_dir", "runs_dir", "d4"}


@dataclass(frozen=True)
class Profile:
    calendar: Calendar
    state_dir: Path
    runs_dir: Path
    d4: dict[str, Any]
    sha256: str


def load_profile(value: Mapping[str, Any]) -> Profile:
    if not isinstance(value, Mapping) or set(value) != FIELDS:
        raise ContractError("D4S_PROFILE_FIELDS")
    if value["schema"] != PROFILE_SCHEMA:
        raise ContractError("D4S_PROFILE_SCHEMA")
    calendar = Calendar.parse(value["timezone"], value["time"])
    for name in ("state_dir", "runs_dir"):
        if not isinstance(value[name], str) or not value[name]:
            raise ContractError("D4S_PROFILE_PATH")
    state_dir, runs_dir = private(Path(value["state_dir"])), private(Path(value["runs_dir"]))
    if state_dir.is_relative_to(runs_dir) or runs_dir.is_relative_to(state_dir):
        raise ContractError("D4S_PROFILE_PATHS_OVERLAP")
    d4 = value["d4"]
    if not isinstance(d4, Mapping):
        raise ContractError("D4S_PROFILE_D4")
    if d4.get("mode") != "REPLAY":
        raise ContractError("D4S_LIVE_COLLECT_FORBIDDEN")
    config = load_config(d4)
    if config["max_cycles"] != 1 or config["interval_seconds"] != 0:
        raise ContractError("D4S_ONE_CYCLE_PER_TRIGGER")
    if len(config["sources"]) != 1:
        raise ContractError("D4S_AUTHORED_FIXTURE_ONLY")
    source = config["sources"][0]
    if source["replay"] != AUTHORED_FIXTURE or source["replay_sha256"] != AUTHORED_FIXTURE_SHA256:
        raise ContractError("D4S_AUTHORED_FIXTURE_ONLY")
    fixture = Path(AUTHORED_FIXTURE)
    if (
        fixture.is_symlink()
        or not fixture.is_file()
        or file_hash(fixture) != AUTHORED_FIXTURE_SHA256
    ):
        raise ContractError("D4S_AUTHORED_FIXTURE_CHANGED")
    if source["source_id"] not in config["rights"]["approved_sources"]:
        raise ContractError("D4S_RIGHTS_NOT_APPROVED")
    normalized = {**{k: value[k] for k in FIELDS if k != "d4"}, "d4": config}
    return Profile(calendar, state_dir, runs_dir, config, fingerprint(normalized))

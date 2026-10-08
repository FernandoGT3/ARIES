"""Probes artificiais prospectivos exclusivos; nenhum método de inferência livre."""

import fcntl
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from aries.candidate_provisioning.local import file_digest
from aries.historical_cli import software_snapshot
from aries.initial_model.control import digest, require, write
from aries.initial_model.harmony import PROBE_INPUT, PROBE_SCHEMA, PROBE_TASK, render
from aries.initial_model.profile import artifact_identity
from aries.local_readiness.artifact import verify_model, verify_runtime
from aries.local_readiness.profiles import memory_budget, profile
from aries.local_readiness.transport import run


def budget_now() -> dict[str, int]:
    values = {
        k: int(v.split()[0]) * 1024
        for k, v in (line.split(":", 1) for line in Path("/proc/meminfo").read_text().splitlines())
    }
    return memory_budget(values["MemAvailable"], values["MemTotal"])


def probe(
    folder: Path, model: Path, runtime: Path, profile_id: str, *, confirm: bool
) -> dict[str, Any]:
    require(confirm is True, "S30_ARTIFICIAL_OPTIN_REQUIRED")
    # Single host-wide project lock across all profiles; crash releases flock automatically.
    lock = Path("data/s30-local-v1/execution.lock")
    with os.fdopen(os.open(lock, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600), "r+") as stream:
        fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        require(not folder.exists(), "S30_APPEND_ONLY_ATTEMPT")
        artifact = verify_model(model, artifact_identity())
        # Evict only this artifact's clean cache pages before the bounded process charges them.
        with model.open("rb") as model_stream:
            os.posix_fadvise(model_stream.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
        runtime_hash = verify_runtime(runtime)
        config = profile(profile_id)
        budget = budget_now()
        prompt = render(PROBE_TASK, PROBE_INPUT, PROBE_SCHEMA)
        folder.mkdir(mode=0o700)
        descriptor = {
            "schema_version": "s30-protected-executor-v3",
            "model_selection": "RESOLVED",
            "selected_model": "gpt-oss-20b",
            "artifact_identity": artifact_identity(),
            "runtime_sha256": runtime_hash,
            "host_inventory_sha256": file_digest(Path("data/s30-local-v1/host.json")),
            "configuration": config,
            "budget": budget,
            "real_pass_authorized": False,
            "policy": "ARTIFICIAL_ONLY_NETWORK_AND_FILESYSTEM_ISOLATED",
        }
        plan: dict[str, Any] = {
            "descriptor": descriptor,
            "descriptor_sha256": digest(descriptor),
            "schema_version": "s30-artificial-attempt-plan-v1",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "artifact": artifact,
            "artifact_identity": artifact_identity(),
            "runtime_sha256": runtime_hash,
            "configuration": config,
            "budget": budget,
            "prompt_sha256": digest(prompt),
            "software": software_snapshot(),
            "s21_access": False,
            "real_pass_authorized": False,
            "retry_count": 0,
        }
        snapshot_software(folder, plan["software"])
        write(folder / "plan.json", plan)
        result = run(runtime, model, prompt, config, budget)
        report = {
            "schema_version": "s30-artificial-attempt-result-v1",
            "plan_sha256": digest(plan),
            "finished_at": datetime.now(timezone.utc).isoformat(),
            **result,
        }
        write(folder / "result.json", report)
        return report


def snapshot_software(folder: Path, software: dict[str, Any]) -> None:
    snapshot = folder / "software-snapshot"
    snapshot.mkdir(mode=0o700)
    for name, expected in software["files"].items():
        require(file_digest(Path(name)) == expected, "S30_SOFTWARE_RACE")
        target = snapshot / name
        parent = snapshot
        for part in Path(name).parts[:-1]:
            parent = parent / part
            parent.mkdir(mode=0o700, exist_ok=True)
        with os.fdopen(
            os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb"
        ) as output:
            output.write(Path(name).read_bytes())

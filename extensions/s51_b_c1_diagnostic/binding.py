"""Software binding and versioned entrypoint of the F diagnostic sessions."""

from __future__ import annotations

import sys
from pathlib import Path

from s39_p import storage
from s41_p.contracts import require
from s51_b_c1.runner import runner_implementation

from aries.extraction.workflow import file_hash
from aries.preprocessing.contracts import fingerprint

VERSIONED_LIVE_ENTRYPOINT = "s51_b_c1_diagnostic.driver"
# The reused lifecycle (S41/S42/S43), the C1 session code (imported, unchanged) and F.
PACKAGES = ("s41_p", "s42_p", "s43_p", "s51_b_c1_operational", "s51_b_c1_diagnostic")


def require_versioned_live_entrypoint(name: str | None = None) -> None:
    """Same S49 lesson: spawned S49 workers re-import `__main__` from disk."""
    if name is None:
        spec = getattr(sys.modules.get("__main__"), "__spec__", None)
        name = getattr(spec, "name", None)
    require(name == VERSIONED_LIVE_ENTRYPOINT, "VERSIONED_ENTRYPOINT_REQUIRED")


def producer_sha256() -> str:
    """The C1-v2 producer fingerprint every F request must have been sealed under."""
    return fingerprint(runner_implementation())


def implementation() -> dict[str, str]:
    """Rechecked at every gate, as in the C1 driver."""
    root = Path(__file__).resolve().parents[2]
    result = storage.software()
    result.update(runner_implementation())
    for package in PACKAGES:
        for path in sorted((root / "extensions" / package).glob("*.py")):
            result[str(path.relative_to(root))] = file_hash(path)
    return result

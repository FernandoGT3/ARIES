"""Frozen pre-registration, producer identities and software binding of the C1-v3."""

from __future__ import annotations

import hashlib
from pathlib import Path

from s39_p import storage
from s41_p.contracts import require
from s51_b_c1.runner import runner_implementation

from aries.extraction.workflow import file_hash
from aries.preprocessing.contracts import fingerprint

ROOT = Path(__file__).resolve().parents[2]
# E1 frozen at 2026-11-14T00:21Z (commit e160fbb); the hash lives outside the file.
E1_PATH = "docs/s51-c1v3-preregistration-e1-v1.md"
E1_SHA256 = "dcd3087d2a3bd0852deac481b288f52e29006d55d96235e39ee5fd6ff80e6254"
C1V2_PRODUCER_SHA256 = "3e823d85036a8c199b3afce16710efe7ce8a5f7dc6b452dbbe60a5c4b75cabfb"

# One producer identity for every validation variant (E1 section 8): the variant is
# never written into a result, only into the audit record.
A06_METHOD = "s51-c1v3-llm-selection"
A06_VERSION = "s51-c1v3-a06-v1"
A08_METHOD = "s51-c1v3-llm-evidence-summary"
A08_VERSION = "s51-c1v3-a08-v1"
PACKAGES = (
    "s41_p",
    "s42_p",
    "s43_p",
    "s51_b_c1_operational",
    "s51_b_c1_diagnostic",
    "s51_b_c1v3",
)


def verify_preregistration(path: Path | None = None) -> str:
    """The C1-v3 runs only under the frozen E1 bytes."""
    target = path if path is not None else ROOT / E1_PATH
    digest = hashlib.sha256(Path(target).read_bytes()).hexdigest()
    require(digest == E1_SHA256, "C1V3_PREREGISTRATION_CHANGED")
    return digest


def verify_c1v2_producer() -> str:
    digest = fingerprint(runner_implementation())
    require(digest == C1V2_PRODUCER_SHA256, "C1V2_PRODUCER_CHANGED")
    return digest


def implementation() -> dict[str, str]:
    """Software binding: base, the unchanged C1-v2 producer, reused lifecycle and C1-v3."""
    result = storage.software()
    result.update(runner_implementation())
    for package in PACKAGES:
        for path in sorted((ROOT / "extensions" / package).glob("*.py")):
            result[str(path.relative_to(ROOT))] = file_hash(path)
    result[E1_PATH] = file_hash(ROOT / E1_PATH)
    return result

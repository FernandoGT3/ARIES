"""C1-v3 continuation selection: never-claimed items of partially claimed groups (offline)."""

from __future__ import annotations

import multiprocessing
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _path in ("extensions", "experimental"):
    if str(ROOT / _path) not in sys.path:
        sys.path.insert(0, str(ROOT / _path))

from s51_b_c1_diagnostic.registry import Registry  # noqa: E402
from s51_b_c1v3 import scope as c1v3_scope  # noqa: E402
from s51_b_c1v3.session import pending_selection  # noqa: E402

from aries.contracts import ContractError  # noqa: E402

NOW = datetime(2026, 11, 15, 12, tzinfo=timezone.utc)
KEYS = ["r20", "r21", "r22", "r23"]
GROUPS = [["r20", "r21", "r22"], ["r23"]]


def _decision(root: Path) -> dict[str, Any]:
    return {
        "registry_directory": str(root / "data" / "registry"),
        "items": [
            {
                "key": k,
                "request_sha256": "0" * 64,
                "prompt_tokens": 2000,
                "output_reserve_tokens": 1024,
            }
            for k in KEYS
        ],
        "groups": GROUPS,
        "max_total_tokens": len(KEYS) * 3024,
    }


@pytest.fixture
def registry(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "data").mkdir()
    return Registry(_decision(tmp_path))


def _claim(registry: Registry, key: str) -> None:
    registry.claim(
        key, session_id="S", request_sha256="0" * 64, prompt_tokens=2000, output_reserve_tokens=1024
    )


def test_a_fully_pending_group_is_selected_whole(registry):
    assert pending_selection(registry, GROUPS) == (0, ["r20", "r21", "r22"])


def test_a_partially_claimed_group_continues_with_its_never_claimed_items_only(registry):
    _claim(registry, "r20")
    _claim(registry, "r21")
    assert pending_selection(registry, GROUPS) == (0, ["r22"])  # the r22 case
    _claim(registry, "r22")
    assert pending_selection(registry, GROUPS) == (1, ["r23"])  # a consumed group is skipped


def test_fully_consumed_groups_are_never_reopened(registry):
    for key in KEYS:
        _claim(registry, key)
    assert pending_selection(registry, GROUPS) is None


def test_claimed_items_are_never_selected_or_claimed_again(registry):
    _claim(registry, "r20")
    _claim(registry, "r21")
    for key in ("r20", "r21"):
        with pytest.raises(ContractError, match="F_ITEM_ALREADY_CLAIMED"):
            _claim(registry, key)
    selected = pending_selection(registry, GROUPS)
    assert selected is not None and not set(selected[1]) & {"r20", "r21"}


def test_interruption_before_and_after_the_claim(tmp_path, registry):
    ledger = c1v3_scope.ScopeLedger(
        {
            "ledger_directory": str(tmp_path / "data" / "ledger"),
            "limits": c1v3_scope.LIMITS,
            "authorized_phases": ["A06"],
            "authorized_slots": 36,
        }
    )
    # Interrupted after the scope charge, before the claim: still selected, never sent,
    # because the second charge is refused before any claim or transport.
    ledger.charge(
        "A06",
        "r22",
        request_sha256="0" * 64,
        prompt_tokens=2000,
        output_reserve_tokens=1024,
        session_id="S",
        at=NOW,
    )
    _claim(registry, "r20")
    _claim(registry, "r21")
    assert pending_selection(registry, GROUPS) == (0, ["r22"])
    with pytest.raises(ContractError, match="C1V3_SCOPE_ITEM_ALREADY_CHARGED"):
        ledger.charge(
            "A06",
            "r22",
            request_sha256="0" * 64,
            prompt_tokens=2000,
            output_reserve_tokens=1024,
            session_id="S2",
            at=NOW,
        )
    # Interrupted after the claim (no transport): consumed, never selected again.
    _claim(registry, "r22")
    assert pending_selection(registry, GROUPS) == (1, ["r23"])
    assert ledger.usage()["calls"] == 1


def _race(root: str, queue: Any) -> None:
    import os

    os.chdir(root)
    try:
        _claim(Registry(_decision(Path(root))), "r22")
        queue.put("OK")
    except ContractError as error:
        queue.put(str(error))


def test_concurrent_continuations_claim_the_remaining_item_once(tmp_path, registry):
    _claim(registry, "r20")
    _claim(registry, "r21")
    context = multiprocessing.get_context("spawn")
    queue = context.Queue()
    workers = [context.Process(target=_race, args=(str(tmp_path), queue)) for _ in range(4)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(30)
    results = sorted(queue.get(timeout=5) for _ in workers)
    assert results.count("OK") == 1 and results.count("F_ITEM_ALREADY_CLAIMED") == 3
    assert pending_selection(registry, GROUPS) == (1, ["r23"])

"""Admission boundaries, ownership and shutdown using real S41/S42/S49 code."""

import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path
from threading import Barrier, Event
from unittest.mock import Mock, patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))

from s39_p import storage
from s41_p.verification import logical
from s49 import operational
from test_s49 import (
    GraphWorkload,
    inspect,
    session_fixture,
    supervised_run,
)
from test_s49 import (
    env as env,
)
from test_s49 import (
    operational_env as operational_env,
)

from aries.contracts import ContractError
from aries.preprocessing.contracts import fingerprint


@pytest.mark.parametrize("offset", [-1, 0, 1, 1711, 2310, 2401])
def test_actual_window_boundaries_before_side_effects(operational_env, offset):
    root, dossier, cloud, shutdown, start = operational_env
    _, control = operational.preflight(root, fingerprint(dossier), cloud=cloud)
    now = start + timedelta(seconds=offset)
    with patch("s49.operational.utc", return_value=now):
        if offset in (0, 1):
            control.execution_window_gate()
        else:
            with pytest.raises(ContractError):
                control.execution_window_gate()
    assert not cloud.actions
    assert not Path(dossier["audit_directory"]).exists()
    assert not Path(dossier["output_directory"]).exists()
    assert not list(root.glob("used-*"))


def test_v8_earlier_stop_precedes_start_gate(operational_env):
    """Reproduce the first historical rejection without executing old sessions."""
    root, dossier, cloud, shutdown, start = operational_env
    _, control = operational.preflight(root, fingerprint(dossier), cloud=cloud)
    control.lease = {}
    control.guard_alive = Mock()
    control.start_gate = Mock(side_effect=AssertionError("MUST_NOT_BE_REACHED"))
    earlier = start - timedelta(seconds=23)
    s41_stop = earlier + timedelta(seconds=2310 - 300)
    with pytest.raises(ContractError, match="DEADLINE_MISMATCH"):
        control.open(s41_stop.isoformat())
    control.start_gate.assert_not_called()
    assert not cloud.actions and not control.claimed


@pytest.mark.parametrize("failure", ["prestart", "uncertain_start", "invalid_close"])
def test_supervisor_ownership_determines_shutdown(env, failure):
    root, auth, sha, enc, output, control = session_fixture(env)
    if failure != "invalid_close":
        control.open = Mock(side_effect=ContractError("SESSION_START_NOT_YET_AUTHORIZED"))
    control.close = Mock(
        return_value="UNCONFIRMED" if failure == "uncertain_start" else "NOT_OPENED"
    )
    result = supervised_run(
        root,
        output,
        expected_plan_sha256=sha,
        authorization=auth,
        control=control,
        workload=GraphWorkload(enc, auth),
    )
    if failure == "prestart":
        assert (result["status"], result["shutdown"], result["calls"]) == (
            "ABORTED",
            "NOT_OPENED",
            0,
        )
        assert result["reason"] == "SESSION_START_NOT_YET_AUTHORIZED"
    else:
        assert result["status"] == "SHUTDOWN_UNCONFIRMED"
        assert result["shutdown"] == "UNCONFIRMED"
    inspect(output)


def test_resealed_not_opened_cannot_hide_generation(env):
    root, auth, sha, enc, output, control = session_fixture(env)
    result = supervised_run(
        root,
        output,
        expected_plan_sha256=sha,
        authorization=auth,
        control=control,
        workload=GraphWorkload(enc, auth),
    )
    assert result["calls"] == 3
    receipt = storage.unseal(output / "receipt.json")
    receipt.update(status="ABORTED", reason="SESSION_FAILED", shutdown="NOT_OPENED")
    receipt["logical_sha256"] = logical(receipt, [storage.unseal(output / "graph-reference.json")])
    (output / "receipt.json").write_text(json.dumps(storage.seal(receipt)))
    with pytest.raises(ContractError, match="SESSION_NOT_OPENED_MISMATCH"):
        inspect(output)


def test_unclaimed_control_releases_only_owned_watchdog(operational_env):
    root, dossier, cloud, shutdown, start = operational_env
    _, control = operational.preflight(root, fingerprint(dossier), cloud=cloud)
    child = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(60)"], start_new_session=True
    )
    try:
        control.watchdog = child
        assert control.close(dossier["hard_success_deadline_utc"]) == "NOT_OPENED"
        assert child.poll() is not None
        assert not cloud.actions and not control.claimed
    finally:
        if child.poll() is None:
            child.terminate()
            child.wait(timeout=5)


def test_clock_rechecked_before_claim_cleans_preflight(env):
    root, auth, sha, enc, output, control = session_fixture(env)
    gate = Mock(side_effect=[None, ContractError("SESSION_START_NOT_YET_AUTHORIZED")])
    with pytest.raises(ContractError, match="SESSION_START_NOT_YET_AUTHORIZED"):
        supervised_run(
            root,
            output,
            expected_plan_sha256=sha,
            authorization=auth,
            control=control,
            workload=GraphWorkload(enc, auth),
            before_claim=gate,
        )
    assert gate.call_count == 2 and control.closed and not control.opened
    assert not output.exists() and not list(root.glob("used-*"))


def test_cancel_after_claim_before_open_releases_preflight(env):
    root, auth, sha, enc, output, control = session_fixture(env)
    cancel = Event()
    checks = []

    def gate():
        checks.append(True)
        if len(checks) == 2:
            cancel.set()

    control.close = Mock(return_value="NOT_OPENED")
    result = supervised_run(
        root,
        output,
        expected_plan_sha256=sha,
        authorization=auth,
        control=control,
        workload=GraphWorkload(enc, auth),
        before_claim=gate,
        cancel=cancel,
    )
    assert not control.opened
    control.close.assert_called_once()
    assert (result["status"], result["reason"], result["shutdown"]) == (
        "ABORTED",
        "CANCELLED",
        "NOT_OPENED",
    )
    assert inspect(output)["calls"] == 0


def test_concurrent_entrypoints_single_scheduling_owner(operational_env):
    root, dossier, cloud, shutdown, start = operational_env
    rendezvous = Barrier(2)
    controls = []

    def preflight(*args):
        control = Mock()
        control.cloud = Mock()
        control.config.plan_sha256 = dossier["graph_plan_sha256"]
        control.cloud.commands.run.side_effect = ContractError("UNCERTAIN_SCHEDULING")
        controls.append(control)
        rendezvous.wait(timeout=10)
        return dossier, control

    with (
        patch.object(operational, "require_versioned_live_entrypoint"),
        patch.object(operational, "preflight", side_effect=preflight),
        patch.object(operational, "AdministrativeShutdownGuard") as guard,
    ):
        guard.return_value.verify_configured.side_effect = ContractError("READBACK_FAILED")

        def invoke():
            try:
                operational.execute(root, fingerprint(dossier), enable_live=True)
            except (ContractError, FileExistsError):
                return "REJECTED"
            raise AssertionError("NO_RETRY_EXPECTED")

        with ThreadPoolExecutor(max_workers=2) as pool:
            assert list(pool.map(lambda _: invoke(), range(2))) == ["REJECTED", "REJECTED"]
    assert sum(c.cloud.commands.run.call_count for c in controls) == 1
    assert (root / "execution-intent.json").is_file()
    assert not Path(dossier["output_directory"]).exists()


@pytest.mark.parametrize(
    "offset,start_failure", [(-1, False), (0, False), (1, False), (2401, False), (0, True)]
)
def test_concrete_module_supervisor_spawn_temporal_boundary(
    operational_env, env, tmp_path, offset, start_failure
):
    root, dossier, cloud, shutdown, start = operational_env
    dossier["embedding_model_directory"] = "TEST_ONLY"
    # The fixture alone may replace its own not-yet-used synthetic dossier.
    (root / "dossier.json").unlink()
    storage.save(root / "dossier.json", dossier)
    session_authorization = storage.unseal(root / "session-b-authorization.json")
    session_authorization["dossier_sha256"] = fingerprint(dossier)
    (root / "session-b-authorization.json").unlink()
    storage.save(root / "session-b-authorization.json", session_authorization)
    storage.save(root / "test-admin.json", cloud.value)
    bootstrap = tmp_path / "bootstrap"
    bootstrap.mkdir()
    (bootstrap / "sitecustomize.py").write_text(
        "from s49_driver_boundary import install\ninstall()\n"
    )
    project = Path(__file__).resolve().parents[1]
    environment = {
        **os.environ,
        "PYTHONPATH": os.pathsep.join(
            [
                str(bootstrap),
                *[str(project / p) for p in ("src", "extensions", "experimental", "tests")],
            ]
        ),
        "ARIES_DRIVER_TEST_ROOT": str(root),
        "ARIES_DRIVER_CONCRETE": "1",
        "ARIES_DRIVER_START_FAILURE": "1" if start_failure else "0",
        "ARIES_DRIVER_TEST_AT": (start + timedelta(seconds=offset)).isoformat(),
    }
    command = [
        sys.executable,
        "-m",
        "s49.operational_driver",
        str(root),
        fingerprint(dossier),
        "--execute-live",
    ]
    result = subprocess.run(command, env=environment, capture_output=True, text=True, timeout=60)
    events = root / "events.jsonl"
    if offset in (-1, 2401):
        assert result.returncode != 0
        if offset == -1:
            assert "SESSION_START_NOT_YET_AUTHORIZED" in result.stderr
        assert not events.exists(), result.stderr
        assert not list(root.glob("used-*"))
        assert not (root / "execution-intent.json").exists()
        assert not Path(dossier["output_directory"]).exists()
        assert not Path(dossier["audit_directory"]).exists()
    elif start_failure:
        assert result.returncode == 0, result.stderr
        summary = json.loads(result.stdout)
        assert (summary["status"], summary["calls"], summary["shutdown"]) == (
            "ABORTED",
            0,
            "TERMINATED",
        )
        log = [json.loads(line)["kind"] for line in events.read_text().splitlines()]
        assert log.count("start") == log.count("stop") == 1
        assert "open" not in log and "transport" not in log
        assert (Path(dossier["audit_directory"]) / "start-intent.json").is_file()
        assert inspect(Path(dossier["output_directory"]))["shutdown"] == "TERMINATED"
    else:
        assert result.returncode == 0, result.stderr
        summary = json.loads(result.stdout)
        assert summary["status"] == "COMPLETE", summary
        assert summary["calls"] == 3 and summary["shutdown"] == "TERMINATED"
        log = [json.loads(line) for line in events.read_text().splitlines()]
        assert [e["kind"] for e in log].count("start") == 1
        assert [e["kind"] for e in log].count("stop") == 1
        requests = [e for e in log if e["kind"] == "transport"]
        assert len({e["pid"] for e in requests}) == 3
        assert inspect(Path(dossier["output_directory"]))["status"] == "COMPLETE"
        repeated = subprocess.run(
            command, env=environment, capture_output=True, text=True, timeout=30
        )
        assert repeated.returncode != 0
        assert events.read_text().splitlines() == [json.dumps(e) for e in log]

"""TEST ONLY external I/O and clock for the concrete S49 module subprocess."""

import os
from copy import deepcopy
from datetime import datetime
from unittest.mock import Mock, patch

from s39_p import storage
from s43_p.safety import guest_timer_expectation
from test_s42_p import FakeCloud, FakeControl


def install_concrete(root, record, concrete_preflight):
    now = datetime.fromisoformat(os.environ["ARIES_DRIVER_TEST_AT"])

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return now if tz else now.replace(tzinfo=None)

    class Cloud(FakeCloud):
        provenance = "GCP_ADMINISTRATIVE"

        def __init__(self):
            super().__init__()
            self.value = storage.unseal(root / "test-admin.json")
            self.commands = Mock()
            self.commands.run.side_effect = self.schedule

        def operations(self, timeout):
            return []

        def schedule(self, command, timeout):
            assert "set-scheduling" in command
            plan = storage.unseal(root / "shutdown-plan.json")
            self.value["scheduling"].update(
                terminationTime=plan["termination_time_utc"], instanceTerminationAction="STOP"
            )
            record("scheduling")
            return {}

        def change(self, action, timeout):
            record(action)
            result = super().change(action, timeout)
            if action == "start" and os.environ.get("ARIES_DRIVER_START_FAILURE") == "1":
                raise TimeoutError("TEST_ONLY_UNCERTAIN_START")
            self.value["resourceStatus"] = {
                "scheduling": {"terminationTimestamp": self.value["scheduling"]["terminationTime"]}
            }
            return result

    def arm(self):
        self.validate_watchdog_lease_for_arm()
        storage.save(self.audit / "lease.json", self.lease)
        self.watchdog = Mock()
        self.watchdog.poll.return_value = None
        record("arm")

    def tunnel(self, deadline):
        record("open")
        self.tunnel = Mock()
        self.tunnel.poll.return_value = None

    def probe(self, full):
        result = FakeControl.probe(self, full)
        timer = guest_timer_expectation()
        result.update(
            guest_timer_contract_version=timer.contract_version,
            guest_timer_on_boot_seconds=timer.on_boot_seconds,
            guest_timer_sha256=timer.timer_sha256,
            guest_service_sha256=timer.service_sha256,
            guest_timer_deadline_monotonic_usec=3300000000,
        )
        return deepcopy(result)

    # The guard, concrete preflight, open/close and supervisor remain real.
    from s43_p.safety import AdministrativeShutdownGuard

    for target, replacement in (
        ("s49.operational.preflight", concrete_preflight),
        ("s49.operational.AdministrativeShutdownGuard", AdministrativeShutdownGuard),
        ("s49.operational.GCloud", Cloud),
        ("s49.operational.utc", lambda: now),
        ("s43_p.rehearsal.utc", lambda: now),
        ("s42_p.control.utc", lambda: now),
        ("s42_p.cloud.utc", lambda: now),
        ("s41_p.workflow.datetime", Clock),
        ("s42_p.control.GcpSessionControl.arm", arm),
        ("s42_p.control.GcpSessionControl.open_tunnel", tunnel),
        ("s49.operational.GraphSessionControl.probe", probe),
        ("s49.operational.GraphSessionControl.health", lambda *args: None),
        ("s42_p.control.close_tunnel", lambda *args: record("close-tunnel")),
        ("s42_p.control.terminate", lambda *args: record("stop-watchdog")),
    ):
        patch(target, replacement).start()

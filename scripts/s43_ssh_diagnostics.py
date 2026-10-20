"""Prospective SSH stderr markers; no raw stderr persistence or cloud action on import.

Used only by an explicitly approved private diagnostic driver. S42 is unchanged.
Markers describe messages observed, not proof of a remote root cause.
"""

import subprocess
import time
from threading import Thread
from typing import Any, BinaryIO

from s42_p.cloud import Commands

MARKERS = {
    b"connection timed out": "CONNECTION_TIMEOUT",
    b"connection timeout": "CONNECTION_TIMEOUT",
    b"timed out during banner exchange": "BANNER_TIMEOUT",
    b"connection refused": "CONNECTION_REFUSED",
    b"permission denied": "ACCESS_DENIED",
    b"host key verification failed": "HOST_KEY_REJECTED",
    b"remote host identification has changed": "HOST_KEY_CHANGED",
    b"address already in use": "LOCAL_PORT_IN_USE",
    b"could not request local forwarding": "FORWARDING_FAILED",
    b"failed to connect to backend": "IAP_BACKEND_FAILED",
    b"not authorized": "AUTHORIZATION_REJECTED",
    b"authenticated to ": "SSH_AUTHENTICATED",
    b"local forwarding listening on ": "LOCAL_FORWARDING_LISTENING",
    b"connection established": "CONNECTION_ESTABLISHED",
    b"remote protocol version": "REMOTE_BANNER_OBSERVED",
}


class StderrMarkers:
    """Drain bounded chunks, retain only fixed codes and aggregate telemetry."""

    def __init__(self) -> None:
        self.codes: set[str] = set()
        self.byte_count = 0
        self.eof = False
        self.read_error = False

    def drain(self, stream: BinaryIO) -> None:
        tail = b""
        try:
            while chunk := stream.read(4096):
                self.byte_count += len(chunk)
                sample = tail + chunk.lower()
                self.codes.update(code for marker, code in MARKERS.items() if marker in sample)
                tail = sample[-128:]
            self.eof = True
        except OSError:
            self.read_error = True
        finally:
            stream.close()


class DiagnosticCommands(Commands):
    """Same command boundary, one tunnel, verbosity only; no timeout or retry changes."""

    def __init__(self) -> None:
        self.process: subprocess.Popen[bytes] | None = None
        self.reader: Thread | None = None
        self.markers = StderrMarkers()
        self.started: float | None = None

    def tunnel(self, args: list[str]) -> subprocess.Popen[bytes]:
        if self.process is not None:
            raise ValueError("DIAGNOSTIC_TUNNEL_ALREADY_ATTEMPTED")
        # Insert before the SSH passthrough separator; never reinterpret remote args.
        command = list(args)
        command.insert(command.index("--"), "--ssh-flag=-vv")
        self.started = time.monotonic()
        self.process = subprocess.Popen(
            command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            start_new_session=True,
        )
        assert self.process.stderr is not None
        self.reader = Thread(target=self.markers.drain, args=(self.process.stderr,), daemon=True)
        self.reader.start()
        return self.process

    def report(self) -> dict[str, Any]:
        """Call after existing S42 cleanup. Does not terminate or retry anything."""
        if self.reader is not None:
            self.reader.join(timeout=2)
        return {
            "schema": "s43-ssh-markers-v1",
            "returncode": self.process.poll() if self.process else None,
            "elapsed_to_report_seconds": time.monotonic() - self.started
            if self.started is not None
            else None,
            "markers": sorted(self.markers.codes),
            "stderr_bytes": self.markers.byte_count,
            "stderr_eof": self.markers.eof,
            "stderr_read_error": self.markers.read_error,
            "reader_finished": self.reader is None or not self.reader.is_alive(),
            "raw_stderr_persisted": False,
        }

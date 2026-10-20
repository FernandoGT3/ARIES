"""Offline diagnostic capture; no gcloud, sockets, keys or guest access."""

import io
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extensions"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimental"))

import s43_ssh_diagnostics as diagnostics


@pytest.mark.parametrize("text,code", diagnostics.MARKERS.items())
def test_known_markers_only(text, code):
    capture = diagnostics.StderrMarkers()
    capture.drain(io.BytesIO(b"secret=DO_NOT_RECORD token=PRIVATE\n" + text.upper()))
    assert code in capture.codes
    assert all(value in diagnostics.MARKERS.values() for value in capture.codes)
    assert capture.eof and not capture.read_error
    assert "PRIVATE" not in repr(vars(capture))


def test_split_marker_and_large_unknown_output():
    capture = diagnostics.StderrMarkers()
    data = b"x" * 4090 + b"Connection timed out" + b"y" * 1_000_000
    capture.drain(io.BytesIO(data))
    assert capture.codes == {"CONNECTION_TIMEOUT"}
    assert capture.byte_count == len(data)
    assert set(vars(capture)) == {"codes", "byte_count", "eof", "read_error"}


def test_unknown_does_not_become_root_cause():
    capture = diagnostics.StderrMarkers()
    capture.drain(io.BytesIO(b"exit 255; sensitive arbitrary message"))
    assert not capture.codes


def test_read_failure_is_explicit():
    stream = Mock()
    stream.read.side_effect = OSError("sensitive details")
    capture = diagnostics.StderrMarkers()
    capture.drain(stream)
    assert capture.read_error and not capture.eof
    stream.close.assert_called_once()


def test_only_verbosity_changed_and_no_retry(monkeypatch):
    process = Mock()
    process.stderr = io.BytesIO(b"Connection timed out SECRET")
    process.poll.return_value = 255
    popen = Mock(return_value=process)
    monkeypatch.setattr(diagnostics.subprocess, "Popen", popen)
    args = ["gcloud", "compute", "ssh", "vm", "--ssh-flag=-oConnectTimeout=10", "--", "-N"]
    before = list(args)
    commands = diagnostics.DiagnosticCommands()
    assert commands.tunnel(args) is process
    report = commands.report()
    assert args == before
    assert popen.call_args.args[0] == before[:5] + ["--ssh-flag=-vv"] + before[5:]
    assert report["returncode"] == 255 and report["markers"] == ["CONNECTION_TIMEOUT"]
    assert report["reader_finished"] and report["stderr_eof"]
    assert not report["raw_stderr_persisted"] and "SECRET" not in str(report)
    with pytest.raises(ValueError, match="ALREADY_ATTEMPTED"):
        commands.tunnel(args)
    popen.assert_called_once()

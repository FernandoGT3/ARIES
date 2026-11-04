"""Local-only SSH key-pair and sanitized diagnostic contract tests."""

from __future__ import annotations

import io
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "extensions"))
sys.path.insert(0, str(ROOT / "experimental"))

from s42_p import cloud  # noqa: E402

from aries.contracts import ContractError  # noqa: E402


def keypair(directory: Path, name: str, *, passphrase: str = "") -> Path:
    private = directory / name
    subprocess.run(
        ["ssh-keygen", "-q", "-t", "ed25519", "-N", passphrase, "-f", str(private)],
        check=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    private.chmod(0o600)
    Path(str(private) + ".pub").chmod(0o644)
    return private


def test_complete_pair_accepts_comments_and_has_stable_public_identity(tmp_path: Path) -> None:
    private = keypair(tmp_path, "ssh-key")
    public = Path(str(private) + ".pub")
    first = cloud.validate_ssh_keypair(private)
    algorithm, material, *_ = public.read_text(encoding="ascii").split()
    public.write_text(f"{algorithm} {material} historical-v18-like-comment\n", encoding="ascii")
    assert cloud.validate_ssh_keypair(private) == first
    assert len(first) == 64


@pytest.mark.parametrize(
    ("missing", "code"),
    [("private", "SSH_KEY_REQUIRED"), ("public", "SSH_PUBLIC_KEY_REQUIRED")],
)
def test_missing_pair_member_fails_closed(tmp_path: Path, missing: str, code: str) -> None:
    private = keypair(tmp_path, "ssh-key")
    (private if missing == "private" else Path(str(private) + ".pub")).unlink()
    with pytest.raises(ContractError, match=code):
        cloud.validate_ssh_keypair(private)


def test_public_key_from_another_private_key_is_rejected(tmp_path: Path) -> None:
    private = keypair(tmp_path, "ssh-key")
    other = keypair(tmp_path, "other-key")
    Path(str(private) + ".pub").write_bytes(Path(str(other) + ".pub").read_bytes())
    with pytest.raises(ContractError, match="SSH_KEYPAIR_MISMATCH"):
        cloud.validate_ssh_keypair(private)


@pytest.mark.parametrize(
    ("member", "mode", "code"),
    [
        ("private", 0o640, "SSH_KEY_REQUIRED"),
        ("public", 0o664, "SSH_PUBLIC_KEY_REQUIRED"),
    ],
)
def test_insecure_permissions_are_rejected(
    tmp_path: Path, member: str, mode: int, code: str
) -> None:
    private = keypair(tmp_path, "ssh-key")
    target = private if member == "private" else Path(str(private) + ".pub")
    target.chmod(mode)
    with pytest.raises(ContractError, match=code):
        cloud.validate_ssh_keypair(private)


@pytest.mark.parametrize(
    ("member", "code"),
    [("private", "SSH_KEY_REQUIRED"), ("public", "SSH_PUBLIC_KEY_REQUIRED")],
)
def test_symlink_pair_member_is_rejected(tmp_path: Path, member: str, code: str) -> None:
    private = keypair(tmp_path, "ssh-key")
    target = private if member == "private" else Path(str(private) + ".pub")
    original = target.with_name(target.name + ".original")
    target.rename(original)
    target.symlink_to(original)
    with pytest.raises(ContractError, match=code):
        cloud.validate_ssh_keypair(private)


@pytest.mark.parametrize("member", ["private", "public"])
def test_invalid_or_truncated_key_is_rejected(tmp_path: Path, member: str) -> None:
    private = keypair(tmp_path, "ssh-key")
    target = private if member == "private" else Path(str(private) + ".pub")
    target.write_bytes(target.read_bytes()[:12])
    with pytest.raises(ContractError, match="SSH_KEYPAIR_MISMATCH"):
        cloud.validate_ssh_keypair(private)


def test_encrypted_private_key_cannot_prompt_and_is_rejected(tmp_path: Path) -> None:
    private = keypair(tmp_path, "ssh-key", passphrase="test-only-passphrase")
    with pytest.raises(ContractError, match="SSH_KEYPAIR_MISMATCH"):
        cloud.validate_ssh_keypair(private)


@pytest.mark.parametrize("error", [subprocess.TimeoutExpired("ssh-keygen", 5), OSError()])
def test_derivation_failure_is_sanitized(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, error: BaseException
) -> None:
    private = keypair(tmp_path, "ssh-key")
    run = Mock(side_effect=error)
    monkeypatch.setattr(cloud.subprocess, "run", run)
    with pytest.raises(ContractError, match="SSH_KEYPAIR_MISMATCH"):
        cloud.validate_ssh_keypair(private)
    assert run.call_args.kwargs["stdin"] is subprocess.DEVNULL
    assert run.call_args.kwargs["stderr"] is subprocess.DEVNULL
    assert run.call_args.kwargs["timeout"] == cloud.SSH_KEYGEN_TIMEOUT_SECONDS
    assert run.call_args.kwargs["env"]["SSH_ASKPASS_REQUIRE"] == "never"


@pytest.mark.parametrize(
    ("member", "code"),
    [("private", "SSH_KEY_REQUIRED"), ("public", "SSH_PUBLIC_KEY_REQUIRED")],
)
def test_oversized_pair_members_are_rejected_before_derivation(
    tmp_path: Path, member: str, code: str
) -> None:
    private = keypair(tmp_path, "ssh-key")
    if member == "private":
        private.write_bytes(b"x" * (cloud.SSH_PRIVATE_KEY_MAX_BYTES + 1))
    else:
        Path(str(private) + ".pub").write_bytes(b"x" * (cloud.SSH_PUBLIC_KEY_MAX_BYTES + 1))
    with pytest.raises(ContractError, match=code):
        cloud.validate_ssh_keypair(private)


class FragmentedStream(io.BytesIO):
    def read(self, size: int = -1) -> bytes:
        return super().read(7 if size < 0 else min(size, 7))


def process_with_stderr(stderr: bytes, returncode: object = 255) -> Mock:
    process = Mock()
    process.poll.return_value = returncode
    process.returncode = returncode
    setattr(process, cloud._CAPTURE_ATTRIBUTE, cloud.StderrCapture(FragmentedStream(stderr)))
    return process


def test_fragmented_wrapper_stderr_is_classified_without_raw_output() -> None:
    process = process_with_stderr(b"prefix: A public key was not found for private key: SECRET")
    assert cloud.tunnel_diagnostic(process) == ("SSH_PUBLIC_KEY_REQUIRED", False, 255)


def test_tunnel_diagnostic_preserves_only_numeric_exit_code_when_available() -> None:
    available = process_with_stderr(b"Permission denied", 255)
    unavailable = Mock()
    unavailable.poll.return_value = object()
    unavailable.returncode = object()
    assert cloud.tunnel_diagnostic(available) == ("SSH_ACCESS_DENIED", False, 255)
    assert cloud.tunnel_diagnostic(unavailable) == ("SSH_DIAGNOSTIC_UNAVAILABLE", False, None)


def test_private_material_is_not_retained_in_public_identity(tmp_path: Path) -> None:
    private = keypair(tmp_path, "ssh-key")
    private_material = private.read_bytes()
    identity = cloud.validate_ssh_keypair(private)
    assert identity.encode("ascii") not in private_material
    assert not hasattr(cloud, "SSH_PRIVATE_KEY_MATERIAL")


def test_public_key_file_replacement_during_derivation_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    private = keypair(tmp_path, "ssh-key")
    public = Path(str(private) + ".pub")
    real_run = subprocess.run

    def replace_after_derivation(
        *args: object, **kwargs: object
    ) -> subprocess.CompletedProcess[bytes]:
        result = real_run(*args, **kwargs)
        public.write_bytes(public.read_bytes() + b" changed")
        return result

    monkeypatch.setattr(cloud.subprocess, "run", replace_after_derivation)
    with pytest.raises(ContractError, match="SSH_KEYPAIR_MISMATCH"):
        cloud.validate_ssh_keypair(private)


def test_keygen_path_is_not_resolved_through_a_shell(tmp_path: Path) -> None:
    private = keypair(tmp_path, "ssh-key with spaces")
    assert len(cloud.validate_ssh_keypair(private)) == 64
    assert os.path.isfile(private)

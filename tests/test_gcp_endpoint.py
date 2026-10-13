"""Offline checks for the manually invoked GCP endpoint helper."""

import importlib.util
from pathlib import Path

import pytest


def load_client():
    path = Path(__file__).parents[1] / "aries-gcp-endpoint" / "client_test.py"
    spec = importlib.util.spec_from_file_location("aries_gcp_manual_client", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_import_has_no_key_or_network_side_effect(monkeypatch):
    monkeypatch.setattr(Path, "read_text", lambda *_args, **_kwargs: pytest.fail("key read"))
    monkeypatch.setattr("urllib.request.urlopen", lambda *_args, **_kwargs: pytest.fail("HTTP"))
    module = load_client()
    assert callable(module.main)


@pytest.mark.parametrize(
    "value",
    [
        "https://127.0.0.1:8080/v1",
        "http://127.0.0.1:8080@remote.example/v1",
        "http://remote.example:8080/v1",
        "http://127.0.0.1:8080/other",
        "http://127.0.0.1/v1",
        "http://127.0.0.1:8080/v1?redirect=remote",
    ],
)
def test_client_rejects_noncanonical_loopback_endpoint(monkeypatch, value):
    module = load_client()
    monkeypatch.setenv("ARIES_LLM_BASE_URL", value)
    with pytest.raises(SystemExit, match="Refusing non-local endpoint"):
        module.local_base_url()


def test_client_accepts_explicit_loopback_endpoint(monkeypatch):
    module = load_client()
    monkeypatch.setenv("ARIES_LLM_BASE_URL", "http://127.0.0.1:8080/v1/")
    assert module.local_base_url() == "http://127.0.0.1:8080/v1"


def test_key_is_read_only_during_explicit_call(monkeypatch, tmp_path):
    module = load_client()
    key = tmp_path / "key"
    key.write_text("a" * 64)
    monkeypatch.setenv("ARIES_API_KEY_FILE", str(key))
    assert module.local_key() == "a" * 64
    key.write_text("not-a-key")
    with pytest.raises(SystemExit, match="Invalid local key file"):
        module.local_key()

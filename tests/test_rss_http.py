"""HTTP RSS offline: respostas/relógio falsos; não usa limites/parâmetros NCBI."""

import io
import ssl
from datetime import datetime, timezone
from email.message import Message
from urllib.error import HTTPError, URLError

import pytest

from aries.collection import CollectionError
from aries.collection.http_common import HttpResponse
from aries.collection.rss_http import (
    MAX_RESPONSE_BYTES,
    RSSHttpClient,
    RSSHttpConfig,
    urllib_transport,
    validate_feed_url,
)
from aries.contracts import ContractError

URL = "https://example.org/feed.xml"


def fake_client(outcomes, config=RSSHttpConfig()):
    outcomes = iter(outcomes)
    calls, sleeps, events = [], [], []

    def transport(url, timeout):
        calls.append((url, timeout))
        result = next(outcomes)
        if isinstance(result, Exception):
            raise result
        return result

    client = RSSHttpClient(
        config,
        transport=transport,
        sleep=sleeps.append,
        now=lambda: datetime(2026, 9, 29, tzinfo=timezone.utc),
        observer=events.append,
    )
    return client, calls, sleeps, events


@pytest.mark.parametrize("status", [408, 429, 500, 502, 503, 504])
def test_transient_status_retries_then_succeeds(status):
    client, calls, sleeps, events = fake_client(
        [HttpResponse(status, b""), HttpResponse(200, b"ok")]
    )
    assert client.fetch(URL) == b"ok"
    assert calls == [(URL, 20.0)] * 2 and sleeps == [1.0]
    assert [e["attempt"] for e in events] == [1, 2]
    assert events[0]["error_code"] == f"HTTP_{status}"


@pytest.mark.parametrize("status", [301, 302, 303, 307, 308, 400, 401, 403, 404, 501, 304])
def test_terminal_status_never_retries(status):
    client, calls, sleeps, events = fake_client([HttpResponse(status, b"private")])
    with pytest.raises(CollectionError, match=f"HTTP_{status}") as error:
        client.fetch(URL)
    assert not error.value.retryable
    assert len(calls) == 1 and sleeps == []
    assert "private" not in str(error.value) + repr(events)


def test_timeout_exhaustion_is_retryable_and_bounded():
    client, calls, sleeps, events = fake_client(
        [CollectionError("HTTP_TIMEOUT", retryable=True)] * 3
    )
    with pytest.raises(CollectionError, match="HTTP_TIMEOUT") as error:
        client.fetch(URL)
    assert error.value.retryable and len(calls) == 3 and sleeps == [1.0, 2.0]


@pytest.mark.parametrize(
    "header,delay", [("5", 5), ("Tue, 29 Sep 2026 00:00:06 GMT", 6), ("invalid", 1), ("-1", 1)]
)
def test_retry_after_date_seconds_or_explicit_backoff(header, delay):
    client, calls, sleeps, events = fake_client(
        [HttpResponse(429, b"", header), HttpResponse(200, b"ok")]
    )
    client.fetch(URL)
    assert sleeps == [delay]


@pytest.mark.parametrize("header", ["3600", "9" * 400])
def test_long_retry_after_does_not_retry_early(header):
    client, calls, sleeps, events = fake_client([HttpResponse(429, b"", header)])
    with pytest.raises(CollectionError):
        client.fetch(URL)
    assert len(calls) == 1 and sleeps == []


@pytest.mark.parametrize(
    "url",
    [
        "http://example.org/feed",
        "https://user:secret@example.org/feed",
        "https://example.org/feed?token=secret",
        "https://example.org/feed#x",
        "file:///etc/passwd",
        "https://localhost/feed",
        "https://127.0.0.1/feed",
        "https://[::1]/feed",
        "https://example.local/feed",
        "https://example.org:8080/feed",
        "https://example.org/ white",
        "https://2130706433/feed",
        "https://example.org:bad/feed",
    ],
)
def test_invalid_feed_url_before_transport(url):
    client, calls, sleeps, events = fake_client([])
    with pytest.raises(ContractError):
        client.fetch(url)
    assert not calls


@pytest.mark.parametrize(
    "kwargs",
    [
        {"timeout": 0},
        {"timeout": 61},
        {"timeout": float("nan")},
        {"max_attempts": 4},
        {"max_attempts": True},
        {"backoff_seconds": float("inf")},
    ],
)
def test_invalid_http_configuration(kwargs):
    with pytest.raises(ContractError):
        RSSHttpConfig(**kwargs)


class Response(io.BytesIO):
    status = 200

    def __init__(self, body, headers=None):
        super().__init__(body)
        self.headers = headers or Message()


def test_transport_limits_timeout_accepts_and_blocks_redirect_handler(monkeypatch):
    observed, handlers = [], []

    class Opener:
        def open(self, request, timeout):
            observed.append((request, timeout))
            return Response(b"xml")

    def build(*items):
        handlers.extend(items)
        return Opener()

    monkeypatch.setattr("aries.collection.rss_http.build_opener", build)
    assert urllib_transport(URL, 2.5) == HttpResponse(200, b"xml")
    request, timeout = observed[0]
    assert timeout == 2.5 and request.full_url == URL
    assert "rss+xml" in request.get_header("Accept")
    assert "email" not in request.full_url and "api_key" not in request.full_url
    assert (
        handlers[0].redirect_request(
            request, None, 302, "redirect", Message(), "http://127.0.0.1/private"
        )
        is None
    )


@pytest.mark.parametrize(
    "error,code,retryable",
    [
        (TimeoutError("private"), "HTTP_TIMEOUT", True),
        (URLError(TimeoutError()), "HTTP_TIMEOUT", True),
        (URLError("private"), "NETWORK_ERROR", True),
        (ssl.SSLError("private"), "TLS_ERROR", False),
        (URLError(ssl.SSLError()), "TLS_ERROR", False),
    ],
)
def test_transport_sanitizes_network_errors(monkeypatch, error, code, retryable):
    class Opener:
        def open(self, *args, **kwargs):
            raise error

    monkeypatch.setattr("aries.collection.rss_http.build_opener", lambda *args: Opener())
    with pytest.raises(CollectionError) as caught:
        urllib_transport(URL, 2)
    assert caught.value.code == code and caught.value.retryable == retryable
    assert "private" not in str(caught.value)


def test_http_error_closed_retry_after_preserved(monkeypatch):
    headers = Message()
    headers["Retry-After"] = "8"
    body = io.BytesIO(b"private")

    class Opener:
        def open(self, *args, **kwargs):
            raise HTTPError(URL, 429, "private", headers, body)

    monkeypatch.setattr("aries.collection.rss_http.build_opener", lambda *args: Opener())
    assert urllib_transport(URL, 2) == HttpResponse(429, b"", "8") and body.closed


def test_oversized_transport_and_injected_response_rejected(monkeypatch):
    body = b"x" * (MAX_RESPONSE_BYTES + 1)

    class Opener:
        def open(self, *args, **kwargs):
            return Response(body)

    monkeypatch.setattr("aries.collection.rss_http.build_opener", lambda *args: Opener())
    with pytest.raises(CollectionError, match="RESPONSE_TOO_LARGE"):
        urllib_transport(URL, 2)
    client, calls, sleeps, events = fake_client([HttpResponse(200, body)])
    with pytest.raises(CollectionError, match="RESPONSE_TOO_LARGE"):
        client.fetch(URL)
    assert len(calls) == 1


def test_compressed_payload_rejected_without_decompression(monkeypatch):
    headers = Message()
    headers["Content-Encoding"] = "gzip"

    class Opener:
        def open(self, *args, **kwargs):
            return Response(b"compressed", headers)

    monkeypatch.setattr("aries.collection.rss_http.build_opener", lambda *args: Opener())
    with pytest.raises(CollectionError, match="UNSUPPORTED_CONTENT_ENCODING"):
        urllib_transport(URL, 2)


def test_public_explicit_feed_url_accepted():
    validate_feed_url(URL)


@pytest.mark.parametrize(
    "url",
    [
        None,
        "https://example.local./feed",
        "https://0x7f.0.0.1/feed",
        "https://-invalid.example/feed",
    ],
)
def test_invalid_dns_host_or_nontext_url_rejected(url):
    with pytest.raises(ContractError):
        validate_feed_url(url)

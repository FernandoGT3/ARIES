"""Política HTTP com relógio falso e transporte sem sockets."""

import io
import ssl
from datetime import datetime, timezone
from email.message import Message
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlsplit

import pytest

from aries.collection import CollectionError, CollectionRequest
from aries.collection.pubmed_http import (
    BASE_URL,
    MAX_RESPONSE_BYTES,
    HttpResponse,
    PubMedConfig,
    PubMedHttpClient,
    urllib_transport,
)
from aries.contracts import ContractError


class Clock:
    value = 0.0

    def __init__(self):
        self.sleeps = []

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.value += seconds

    def monotonic(self):
        return self.value


def client_for(outcomes, *, key=None, attempts=3, rate=2.0):
    events, calls = [], []
    clock = Clock()
    responses = iter(outcomes)

    def transport(operation, params, timeout):
        calls.append((clock.value, operation, dict(params), timeout))
        result = next(responses)
        if isinstance(result, Exception):
            raise result
        return result

    client = PubMedHttpClient(
        PubMedConfig(
            email="contact@example.org",
            api_key=key,
            max_attempts=attempts,
            requests_per_second=rate,
        ),
        transport=transport,
        sleep=clock.sleep,
        monotonic=clock.monotonic,
        now=lambda: datetime(2026, 9, 28, tzinfo=timezone.utc),
        observer=events.append,
    )
    return client, clock, events, calls


@pytest.mark.parametrize("status", [408, 429, 500, 502, 503, 504])
def test_transient_http_retries_then_succeeds(status):
    client, clock, events, calls = client_for([HttpResponse(status, b""), HttpResponse(200, b"ok")])
    assert client.request("esearch", {"term": "test"}) == b"ok"
    assert len(calls) == 2
    assert calls[1][0] - calls[0][0] >= 1
    assert events[0]["error_code"] == f"HTTP_{status}"
    assert events[1]["attempt"] == 2


@pytest.mark.parametrize("status", [301, 302, 400, 401, 403, 404, 501])
def test_permanent_errors_are_not_retried(status):
    client, clock, events, calls = client_for([HttpResponse(status, b"private content")])
    with pytest.raises(CollectionError) as error:
        client.request("efetch", {"id": "1"})
    assert len(calls) == 1
    assert not error.value.retryable
    assert "private" not in str(error.value)


def test_timeout_exhaustion_is_bounded_and_retryable():
    client, clock, events, calls = client_for([CollectionError("HTTP_TIMEOUT", retryable=True)] * 3)
    with pytest.raises(CollectionError, match="HTTP_TIMEOUT") as error:
        client.request("esearch", {})
    assert error.value.retryable
    assert len(calls) == 3
    assert [e["attempt"] for e in events] == [1, 2, 3]
    assert clock.value == 3


@pytest.mark.parametrize(
    "header,minimum", [("5", 5), ("Mon, 28 Sep 2026 00:00:06 GMT", 6), ("invalid", 1), ("-1", 1)]
)
def test_retry_after_or_backoff_respected(header, minimum):
    client, clock, events, calls = client_for(
        [HttpResponse(429, b"", header), HttpResponse(200, b"ok")]
    )
    client.request("esearch", {})
    assert calls[1][0] >= minimum


def test_long_retry_after_stops_without_retrying_early():
    client, clock, events, calls = client_for([HttpResponse(429, b"", "3600")])
    with pytest.raises(CollectionError) as error:
        client.request("esearch", {})
    assert error.value.retryable
    assert len(calls) == 1
    assert clock.value == 0


@pytest.mark.parametrize("key,rate", [(None, 3), ("synthetic-key", 10)])
def test_rate_limit_all_requests_and_identification_without_secret_logs(key, rate):
    client, clock, events, calls = client_for([HttpResponse(200, b"ok")] * 4, key=key, rate=rate)
    for _ in range(4):
        client.request("efetch", {"id": "1"})
    assert all(later[0] - earlier[0] >= 1 / rate - 1e-9 for earlier, later in zip(calls, calls[1:]))
    assert calls[0][2]["email"] == "contact@example.org"
    assert calls[0][2]["tool"] == "aries-prototype"
    assert calls[0][2].get("api_key") == key
    assert calls[0][3] == 20.0
    assert "synthetic-key" not in repr(events) + repr(client.config)
    assert "contact@example.org" not in repr(events) + repr(client.config)


@pytest.mark.parametrize(
    "changes",
    [
        {"email": ""},
        {"tool": "two words"},
        {"api_key": " "},
        {"requests_per_second": 3.1},
        {"requests_per_second": 0},
        {"api_key": "test", "requests_per_second": 10.1},
        {"max_attempts": 4},
        {"max_attempts": True},
        {"timeout": 0},
        {"timeout": float("nan")},
        {"backoff_seconds": float("inf")},
    ],
)
def test_invalid_configuration_is_rejected(changes):
    with pytest.raises(ContractError):
        PubMedConfig(**{"email": "contact@example.org", **changes})


@pytest.mark.parametrize(
    "changes",
    [
        {"query": " "},
        {"max_records": 1001},
        {"max_records": True},
        {"batch_size": 0},
        {"batch_size": 101},
    ],
)
def test_request_bounds(changes):
    with pytest.raises(ContractError):
        CollectionRequest(**{"query": "test", **changes})


class Response(io.BytesIO):
    status = 200
    headers = Message()


@pytest.mark.parametrize(
    "error,code,retryable",
    [
        (TimeoutError("private"), "HTTP_TIMEOUT", True),
        (URLError("private"), "NETWORK_ERROR", True),
        (URLError(TimeoutError("private")), "HTTP_TIMEOUT", True),
        (ssl.SSLError("private"), "TLS_ERROR", False),
        (URLError(ssl.SSLError("private")), "TLS_ERROR", False),
    ],
)
def test_stdlib_transport_sanitizes_network_failures(monkeypatch, error, code, retryable):
    class Opener:
        def open(self, request, timeout):
            raise error

    monkeypatch.setattr("aries.collection.pubmed_http.build_opener", lambda *args: Opener())
    with pytest.raises(CollectionError) as caught:
        urllib_transport("esearch", {"api_key": "synthetic-key"}, 3)
    assert caught.value.code == code
    assert caught.value.retryable == retryable
    assert "private" not in str(caught.value)


def test_transport_fixed_https_params_timeout_and_no_redirect_handler(monkeypatch):
    observed = []

    class Opener:
        def open(self, request, timeout):
            observed.append((request, timeout))
            return Response(b"xml")

    handlers = []

    def build(*items):
        handlers.extend(items)
        return Opener()

    monkeypatch.setattr("aries.collection.pubmed_http.build_opener", build)
    result = urllib_transport("esearch", {"term": "AMR & One Health"}, 2.5)
    assert result == HttpResponse(200, b"xml")
    request, timeout = observed[0]
    assert request.full_url.startswith(BASE_URL + "esearch.fcgi?")
    assert parse_qs(urlsplit(request.full_url).query)["term"] == ["AMR & One Health"]
    assert timeout == 2.5
    assert (
        handlers[0].redirect_request(
            request, None, 302, "redirect", Message(), "https://example.org"
        )
        is None
    )
    with pytest.raises(CollectionError, match="INVALID_OPERATION"):
        urllib_transport("https://example.org", {}, 2)


def test_transport_closes_http_error_and_preserves_retry_after(monkeypatch):
    headers = Message()
    headers["Retry-After"] = "2"
    body = io.BytesIO(b"private")

    class Opener:
        def open(self, request, timeout):
            raise HTTPError(request.full_url, 429, "private", headers, body)

    monkeypatch.setattr("aries.collection.pubmed_http.build_opener", lambda *args: Opener())
    assert urllib_transport("efetch", {}, 2) == HttpResponse(429, b"", "2")
    assert body.closed


def test_response_size_limit(monkeypatch):
    class Opener:
        def open(self, request, timeout):
            return Response(b"x" * (MAX_RESPONSE_BYTES + 1))

    monkeypatch.setattr("aries.collection.pubmed_http.build_opener", lambda *args: Opener())
    with pytest.raises(CollectionError, match="RESPONSE_TOO_LARGE"):
        urllib_transport("efetch", {}, 2)


def test_invalid_unicode_query_fails_before_transport():
    with pytest.raises(ContractError):
        CollectionRequest("\ud800")


def test_overflowing_retry_after_never_retries_early():
    client, clock, events, calls = client_for([HttpResponse(429, b"", "9" * 400)])
    with pytest.raises(CollectionError):
        client.request("esearch", {})
    assert len(calls) == 1

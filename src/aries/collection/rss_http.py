"""GET de feed público configurado; nenhum parâmetro ou comportamento NCBI."""

import ipaddress
import math
import re
import ssl
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, build_opener

from aries import __version__
from aries.collection import CollectionError
from aries.collection.http_common import (
    TRANSIENT_STATUSES,
    AttemptObserver,
    HttpResponse,
    NoRedirect,
    retry_delay,
)
from aries.contracts import ContractError

MAX_RESPONSE_BYTES = 2 * 1024 * 1024
Transport = Callable[[str, float], HttpResponse]


def validate_feed_url(url: str) -> None:
    """URL pública explícita, HTTPS/443, sem autenticação, query ou fragmento.

    Não descobre endpoints nem promete proteção contra DNS rebinding. O operador
    deve escolher uma fonte oficial verificada; não é um proxy público de URLs.
    """
    if not isinstance(url, str):
        raise ContractError("feed_url: texto obrigatório")
    try:
        parts = urlsplit(url)
        host = (parts.hostname or "").rstrip(".")
        valid = (
            bool(url)
            and url.isascii()
            and not any(c.isspace() or ord(c) < 32 for c in url)
            and parts.scheme == "https"
            and parts.port in (None, 443)
            and parts.username is None
            and parts.password is None
            and not parts.query
            and not parts.fragment
            and re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}", host)
            is not None
            and "." in host
            and not host.endswith((".localhost", ".local", ".internal"))
        )
        try:
            # Somente nomes DNS; IPs literais não são endpoints suportados nesta fatia.
            ipaddress.ip_address(host)
            valid = False
        except ValueError:
            if host.replace(".", "").isdigit():
                valid = False
    except (ValueError, TypeError):
        valid = False
    if not valid:
        raise ContractError(
            "feed_url: URL HTTPS pública sem query/fragmento/credenciais obrigatória"
        )


@dataclass(frozen=True)
class RSSHttpConfig:
    timeout: float = 20.0
    max_attempts: int = 3
    backoff_seconds: float = 1.0

    def __post_init__(self) -> None:
        for name, upper in (("timeout", 60.0), ("backoff_seconds", 10.0)):
            value = getattr(self, name)
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
                or not 0 < value <= upper
            ):
                raise ContractError(f"{name}: fora dos limites locais")
        if type(self.max_attempts) is not int or not 1 <= self.max_attempts <= 3:
            raise ContractError("max_attempts: inteiro entre 1 e 3 obrigatório")


def urllib_transport(feed_url: str, timeout: float) -> HttpResponse:
    validate_feed_url(feed_url)
    request = Request(
        feed_url,
        headers={
            "User-Agent": f"ARIES/{__version__}",
            "Accept": "application/rss+xml, application/xml",
            "Accept-Encoding": "identity",
        },
    )
    try:
        with build_opener(NoRedirect()).open(request, timeout=timeout) as response:
            if response.headers.get("Content-Encoding", "identity").lower() != "identity":
                raise CollectionError("UNSUPPORTED_CONTENT_ENCODING")
            body = response.read(MAX_RESPONSE_BYTES + 1)
            if len(body) > MAX_RESPONSE_BYTES:
                raise CollectionError("RESPONSE_TOO_LARGE")
            return HttpResponse(response.status, body, response.headers.get("Retry-After"))
    except HTTPError as error:
        with error:
            return HttpResponse(error.code, b"", error.headers.get("Retry-After"))
    except ssl.SSLError:
        raise CollectionError("TLS_ERROR") from None
    except TimeoutError:
        raise CollectionError("HTTP_TIMEOUT", retryable=True) from None
    except URLError as error:
        if isinstance(error.reason, ssl.SSLError):
            raise CollectionError("TLS_ERROR") from None
        if isinstance(error.reason, TimeoutError):
            raise CollectionError("HTTP_TIMEOUT", retryable=True) from None
        raise CollectionError("NETWORK_ERROR", retryable=True) from None
    except (OSError, HTTPException):
        raise CollectionError("NETWORK_ERROR", retryable=True) from None


class RSSHttpClient:
    def __init__(
        self,
        config: RSSHttpConfig,
        *,
        transport: Transport = urllib_transport,
        sleep: Callable[[float], None] = time.sleep,
        monotonic: Callable[[], float] = time.monotonic,
        now: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
        observer: AttemptObserver | None = None,
    ) -> None:
        self.config, self.transport = config, transport
        self.sleep, self.monotonic, self.now, self.observer = sleep, monotonic, now, observer

    def fetch(self, feed_url: str) -> bytes:
        validate_feed_url(feed_url)
        for attempt in range(1, self.config.max_attempts + 1):
            started = self.monotonic()
            status = header = failure = None
            body = b""
            try:
                response = self.transport(feed_url, self.config.timeout)
                status, header, body = response.status, response.retry_after, response.body
                if status != 200:
                    failure = CollectionError(
                        f"HTTP_{status}", retryable=status in TRANSIENT_STATUSES
                    )
                elif len(body) > MAX_RESPONSE_BYTES:
                    failure = CollectionError("RESPONSE_TOO_LARGE")
            except CollectionError as error:
                failure = error
            if self.observer:
                self.observer(
                    {
                        "operation": "feed_get",
                        "attempt": attempt,
                        "http_status": status,
                        "error_code": failure.code if failure else None,
                        "duration_seconds": max(0.0, self.monotonic() - started),
                    }
                )
            if failure is None:
                return body
            if not failure.retryable or attempt == self.config.max_attempts:
                raise failure
            delay = retry_delay(header, attempt, self.config.backoff_seconds, self.now())
            if delay > 60:
                raise failure
            self.sleep(delay)
        raise AssertionError("validated attempts exhausted")

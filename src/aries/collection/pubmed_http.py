"""Transporte E-utilities síncrono, limitado e substituível em testes (ADR-018)."""

import math
import re
import ssl
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime, timezone
from email.message import Message
from email.utils import parsedate_to_datetime
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

from aries import __version__
from aries.collection import CollectionError
from aries.contracts import ContractError

BASE_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
MAX_RESPONSE_BYTES = 8 * 1024 * 1024
TRANSIENT_STATUSES = {408, 429, 500, 502, 503, 504}


@dataclass(frozen=True)
class PubMedConfig:
    email: str = field(repr=False)
    tool: str = "aries-prototype"
    api_key: str | None = field(default=None, repr=False)
    timeout: float = 20.0
    max_attempts: int = 3
    requests_per_second: float = 2.0
    backoff_seconds: float = 1.0

    def __post_init__(self) -> None:
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", self.email):
            raise ContractError("NCBI_EMAIL: contato válido obrigatório")
        if not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", self.tool):
            raise ContractError("NCBI_TOOL: identificador sem espaços obrigatório")
        if self.api_key is not None and (
            not self.api_key or any(c.isspace() for c in self.api_key)
        ):
            raise ContractError("NCBI_API_KEY: valor inválido")
        ceiling = 10.0 if self.api_key else 3.0
        for name, upper in (
            ("timeout", 60.0),
            ("requests_per_second", ceiling),
            ("backoff_seconds", 10.0),
        ):
            value = getattr(self, name)
            if (
                isinstance(value, bool)
                or not isinstance(value, (float, int))
                or not math.isfinite(value)
                or not 0 < value <= upper
            ):
                raise ContractError(f"{name}: fora dos limites")
        if type(self.max_attempts) is not int or not 1 <= self.max_attempts <= 3:
            raise ContractError("max_attempts: inteiro entre 1 e 3 obrigatório")


@dataclass(frozen=True)
class HttpResponse:
    status: int
    body: bytes
    retry_after: str | None = None


Transport = Callable[[str, Mapping[str, str], float], HttpResponse]
AttemptObserver = Callable[[dict[str, object]], None]


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(
        self, req: Request, fp: object, code: int, msg: str, headers: Message, newurl: str
    ) -> None:
        return None


def urllib_transport(operation: str, parameters: Mapping[str, str], timeout: float) -> HttpResponse:
    """Somente HTTPS no host fixo; nunca segue redirecionamento da fonte."""
    if operation not in {"esearch", "efetch"}:
        raise CollectionError("INVALID_OPERATION")
    request = Request(
        BASE_URL + operation + ".fcgi?" + urlencode(parameters),
        headers={"User-Agent": f"ARIES/{__version__}", "Accept": "application/xml"},
    )
    try:
        with build_opener(_NoRedirect()).open(request, timeout=timeout) as response:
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


class PubMedHttpClient:
    def __init__(
        self,
        config: PubMedConfig,
        *,
        transport: Transport = urllib_transport,
        sleep: Callable[[float], None] = time.sleep,
        monotonic: Callable[[], float] = time.monotonic,
        now: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
        observer: AttemptObserver | None = None,
    ) -> None:
        self.config = config
        self.transport = transport
        self.sleep = sleep
        self.monotonic = monotonic
        self.now = now
        self.observer = observer
        self._last_request: float | None = None

    def _retry_delay(self, header: str | None, attempt: int) -> float:
        delay = self.config.backoff_seconds * 2 ** (attempt - 1)
        if header:
            try:
                parsed = (
                    float(header)
                    if header.isascii() and header.isdigit()
                    else (parsedate_to_datetime(header) - self.now()).total_seconds()
                )
                if parsed == math.inf:
                    return math.inf
                if math.isfinite(parsed):
                    delay = max(delay, parsed)
            except (ValueError, TypeError, OverflowError):
                pass  # Header inválido: mantém backoff explícito, nunca ignora o erro HTTP.
        return float(delay)

    def request(self, operation: str, parameters: Mapping[str, str]) -> bytes:
        params = {
            **parameters,
            "db": "pubmed",
            "retmode": "xml",
            "tool": self.config.tool,
            "email": self.config.email,
        }
        if self.config.api_key:
            params["api_key"] = self.config.api_key
        for attempt in range(1, self.config.max_attempts + 1):
            if self._last_request is not None:
                self.sleep(
                    max(
                        0.0,
                        1 / self.config.requests_per_second
                        - (self.monotonic() - self._last_request),
                    )
                )
            self._last_request = self.monotonic()
            started = self._last_request
            header = None
            status = None
            failure = None
            body = b""
            try:
                response = self.transport(operation, params, self.config.timeout)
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
                        "operation": operation,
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
            delay = self._retry_delay(header, attempt)
            # Não ignora Retry-After longo nem bloqueia por horas: encerra como recuperável.
            if delay > 60:
                raise failure
            self.sleep(delay)
        raise AssertionError("validated attempts exhausted")

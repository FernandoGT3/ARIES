"""Explicit loopback S50-B boundary; S38 remains GET/HEAD only."""

from __future__ import annotations

import argparse
import json
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

from demo.s50.presentation import Presentation
from demo.s50_b.core import Auth, Feedback, Store, require

from aries.contracts import ContractError


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, port: int, service: Feedback) -> None:
        self.service = service
        super().__init__(("127.0.0.1", port), Handler)


class Handler(BaseHTTPRequestHandler):
    server: Server

    def log_message(self, format: str, *args: Any) -> None:
        """Never log bearer, user text, IDs or private exceptions."""

    def send_json(self, status: int, value: Any) -> None:
        data = json.dumps(value, ensure_ascii=True).encode()
        self.send_response(status)
        for key, val in {
            "Content-Type": "application/json",
            "Cache-Control": "no-store",
            "Referrer-Policy": "no-referrer",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'",
            "Content-Length": str(len(data)),
        }.items():
            self.send_header(key, val)
        self.end_headers()
        self.wfile.write(data)

    def dispatch(self) -> None:
        try:
            self.connection.settimeout(5)
            host = f"127.0.0.1:{self.server.server_port}"
            require(
                self.headers.get_all("Host") == [host]
                and self.headers.get_all("Origin") == [f"http://{host}"]
                and self.headers.get("Sec-Fetch-Site") in (None, "same-origin", "none")
                and self.headers.get_all("X-ARIES-Feedback") == ["1"]
                and self.headers.get("Cookie") is None,
                "S50B_ORIGIN",
            )
            require(len(self.headers.get_all("Authorization", [])) == 1, "S50B_UNAUTHENTICATED")
            bearer = self.headers["Authorization"]
            self.server.service.actor(bearer)
            require(
                len(self.path) < 2048
                and self.path.startswith("/feedback/")
                and "%" not in self.path
                and "\\" not in self.path,
                "S50B_ROUTE",
            )
            url = urlsplit(self.path)
            if self.command == "GET" and url.path == "/feedback/context":
                query = parse_qs(url.query, keep_blank_values=True, max_num_fields=2)
                require(
                    set(query) == {"source", "id"} and all(len(v) == 1 for v in query.values()),
                    "S50B_QUERY",
                )
                value = self.server.service.context(bearer, query["source"][0], query["id"][0])
            elif self.command == "POST" and self.path == "/feedback/events":
                require(
                    self.headers.get_all("Content-Type") == ["application/json"]
                    and self.headers.get("Transfer-Encoding") is None
                    and len(self.headers.get_all("Content-Length", [])) == 1,
                    "S50B_BODY",
                )
                size = int(self.headers["Content-Length"])
                require(0 < size <= 16384, "S50B_BODY")
                payload = json.loads(self.rfile.read(size), object_pairs_hook=unique)
                require(isinstance(payload, dict), "S50B_BODY")
                value = self.server.service.submit(bearer, payload)
            else:
                raise ContractError("S50B_ROUTE")
            self.send_json(200, value)
        except ContractError as error:
            # Canonical source errors may contain private paths. Never relay them.
            code = str(error)
            if not code.startswith("S50B_") or not code.replace("_", "").isalnum():
                code = "S50B_SOURCE_INVALID"
            self.send_json(
                403 if code in {"S50B_ORIGIN", "S50B_UNAUTHENTICATED", "S50B_DISABLED"} else 409,
                {"error": code},
            )
        except (OSError, ValueError, TypeError, KeyError, AttributeError, sqlite3.Error):
            self.send_json(409, {"error": "S50B_VALIDATION_OR_STORAGE_FAILED"})

    do_GET = dispatch
    do_POST = dispatch
    do_HEAD = dispatch
    do_PUT = dispatch
    do_PATCH = dispatch
    do_DELETE = dispatch
    do_OPTIONS = dispatch


def unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        require(key not in result, "S50B_BODY")
        result[key] = value
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--auth", type=Path, required=True)
    parser.add_argument("--store", type=Path, required=True)
    parser.add_argument("--functional", type=Path, required=True)
    parser.add_argument("--prospective", type=Path, required=True)
    parser.add_argument("--port", type=int, default=8767)
    parser.add_argument("--test-only", action="store_true")
    args = parser.parse_args()
    require(not args.auth.resolve().is_relative_to(args.store.resolve()), "S50B_AUTH_SEPARATE")
    sources = {
        "FUNCTIONAL_BATCH": Presentation("FUNCTIONAL_BATCH", args.functional),
        "PROSPECTIVE_BATCH": Presentation("PROSPECTIVE_BATCH", args.prospective),
    }
    require(
        all(not args.auth.resolve().is_relative_to(p.output) for p in sources.values()),
        "S50B_AUTH_SEPARATE",
    )
    require(
        all(
            not args.store.resolve().is_relative_to(p.output)
            and not p.output.is_relative_to(args.store.resolve())
            for p in sources.values()
        ),
        "S50B_STORE_OVERLAP",
    )
    service = Feedback(sources, Store(args.store), Auth(args.auth), test_only=args.test_only)
    with Server(args.port, service) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()

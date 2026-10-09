"""Apresentação local, somente leitura, sobre as consultas validadas do S35-P."""

import argparse
import json
import re
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

from aries.contracts import ContractError
from aries.functional_pipeline import query
from aries.repository import PersistenceError

STATIC = Path(__file__).parent / "static"
ASSETS = {
    "/": ("index.html", "text/html"),
    "/styles.css": ("styles.css", "text/css"),
    "/app.js": ("app.js", "text/javascript"),
}
STAGES = {"classification", "mentions", "events", "summarization"}


def safe_url(value: str | None) -> str | None:
    if not value or any(ord(c) <= 32 or ord(c) == 127 for c in value) or "\\" in value:
        return None
    try:
        url = urlsplit(value)
        if url.scheme not in {"https", "http"} or not url.hostname or url.username or url.password:
            return None
        _ = url.port
        return value
    except ValueError:
        return None


def document(bundle: Path, identity: str) -> dict[str, Any]:
    result = query.show(bundle, identity)
    result["source"]["original_url"] = safe_url(result["source"].get("original_url"))
    return result


def overview(bundle: Path) -> dict[str, Any]:
    result = query.inspect(bundle)
    details = {}
    # Oito itens: cada conteúdo extra passa por show; nada é lido diretamente dos JSON.
    for number, item in enumerate(result["items"], 1):
        detail = document(bundle, item["document_id"])
        details[detail["prepared_id"]] = detail
        summary = detail["stages"]["summarization"]["result"]
        item.update(
            presentation_id=f"DOC-{number:02d}",
            description=summary["summary"][:180] if summary else None,
            published_at=detail["source"].get("published_at_raw"),
            collected_at=detail["source"].get("collected_at"),
        )
    for item in result["queue"]["review_items"]:
        detail = details[item["prepared_id"]]
        priority = detail["stages"]["prioritization"]["result"]
        item.update(
            document_id=detail["document_id"],
            reason=priority["decision"]["reason_code"],
            mention_ids=priority["decision"]["mention_ids"],
            event_reviews=priority["decision"]["event_reviews"],
        )
    return result


def evidence(bundle: Path, identity: str, stage: str, index: int) -> dict[str, Any]:
    detail = document(bundle, identity)
    result = query.show(bundle, identity, evidence_stage=stage, evidence_index=index)
    step = "extraction" if stage in {"mentions", "events"} else stage
    payload = detail["stages"][step]["result"]
    candidate = payload[stage if step == "extraction" else "evidence"][index]
    result.update(
        stage=stage, category=candidate.get("category"), rule=candidate.get("rule_id"), context=None
    )
    priority = detail["stages"]["prioritization"]["result"]
    result["priority_reason"] = priority["decision"]["reason_code"] if priority else None
    result["used_by_priority"] = bool(
        priority
        and (
            candidate.get("mention_id") in priority["decision"]["mention_ids"]
            or candidate.get("event_id")
            in {e["event_id"] for e in priority["decision"]["event_reviews"]}
        )
    )
    summary = detail["stages"]["summarization"]["result"]
    span = result["evidence"]
    # Contexto somente de sentenças já expostas por S35; coordenadas Python/Unicode.
    for excerpt in summary["evidence"] if summary else ():
        origin = excerpt["span"]
        if (
            origin["field"] == span["field"]
            and origin["start"] <= span["start"]
            and span["end"] <= origin["end"]
        ):
            start, end = span["start"] - origin["start"], span["end"] - origin["start"]
            if excerpt["text"][start:end] != result["text"]:
                raise ContractError("demo: contexto divergente")
            result["context"] = {
                "before": excerpt["text"][:start],
                "selected": result["text"],
                "after": excerpt["text"][end:],
                "span": origin,
            }
            break
    return result


class DemoServer(ThreadingHTTPServer):
    daemon_threads = False
    block_on_close = True

    def __init__(self, bundle: Path, port: int = 8765) -> None:
        self.bundle = bundle
        super().__init__(("127.0.0.1", port), Handler)


class Handler(BaseHTTPRequestHandler):
    server: DemoServer
    server_version = "ARIES-Demo"
    sys_version = ""

    def setup(self) -> None:
        super().setup()
        self.connection.settimeout(10)

    def log_message(self, format: str, *args: Any) -> None:
        # BaseHTTPRequestHandler normalmente registra URL/IDs; a demo não o faz.
        return

    def respond(self, code: int, payload: bytes, content_type: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", content_type + "; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
        )
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(payload)

    def json(self, code: int, value: dict[str, Any]) -> None:
        self.respond(code, json.dumps(value, ensure_ascii=False).encode(), "application/json")

    def fail(self, code: int, state: str, message: str) -> None:
        self.json(code, {"state": state, "message": message})

    def send_error(self, code: int, message: str | None = None, explain: str | None = None) -> None:
        self.fail(
            code, "REQUEST_REJECTED", "Solicitação não permitida nesta interface de consulta."
        )

    def do_GET(self) -> None:
        try:
            self.dispatch()
        except (BrokenPipeError, ConnectionResetError):
            return
        except ContractError as error:
            message = str(error)
            if message in {
                "integration: documento não encontrado",
                "integration: evidência não encontrada",
                "integration: etapa sem resultado",
            }:
                self.fail(404, "NOT_FOUND", "Documento, resultado ou evidência não disponível.")
            else:
                self.fail(
                    409,
                    "VALIDATION_BLOCKED",
                    "O S35 bloqueou a consulta. Verifique direitos de exibição, integridade, proveniência e compatibilidade do software no ambiente local.",
                )
        except (OSError, sqlite3.Error, PersistenceError):
            self.fail(
                503,
                "BUNDLE_UNAVAILABLE",
                "Os resultados ou suas referências estão indisponíveis no ambiente local.",
            )
        except (ValueError, TypeError, KeyError, IndexError):
            self.fail(
                409,
                "INVALID_RESULT",
                "O resultado não pôde ser validado. Nenhum conteúdo foi liberado.",
            )

    def dispatch(self) -> None:
        authority = f"127.0.0.1:{self.server.server_port}"
        origin = self.headers.get_all("Origin", [])
        if (
            self.headers.get_all("Host", []) != [authority]
            or (origin and origin != ["http://" + authority])
            or self.headers.get("Sec-Fetch-Site") not in {None, "same-origin", "none"}
        ):
            self.fail(
                403,
                "ORIGIN_REJECTED",
                "Acesso permitido somente pela origem local desta interface.",
            )
            return
        url = urlsplit(self.path)
        if len(self.path) > 2048 or url.scheme or url.netloc or url.fragment:
            self.fail(400, "INVALID_REQUEST", "Endereço de consulta inválido.")
            return
        params = parse_qs(url.query, keep_blank_values=True, max_num_fields=6)
        if url.path in ASSETS and not params:
            filename, content_type = ASSETS[url.path]
            self.respond(200, (STATIC / filename).read_bytes(), content_type)
            return
        allowed = {
            "/api/overview": set(),
            "/api/document": {"id"},
            "/api/evidence": {"id", "stage", "index"},
        }
        if url.path not in allowed:
            self.fail(404, "NOT_FOUND", "Página ou consulta não encontrada.")
            return
        if set(params) != allowed[url.path] or any(len(v) != 1 for v in params.values()):
            self.fail(400, "INVALID_REQUEST", "Parâmetros ausentes ou inválidos.")
            return
        identity = params.get("id", [""])[0]
        if "id" in params and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,199}", identity) is None:
            self.fail(400, "INVALID_ID", "Identificador de documento inválido.")
            return
        if url.path == "/api/overview":
            value = overview(self.server.bundle)
        elif url.path == "/api/document":
            value = document(self.server.bundle, identity)
        else:
            stage, offset = params["stage"][0], params["index"][0]
            if stage not in STAGES or re.fullmatch(r"[0-9]{1,6}", offset) is None:
                self.fail(
                    400, "INVALID_EVIDENCE", "Selecione uma etapa e um índice de evidência válidos."
                )
                return
            value = evidence(self.server.bundle, identity, stage, int(offset))
        self.json(200, value)

    do_HEAD = do_GET


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--host", choices=("127.0.0.1",), default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error("porta deve estar entre 0 e 65535 (0 escolhe uma porta livre)")
    try:
        with DemoServer(args.bundle, args.port) as server:
            print(
                f"ARIES — http://127.0.0.1:{server.server_port} — Ctrl+C para encerrar", flush=True
            )
            try:
                server.serve_forever(poll_interval=0.2)
            except KeyboardInterrupt:
                pass
    except OSError:
        print("Não foi possível iniciar o servidor local. Verifique a porta e as permissões.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

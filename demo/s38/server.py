"""Servidor consultivo S38, local e sem execução de pipeline."""

import argparse
import importlib
import re
from http.server import ThreadingHTTPServer
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import parse_qs, urlsplit

from demo.s36 import server as legacy
from demo.s38.presentation import KINDS, Presentation
from demo.s50.presentation import KINDS as S50_KINDS
from demo.s50.presentation import Presentation as S50Presentation
from demo.s51.c1v2 import C1V2Presentation
from demo.s51.c1v3 import C1V3Presentation
from demo.s51.comparison import Comparison
from demo.s51.presentation import KNOWN_CONDITIONS as S51_CONDITIONS
from demo.s51.presentation import C0Presentation
from demo.s51.source_link import SourceLinks

from aries.contracts import ContractError

if TYPE_CHECKING:
    from demo.a09.presentation import A09Presentation
    from demo.briefing.presentation import BriefingPresentation

#: Condições servidas pela fila A09 (a A09-P2 deriva somente C0 e C1-v2).
A09_CONDITIONS = ("C0", "C1-v2")

STATIC = Path(__file__).parent / "static"


def asset(path: str) -> tuple[bytes, str]:
    if path == "/styles.css":
        return (legacy.STATIC / "styles.css").read_bytes(), "text/css"
    if path == "/base.js":
        text = (legacy.STATIC / "app.js").read_text()
        anchor = (
            'document.querySelectorAll("nav button").forEach((button) => button.addEventListener'
        )
        if text.count(anchor) != 1:
            raise ValueError("S36 template changed")
        return text.split(anchor)[0].encode(), "text/javascript"
    if path == "/s38.js":
        return (STATIC / "app.js").read_bytes(), "text/javascript"
    text = (legacy.STATIC / "index.html").read_text()
    anchor = '<p id="status"'
    if text.count(anchor) != 1:
        raise ValueError("S36 template changed")
    text = (
        text.replace('src="/app.js"', 'src="/base.js"')
        .replace("</head>", '<script src="/s38.js" defer></script></head>')
        .replace("Somente consulta · S36-P", "Somente consulta · S38-P")
    )
    text = text.replace(
        anchor,
        '<div class="filters"><label>Origem da consulta<select id="kind">'
        '<option value="HISTORICAL_S35">Histórico S35</option>'
        '<option value="PROSPECTIVE_S37">Prospectivo S37-P</option>'
        "</select></label></div>" + anchor,
    )
    return text.encode(), "text/html"


class DemoServer(legacy.DemoServer):
    def __init__(
        self,
        bundles: dict[str, Path],
        port: int = 8766,
        *,
        s50_sources: dict[str, Path] | None = None,
        s51_conditions: dict[str, C0Presentation | C1V2Presentation | C1V3Presentation]
        | None = None,
        a09: "A09Presentation | None" = None,
        source_links: SourceLinks | None = None,
        briefing: "BriefingPresentation | None" = None,
    ) -> None:
        self.adapters = {kind: Presentation(kind, path) for kind, path in bundles.items()}
        self.s50_adapters = {
            kind: S50Presentation(kind, path) for kind, path in (s50_sources or {}).items()
        }
        # S51: adaptadores por condição experimental, construídos pelo operador.
        self.s51_adapters = dict(s51_conditions or {})
        # A09-P3: fila consultiva derivada (A09-P2), configurada pelo operador.
        self.a09_adapter = a09
        # D3-F1: URL original no detalhe S51, fora das projeções assinadas pela A09-P2.
        self.source_links = source_links
        # E2: Briefing integrado (registro selado), somente leitura.
        self.briefing = briefing
        ThreadingHTTPServer.__init__(self, ("127.0.0.1", port), Handler)


class Handler(legacy.Handler):
    server: DemoServer

    def fail(self, code: int, state: str, message: str) -> None:
        # Não revelar mensagens internas ou caminhos de qualquer contrato de origem.
        if state == "VALIDATION_BLOCKED":
            message = (
                "Consulta bloqueada pelo contrato de origem: direitos, integridade ou software."
            )
        super().fail(code, state, message)

    def dispatch(self) -> None:
        authority = f"127.0.0.1:{self.server.server_port}"
        origin = self.headers.get_all("Origin", [])
        if (
            self.headers.get_all("Host", []) != [authority]
            or (origin and origin != ["http://" + authority])
            or self.headers.get("Sec-Fetch-Site") not in {None, "same-origin", "none"}
        ):
            self.fail(403, "ORIGIN_REJECTED", "Origem local obrigatória.")
            return
        url = urlsplit(self.path)
        if len(self.path) > 2048 or url.scheme or url.netloc or url.fragment:
            self.fail(400, "INVALID_REQUEST", "Consulta inválida.")
            return
        params = parse_qs(url.query, keep_blank_values=True, max_num_fields=6)
        if url.path in {"/", "/styles.css", "/base.js", "/s38.js"} and not params:
            content, mime = asset(url.path)
            self.respond(200, content, mime)
            return
        if url.path in {"/api/s50/overview", "/api/s50/document"}:
            expected = {"source"} if url.path.endswith("overview") else {"source", "id"}
            if set(params) != expected or any(len(v) != 1 for v in params.values()):
                self.fail(400, "INVALID_REQUEST", "Parâmetros inválidos.")
                return
            source = params["source"][0]
            adapter = getattr(self.server, "s50_adapters", {}).get(source)
            if source not in S50_KINDS or adapter is None:
                self.fail(503, "S50_SOURCE_UNAVAILABLE", "Origem S50-A não configurada.")
                return
            if url.path.endswith("overview"):
                self.json(200, adapter.overview())
                return
            identity = params["id"][0]
            if re.fullmatch(r"[0-9a-f]{64}", identity) is None:
                self.fail(400, "INVALID_ID", "Identidade inválida.")
                return
            self.json(200, adapter.document(identity))
            return
        if url.path in {"/api/a09/overview", "/api/a09/queue", "/api/a09/document"}:
            expected = {
                "/api/a09/overview": set(),
                "/api/a09/queue": {"condition"},
                "/api/a09/document": {"condition", "id"},
            }[url.path]
            if set(params) != expected or any(len(v) != 1 for v in params.values()):
                self.fail(400, "INVALID_REQUEST", "Parâmetros inválidos.")
                return
            a09 = getattr(self.server, "a09_adapter", None)
            condition = params.get("condition", [None])[0]
            if condition is not None and condition not in A09_CONDITIONS:
                self.fail(400, "INVALID_CONDITION", "Condição experimental desconhecida.")
                return
            identity = params.get("id", [None])[0]
            if identity is not None and re.fullmatch(r"[0-9a-f]{64}", identity) is None:
                self.fail(400, "INVALID_ID", "Identidade inválida.")
                return
            if a09 is None:
                self.fail(503, "A09_UNAVAILABLE", "Fila consultiva A09 não configurada.")
                return
            if url.path.endswith("overview"):
                self.json(200, a09.overview())
                return
            assert condition is not None
            if url.path.endswith("queue"):
                self.json(200, a09.queue(condition))
                return
            assert identity is not None
            detail = a09.document(condition, identity)
            if detail is None:
                self.fail(404, "NOT_FOUND", "Avaliação não pertence a esta condição.")
                return
            self.json(200, detail)
            return
        if url.path in {"/api/briefing/pilot", "/api/briefing/pilot/document"}:
            expected = {"pilot_id"} if url.path.endswith("document") else set()
            if set(params) != expected or any(len(v) != 1 for v in params.values()):
                self.fail(400, "INVALID_REQUEST", "Parâmetros inválidos.")
                return
            briefing = getattr(self.server, "briefing", None)
            if briefing is None:
                self.fail(503, "BRIEFING_UNAVAILABLE", "Briefing não configurado.")
                return
            if not url.path.endswith("document"):
                self.json(200, briefing.pilot_overview())
                return
            from demo.briefing.pilot import valid_pilot_id

            pilot_id = params["pilot_id"][0]
            if not valid_pilot_id(pilot_id):
                self.fail(400, "INVALID_PILOT_ID", "Identificador inválido.")
                return
            found = briefing.pilot_document(pilot_id)
            if found is None:
                # Mesmo código para inexistente, oculto ou sem direitos: nada se deduz.
                self.fail(404, "NOT_FOUND", "Documento do piloto não exibível.")
                return
            self.json(200, found)
            return
        if url.path in {"/api/briefing/overview", "/api/briefing/period", "/api/briefing/sources"}:
            expected = {"period"} if url.path.endswith("period") else set()
            if set(params) != expected or any(len(v) != 1 for v in params.values()):
                self.fail(400, "INVALID_REQUEST", "Parâmetros inválidos.")
                return
            briefing = getattr(self.server, "briefing", None)
            if briefing is None:
                self.fail(503, "BRIEFING_UNAVAILABLE", "Briefing não configurado.")
                return
            if url.path.endswith("overview"):
                self.json(200, briefing.overview())
                return
            if url.path.endswith("sources"):
                self.json(200, briefing.sources())
                return
            period = params["period"][0]
            # Importação tardia: o servidor sem Briefing não exige o catálogo no caminho.
            from demo.briefing.presentation import valid_period

            if not valid_period(period):
                self.fail(400, "INVALID_PERIOD", "Período inválido.")
                return
            found = briefing.period(period)
            if found is None:
                self.fail(404, "NOT_FOUND", "Período inexistente no Briefing.")
                return
            self.json(200, found)
            return
        if url.path == "/api/s51/comparison":
            if (
                set(params) != {"baseline", "condition"}
                or any(len(v) != 1 for v in params.values())
                or params["baseline"][0] != "C0"
                or params["condition"][0] != "C1-v2"
            ):
                self.fail(400, "INVALID_REQUEST", "Parâmetros inválidos.")
                return
            adapters = getattr(self.server, "s51_adapters", {})
            baseline, condition = adapters.get("C0"), adapters.get("C1-v2")
            if not isinstance(baseline, C0Presentation) or not isinstance(
                condition, C1V2Presentation
            ):
                self.fail(503, "S51_CONDITION_UNAVAILABLE", "Condição experimental não disponível.")
                return
            self.json(200, Comparison(baseline, condition).compare())
            return
        if url.path in {"/api/s51/overview", "/api/s51/document"}:
            expected = {"condition"} if url.path.endswith("overview") else {"condition", "id"}
            if set(params) != expected or any(len(v) != 1 for v in params.values()):
                self.fail(400, "INVALID_REQUEST", "Parâmetros inválidos.")
                return
            condition = params["condition"][0]
            if condition not in S51_CONDITIONS:
                self.fail(400, "INVALID_CONDITION", "Condição experimental desconhecida.")
                return
            s51 = getattr(self.server, "s51_adapters", {}).get(condition)
            if s51 is None:
                self.fail(503, "S51_CONDITION_UNAVAILABLE", "Condição experimental não disponível.")
                return
            if url.path.endswith("overview"):
                self.json(200, s51.overview())
                return
            identity = params["id"][0]
            if re.fullmatch(r"[0-9a-f]{64}", identity) is None:
                self.fail(400, "INVALID_ID", "Identidade inválida.")
                return
            detail = s51.document(identity)
            if detail is None:
                self.fail(404, "NOT_FOUND", "Documento não pertence a esta condição.")
                return
            links = getattr(self.server, "source_links", None)
            self.json(200, links.enrich(detail) if links is not None else detail)
            return
        allowed = {
            "/api/overview": {"kind"},
            "/api/document": {"kind", "id"},
            "/api/evidence": {"kind", "id", "stage", "index"},
        }
        if url.path not in allowed:
            self.fail(404, "NOT_FOUND", "Consulta inexistente.")
            return
        if set(params) != allowed[url.path] or any(len(v) != 1 for v in params.values()):
            self.fail(400, "INVALID_REQUEST", "Parâmetros inválidos.")
            return
        adapter = self.server.adapters.get(params["kind"][0])
        if adapter is None:
            self.fail(400, "BUNDLE_KIND_UNAVAILABLE", "Tipo de bundle não configurado.")
            return
        identity = params.get("id", [""])[0]
        if "id" in params and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,199}", identity) is None:
            self.fail(400, "INVALID_ID", "Identidade inválida.")
            return
        if url.path == "/api/overview":
            result = adapter.overview()
        elif url.path == "/api/document":
            result = adapter.document(identity)
        else:
            stage, index = params["stage"][0], params["index"][0]
            if stage not in legacy.STAGES or re.fullmatch(r"[0-9]{1,6}", index) is None:
                self.fail(400, "INVALID_EVIDENCE", "Seletor de evidência inválido.")
                return
            result = adapter.evidence(identity, stage, int(index))
        self.json(200, result)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--historical-bundle", type=Path, required=True)
    parser.add_argument("--prospective-bundle", type=Path, required=True)
    parser.add_argument("--s50-functional-batch", type=Path)
    parser.add_argument("--s50-prospective-batch", type=Path)
    parser.add_argument("--s51-c0-results", type=Path)
    parser.add_argument("--s51-corpus", type=Path)
    parser.add_argument("--s51-corpus-sha256")
    parser.add_argument("--s51-c1v2-batch", type=Path)
    parser.add_argument("--s51-c1v2-ledger", type=Path)
    parser.add_argument("--s51-c1v2-manifest-sha256")
    parser.add_argument("--a09-output", type=Path)
    parser.add_argument("--a09-manifest-sha256")
    parser.add_argument("--s51-c1v3-closure", type=Path)
    parser.add_argument("--s51-c1v3-closure-sha256")
    parser.add_argument("--s51-c1v3-decisions", type=Path, nargs=3, metavar=("A06", "A08", "ISO"))
    parser.add_argument("--s51-c1v3-qv2-reveal", type=Path)
    parser.add_argument("--briefing-output", type=Path)
    parser.add_argument("--briefing-pilot-population", type=Path)
    parser.add_argument("--briefing-pilot-rights", type=Path)
    parser.add_argument("--host", choices=("127.0.0.1",), default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8766)
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error("porta inválida")
    corpus = (args.s51_corpus, args.s51_corpus_sha256)
    c1v2 = (args.s51_c1v2_batch, args.s51_c1v2_ledger, args.s51_c1v2_manifest_sha256)
    if any(v is not None for v in c1v2) and None in c1v2:
        parser.error("C1-v2 exige --s51-c1v2-batch, --s51-c1v2-ledger e --s51-c1v2-manifest-sha256")
    c1v3 = (
        args.s51_c1v3_closure,
        args.s51_c1v3_closure_sha256,
        args.s51_c1v3_decisions,
        args.s51_c1v3_qv2_reveal,
    )
    if any(v is not None for v in c1v3) and (None in c1v3 or c1v2[0] is None):
        parser.error(
            "C1-v3 exige a C1-v2 configurada e --s51-c1v3-closure, "
            "--s51-c1v3-closure-sha256, --s51-c1v3-decisions e --s51-c1v3-qv2-reveal"
        )
    if (args.s51_c0_results is not None or c1v2[0] is not None) and None in corpus:
        parser.error("S51 exige --s51-corpus e --s51-corpus-sha256")
    s51_conditions: dict[str, C0Presentation | C1V2Presentation | C1V3Presentation] = {}
    try:
        if args.s51_c0_results is not None:
            s51_conditions["C0"] = C0Presentation(args.s51_c0_results, *corpus)
        if c1v2[0] is not None:
            s51_conditions["C1-v2"] = C1V2Presentation(
                c1v2[0], c1v2[1], corpus[0], corpus[1], c1v2[2]
            )
        if c1v3[0] is not None:
            assert isinstance(s51_conditions["C1-v2"], C1V2Presentation)
            s51_conditions["C1-v3"] = C1V3Presentation(
                s51_conditions["C1-v2"], c1v3[0], c1v3[1], tuple(c1v3[2]), c1v3[3]
            )
        source_links = SourceLinks(*corpus) if s51_conditions else None
    except ContractError:
        parser.error("configuração S51 inválida")
    a09_adapter = None
    a09 = (args.a09_output, args.a09_manifest_sha256)
    if any(v is not None for v in a09):
        if None in a09 or args.s51_c0_results is None or c1v2[0] is None or None in corpus:
            parser.error("A09 exige --a09-output, --a09-manifest-sha256, C0, C1-v2 e corpus S51")
        try:
            # Importação tardia: o servidor sem A09 não exige o pacote A09-P2 no caminho.
            presentation = importlib.import_module("demo.a09.presentation")
            sources = importlib.import_module("a09_consultative.sources")
            a09_adapter = presentation.A09Presentation(
                args.a09_output,
                sources.Sources(
                    corpus[0], corpus[1], args.s51_c0_results, c1v2[0], c1v2[1], c1v2[2]
                ),
                args.a09_manifest_sha256,
            )
        except ContractError:
            parser.error("configuração A09 inválida")
    briefing = None
    if args.briefing_output is not None:
        try:
            from demo.briefing.presentation import BriefingPresentation

            pilot = None
            if args.briefing_pilot_population is not None:
                from demo.briefing.pilot import PilotView

                # População e política de exibição reabertas a cada consulta; sem política
                # válida, nenhum documento do piloto é exibível.
                pilot = PilotView(args.briefing_pilot_population, args.briefing_pilot_rights)
            # Direitos revalidados a cada consulta pela vista C0 do S51; sem ela, redige o E23.
            briefing = BriefingPresentation(args.briefing_output, s51_conditions.get("C0"), pilot)
        except (ContractError, OSError):
            parser.error("configuração do Briefing inválida")
    try:
        s50_sources = {
            kind: path
            for kind, path in zip(
                S50_KINDS, (args.s50_functional_batch, args.s50_prospective_batch)
            )
            if path is not None
        }
        with DemoServer(
            dict(zip(KINDS, (args.historical_bundle, args.prospective_bundle))),
            args.port,
            s50_sources=s50_sources,
            s51_conditions=s51_conditions,
            a09=a09_adapter,
            source_links=source_links,
            briefing=briefing,
        ) as server:
            print(
                f"ARIES S38 — http://127.0.0.1:{server.server_port} — Ctrl+C para encerrar",
                flush=True,
            )
            try:
                server.serve_forever(poll_interval=0.2)
            except KeyboardInterrupt:
                pass
    except OSError:
        print("Servidor local indisponível. Confira porta e permissões.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

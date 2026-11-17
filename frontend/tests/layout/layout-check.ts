/**
 * UX-05 — verificação de layout em navegador real (opt-in, TEST_ONLY).
 *
 * Sobe um Vite próprio em 127.0.0.1 com respostas autorais gravadas em
 * `fixture-api.json` (sem backend, sem rede externa, sem dados reais) e abre
 * o Google Chrome instalado em modo headless pelo DevTools Protocol, sem
 * dependências novas. Para cada rota, largura e tamanho de texto, mede
 * overflow global como `scrollWidth > clientWidth` do documento. Rolagem
 * dentro de contêineres próprios (tabelas, índice) não conta.
 *
 * O texto ampliado usa a preferência de fonte do navegador
 * (`Page.setFontSizes`), o mesmo mecanismo do usuário. O zoom nativo de 200%
 * numa janela de 1280 px equivale, para o layout, a 640 px CSS; 400% (reflow
 * em 320 px CSS) equivale a 320 px. Por isso o zoom é coberto pelas larguras.
 *
 * Uso: `npm run test:layout` (requer Chrome). Opções:
 *   --shots <dir>     grava capturas de página inteira (PNG) por combinação
 *   --record <url>    regrava as respostas a partir de um servidor autoral
 *                     TEST_ONLY em 127.0.0.1 (não usar com dados reais)
 */
import { spawn, type ChildProcess } from "node:child_process";
import {
  existsSync,
  mkdtempSync,
  readFileSync,
  rmSync,
  writeFileSync,
} from "node:fs";
import { mkdirSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import type { IncomingMessage, ServerResponse } from "node:http";
import { createServer, type Plugin } from "vite";
import react from "@vitejs/plugin-react";
import tailwind from "@tailwindcss/vite";

const here = dirname(fileURLToPath(import.meta.url));
const root = resolve(here, "../..");
const fixturePath = join(here, "fixture-api.json");
const args = process.argv.slice(2);
const option = (name: string) => {
  const index = args.indexOf(name);
  return index >= 0 ? args[index + 1] : undefined;
};
const recordTarget = option("--record");
const shotsDir = option("--shots");
if (recordTarget && !/^http:\/\/127\.0\.0\.1:\d+$/.test(recordTarget))
  throw new Error("--record aceita somente http://127.0.0.1:<porta>.");

/** Chave estável: caminho + parâmetros ordenados. */
const keyOf = (url: URL) =>
  `${url.pathname}?${[...url.searchParams.entries()]
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([k, v]) => `${k}=${v}`)
    .join("&")}`;

const fixtures: Record<string, unknown> = existsSync(fixturePath)
  ? JSON.parse(readFileSync(fixturePath, "utf8"))
  : {};

function fixtureApi(): Plugin {
  return {
    name: "aries-layout-fixture-api",
    configureServer(server) {
      server.middlewares.use(
        async (req: IncomingMessage, res: ServerResponse, next) => {
          const url = new URL(req.url ?? "/", "http://127.0.0.1");
          const send = (status: number, body: unknown) => {
            res.writeHead(status, { "Content-Type": "application/json" });
            res.end(JSON.stringify(body));
          };
          // Revisão S50-B sem autenticação: a interface mostra o acesso local.
          if (url.pathname.startsWith("/feedback/"))
            return send(403, { error: "S50B_UNAUTHENTICATED" });
          if (!url.pathname.startsWith("/api/")) return next();
          const key = keyOf(url);
          if (recordTarget) {
            const upstream = await fetch(
              `${recordTarget}${url.pathname}${url.search}`,
            );
            const body = await upstream.json();
            if (upstream.ok) fixtures[key] = body;
            return send(upstream.status, body);
          }
          if (key in fixtures) return send(200, fixtures[key]);
          return send(404, { error: "FIXTURE_NOT_RECORDED", key });
        },
      );
    },
  };
}

/** Cliente CDP mínimo sobre o WebSocket nativo do Node 22. */
class Cdp {
  private id = 0;
  private pending = new Map<
    number,
    { resolve: (value: unknown) => void; reject: (error: Error) => void }
  >();
  private socket: WebSocket;
  private constructor(socket: WebSocket) {
    this.socket = socket;
    socket.addEventListener("message", (event) => {
      const message = JSON.parse(String(event.data));
      const waiter = this.pending.get(message.id);
      if (!waiter) return;
      this.pending.delete(message.id);
      if (message.error) waiter.reject(new Error(message.error.message));
      else waiter.resolve(message.result);
    });
  }
  static connect(url: string) {
    return new Promise<Cdp>((ok, fail) => {
      const socket = new WebSocket(url);
      socket.addEventListener("open", () => ok(new Cdp(socket)));
      socket.addEventListener("error", () =>
        fail(new Error("CDP indisponível")),
      );
    });
  }
  send<T = Record<string, unknown>>(
    method: string,
    params: Record<string, unknown> = {},
    sessionId?: string,
  ) {
    const id = ++this.id;
    this.socket.send(JSON.stringify({ id, method, params, sessionId }));
    return new Promise<T>((ok, fail) =>
      this.pending.set(id, {
        resolve: ok as (v: unknown) => void,
        reject: fail,
      }),
    );
  }
  close() {
    this.socket.close();
  }
}

const sleep = (ms: number) => new Promise((done) => setTimeout(done, ms));

async function launchChrome() {
  const profile = mkdtempSync(join(tmpdir(), "aries-layout-"));
  const chrome = spawn(
    process.env.CHROME_BIN ?? "google-chrome",
    [
      "--headless=new",
      "--remote-debugging-port=0",
      "--remote-debugging-address=127.0.0.1",
      `--user-data-dir=${profile}`,
      "--no-first-run",
      "--no-default-browser-check",
      "--disable-extensions",
      "--hide-scrollbars",
      "about:blank",
    ],
    { stdio: "ignore" },
  );
  const portFile = join(profile, "DevToolsActivePort");
  for (let i = 0; i < 100 && !existsSync(portFile); i++) await sleep(100);
  if (!existsSync(portFile)) throw new Error("Chrome não iniciou.");
  const [port, path] = readFileSync(portFile, "utf8").trim().split("\n");
  const cdp = await Cdp.connect(`ws://127.0.0.1:${port}${path}`);
  return { chrome, cdp, profile };
}

interface Check {
  route: string;
  label: string;
  /** Abre o primeiro documento do lote S50 depois de carregar. */
  openS50?: boolean;
  /** Abre o primeiro documento do corpus S51 (fixture autoral). */
  openS51?: boolean;
  /** Seleciona uma vista S51 antes de medir ("C1-v2" ou "COMPARE"). */
  s51View?: string;
}
const checks: Check[] = [
  { route: "/", label: "Visão geral" },
  { route: "/documents", label: "Documentos" },
  { route: "/documents/s37-001", label: "Detalhe histórico" },
  { route: "/evidence", label: "Evidências" },
  { route: "/triage", label: "Triagem" },
  { route: "/runs", label: "Execuções" },
  { route: "/s50", label: "Lotes S50" },
  { route: "/s50", label: "Detalhe S50", openS50: true },
  { route: "/experiments", label: "Experimentos" },
  { route: "/experiments", label: "Detalhe S51", openS51: true },
  { route: "/experiments", label: "S51 C1-v2", s51View: "C1-v2" },
  {
    route: "/experiments",
    label: "Detalhe S51 C1-v2",
    s51View: "C1-v2",
    openS51: true,
  },
  { route: "/experiments", label: "Comparação S51", s51View: "COMPARE" },
  { route: "/experiments", label: "S51 C1-v3", s51View: "C1-v3" },
  {
    route: "/experiments",
    label: "Detalhe S51 C1-v3",
    s51View: "C1-v3",
    openS51: true,
  },
  { route: "/settings", label: "Configurações" },
  { route: "/rota-inexistente", label: "404" },
];
const widths = [1440, 1024, 768, 640, 390, 320];
const textSizes = [16, 32];

/**
 * Rolagem horizontal local permitida: o índice de seções S50 (faixa de
 * atalhos). Qualquer outra indica componente que deveria se adaptar.
 */
const allowedLocalScroll = ".section-index ol";
/** Executado na página: overflow global, culpados e rolagens locais. */
const measure = `((ALLOWED_LOCAL_SCROLL) => {
  const de = document.documentElement, cw = de.clientWidth, sw = de.scrollWidth;
  const local = [...document.body.querySelectorAll("*")].filter((e) => {
    const o = getComputedStyle(e).overflowX;
    return (o === "auto" || o === "scroll") && e.scrollWidth > e.clientWidth + 1 && !e.matches(ALLOWED_LOCAL_SCROLL);
  }).map((e) => {
    const edge = e.getBoundingClientRect().right;
    const inner = [...e.querySelectorAll("*")].filter((c) => c.getBoundingClientRect().right > edge + 0.5);
    const deepest = inner.filter((c) => ![...c.children].some((k) => inner.includes(k)))[0];
    return e.tagName.toLowerCase() + "." + String(e.className).split(" ")[0] + (deepest ? " (" + deepest.tagName.toLowerCase() + "." + String(deepest.className).split(" ")[0] + " «" + deepest.textContent.trim().slice(0, 24) + "»)" : "");
  });
  if (sw <= cw) return { cw, sw, culprits: [], local };
  const scrolls = (e) => { for (let p = e.parentElement; p && p !== document.body; p = p.parentElement) { const o = getComputedStyle(p).overflowX; if (o !== "visible") return true; } return false; };
  const over = [...document.body.querySelectorAll("*")].filter((e) => e.getBoundingClientRect().right > cw + 0.5 && !scrolls(e));
  const deep = over.filter((e) => ![...e.children].some((c) => over.includes(c)));
  return { cw, sw, local, culprits: [...new Set(deep.map((e) => e.tagName.toLowerCase() + "." + String(e.className).split(" ")[0] + " «" + e.textContent.trim().slice(0, 30) + "»"))].slice(0, 5) };
})(${JSON.stringify(allowedLocalScroll)})`;

async function main() {
  const server = await createServer({
    configFile: false,
    root,
    logLevel: "error",
    plugins: [fixtureApi(), react(), tailwind()],
    server: { host: "127.0.0.1", port: 0, strictPort: false },
  });
  await server.listen();
  const address = server.httpServer?.address();
  if (!address || typeof address === "string")
    throw new Error("Vite sem porta.");
  const origin = `http://127.0.0.1:${address.port}`;
  let chrome: ChildProcess | undefined;
  let profile: string | undefined;
  let cdp: Cdp | undefined;
  const failures: string[] = [];
  try {
    const launched = await launchChrome();
    ({ chrome, cdp, profile } = launched);
    const { targetId } = await cdp.send<{ targetId: string }>(
      "Target.createTarget",
      { url: "about:blank" },
    );
    const { sessionId } = await cdp.send<{ sessionId: string }>(
      "Target.attachToTarget",
      { targetId, flatten: true },
    );
    const page = (method: string, params: Record<string, unknown> = {}) =>
      cdp!.send<Record<string, unknown>>(method, params, sessionId);
    const evaluate = async <T>(expression: string) => {
      const reply = (await page("Runtime.evaluate", {
        expression,
        returnByValue: true,
        awaitPromise: true,
      })) as { result: { value: T } };
      return reply.result.value;
    };
    const waitFor = async (expression: string, label: string) => {
      for (let i = 0; i < 100; i++) {
        if (await evaluate<boolean>(expression)) return;
        await sleep(100);
      }
      throw new Error(`Tempo esgotado: ${label}`);
    };
    await page("Page.enable");
    await page("Runtime.enable");
    if (shotsDir) mkdirSync(shotsDir, { recursive: true });
    const rows: string[] = [];
    for (const text of textSizes) {
      await page("Page.setFontSizes", {
        fontSizes: { standard: text, fixed: Math.round(text * 0.8125) },
      });
      for (const width of widths) {
        await page("Emulation.setDeviceMetricsOverride", {
          width,
          height: 900,
          deviceScaleFactor: 1,
          mobile: false,
        });
        for (const check of checks) {
          await page("Page.navigate", { url: `${origin}${check.route}` });
          await waitFor(
            `document.readyState === "complete" && !!document.querySelector("main h1") && !document.querySelector("main .loading-state")`,
            `${check.label} carregada`,
          );
          if (check.openS50) {
            await waitFor(
              `!!document.querySelector('input[value="PROSPECTIVE_BATCH"]')`,
              "origem S50",
            );
            await evaluate(
              `document.querySelector('input[value="PROSPECTIVE_BATCH"]').click()`,
            );
            const opener = `[...document.querySelectorAll("button")].find((b) => (b.getAttribute("aria-label") || "").startsWith("Abrir ") && b.getAttribute("aria-label") !== "Abrir navegação")`;
            await waitFor(`!!${opener}`, "lista S50");
            await evaluate(`${opener}.click()`);
            await waitFor(
              `!!document.querySelector(".section-index")`,
              "detalhe S50",
            );
          }
          if (check.s51View) {
            const radio = `document.querySelector('input[name="s51-view"][value="${check.s51View}"]')`;
            await waitFor(`!!${radio}`, "seletor S51");
            await evaluate(`${radio}.click()`);
            await waitFor(
              check.s51View === "COMPARE"
                ? `!!document.querySelector(".s51-pairs")`
                : check.s51View === "C1-v3"
                  ? `!!document.querySelector(".s51-c1v3-table")`
                  : `!!document.querySelector(".s51-operations")`,
              `vista ${check.s51View}`,
            );
          }
          if (check.openS51) {
            const opener = `[...document.querySelectorAll("button")].find((b) => (b.getAttribute("aria-label") || "").startsWith("Abrir ") && b.getAttribute("aria-label") !== "Abrir navegação")`;
            await waitFor(`!!${opener}`, "lista S51");
            await evaluate(`${opener}.click()`);
            await waitFor(
              `!!document.querySelector(".s51-detail .s51-text")`,
              "detalhe S51",
            );
          }
          await sleep(250);
          const rootSize = await evaluate<string>(
            `getComputedStyle(document.documentElement).fontSize`,
          );
          if (rootSize !== `${text}px`)
            throw new Error(`Fonte do navegador não aplicada: ${rootSize}`);
          const result = await evaluate<{
            cw: number;
            sw: number;
            culprits: string[];
            local: string[];
          }>(measure);
          const name = `${check.label} · ${width} px · texto ${text === 16 ? "100%" : "200%"}`;
          if (result.sw > result.cw)
            failures.push(
              `${name}: ${result.sw} > ${result.cw} ${result.culprits.join(" ; ")}`,
            );
          if (result.local.length)
            failures.push(
              `${name}: rolagem horizontal local em ${[...new Set(result.local)].join(", ")}`,
            );
          const ok = result.sw <= result.cw && !result.local.length;
          rows.push(`${ok ? "ok   " : "FALHA"} ${name}`);
          if (shotsDir) {
            // Viewport com a altura da página: captureBeyondViewport repinta
            // sem a preferência de fonte e desloca elementos fixos.
            const height = await evaluate<number>(
              `document.documentElement.scrollHeight`,
            );
            await page("Emulation.setDeviceMetricsOverride", {
              width,
              height,
              deviceScaleFactor: 1,
              mobile: false,
            });
            await sleep(250);
            const shot = (await page("Page.captureScreenshot", {
              format: "png",
            })) as { data: string };
            await page("Emulation.setDeviceMetricsOverride", {
              width,
              height: 900,
              deviceScaleFactor: 1,
              mobile: false,
            });
            const file = `${check.label}-${width}-${text}`
              .normalize("NFD")
              .replace(/[^\w-]+/g, "_");
            writeFileSync(join(shotsDir, `${file}.png`), shot.data, "base64");
          }
        }
      }
    }
    console.log(rows.join("\n"));
    if (recordTarget)
      writeFileSync(fixturePath, `${JSON.stringify(fixtures, null, 1)}\n`);
  } finally {
    if (chrome && chrome.exitCode === null) {
      // Encerramento ordenado; o perfil só sai depois que o Chrome para de
      // escrever (processos auxiliares terminam logo após o principal).
      const exited = new Promise((done) => chrome!.once("exit", done));
      await cdp?.send("Browser.close").catch(() => chrome!.kill());
      await exited;
    }
    cdp?.close();
    await server.close();
    for (let attempt = 0; profile && attempt < 20; attempt++)
      try {
        rmSync(profile, { recursive: true, force: true });
        break;
      } catch {
        await sleep(250);
      }
  }
  const total = checks.length * widths.length * textSizes.length;
  if (failures.length) {
    console.error(`\n${failures.length} problemas em ${total} combinações:`);
    console.error(failures.join("\n"));
    process.exit(1);
  }
  console.log(
    `\n${total} combinações sem overflow global nem rolagem horizontal local fora de ${allowedLocalScroll}.`,
  );
}

await main();

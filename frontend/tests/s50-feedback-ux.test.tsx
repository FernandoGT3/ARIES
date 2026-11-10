import { afterEach, describe, expect, it, vi } from "vitest";
import {
  act,
  cleanup,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { QueryClientProvider } from "@tanstack/react-query";
import { App } from "../src/app/App";
import { createQueryClient } from "../src/app/context";
import { S50Feedback } from "../src/features/S50Feedback";
import type { S50Document, S50Overview } from "../src/services/s50-contracts";
import { queryIdentity, s50Document, s50Overview } from "./s50-fixtures";

afterEach(cleanup);
const H = (c: string) => c.repeat(64);
const TOKEN = "synthetic-token-not-a-secret";

interface Body {
  ticket: unknown;
  signature: string;
  request_id: string;
  decision: string;
  rationale: string;
  evidence_ids: string[];
  supersedes: string | null;
}
type Reply = Response | Promise<Response> | "network";
const json = (value: unknown, status = 200) =>
  new Response(JSON.stringify(value), { status });

/** Transporte sintético: GET devolve contexto; POST obedece a uma fila de respostas. */
function transport(
  view: S50Document,
  options: {
    decisions?: string[];
    history?: Record<string, unknown>[];
    expires?: number;
    /** Expiração só do primeiro contexto (renovada nas releituras). */
    firstExpires?: number;
    /** Binding do ticket por leitura de contexto (última se repete). */
    bindings?: unknown[];
    gets?: Reply[];
    posts?: Reply[];
  } = {},
) {
  const posts: Body[] = [];
  const urls: string[] = [];
  const history = [...(options.history ?? [])];
  const gets = [...(options.gets ?? [])];
  const queue = [...(options.posts ?? [])];
  let served = 0;
  const context = () => {
    const n = served++;
    return json({
      operator: "TEST_ONLY_OPERATOR",
      ticket: {
        expires:
          n === 0 && options.firstExpires !== undefined
            ? options.firstExpires
            : (options.expires ?? Math.floor(Date.now() / 1000) + 600),
        ...(options.bindings
          ? {
              binding:
                options.bindings[Math.min(n, options.bindings.length - 1)],
            }
          : {}),
      },
      signature: "synthetic-signature",
      history,
      decisions: options.decisions ?? [
        "PERTINENT",
        "NOT_PERTINENT",
        "INCONCLUSIVE",
        "INVESTIGATE",
        "CONTEST",
      ],
      alert_authorized: false,
      view,
    });
  };
  const respond = (reply: Reply) =>
    reply === "network" ? Promise.reject(new TypeError("network")) : reply;
  const fetcher = vi.fn(async (url: string, init: RequestInit) => {
    urls.push(url);
    expect(init.credentials).toBe("omit");
    expect(init.cache).toBe("no-store");
    expect((init.headers as Record<string, string>)["X-ARIES-Feedback"]).toBe(
      "1",
    );
    if (init.method === "POST") {
      const body = JSON.parse(init.body as string) as Body;
      posts.push(body);
      const next = queue.shift();
      const persisted = {
        event_sha256: H(String(posts.length)),
        operator: "TEST_ONLY_OPERATOR",
        created_at: "2026-11-10T12:00:00+00:00",
        decision: body.decision,
        rationale: body.rationale,
        provenance: "TEST_ONLY",
        alert_authorized: false,
        request_id: body.request_id,
        supersedes: body.supersedes,
        evidence_ids: body.evidence_ids,
      };
      if (next === undefined) {
        history.push(persisted);
        return json(persisted);
      }
      if (next instanceof Response && next.headers.get("x-persist") === "1")
        history.push(persisted);
      return respond(next);
    }
    const next = gets.shift();
    return next === undefined ? context() : respond(next);
  });
  vi.stubGlobal("fetch", fetcher);
  return { posts, urls, history, fetcher };
}
/** Resposta que simula persistência no servidor antes de se perder. */
const persistedThen = (reply: Response) => {
  reply.headers.set("x-persist", "1");
  return reply;
};

async function authenticate() {
  await userEvent.type(screen.getByLabelText("Token local do operador"), TOKEN);
  await userEvent.click(
    screen.getByRole("button", { name: "Autenticar para revisão" }),
  );
  await screen.findByText("Operador autenticado: TEST_ONLY_OPERATOR");
}
async function fill(
  decision = /Pertinente/,
  rationale = "Evidência literal compatível",
) {
  await userEvent.click(screen.getByRole("radio", { name: decision }));
  await userEvent.type(screen.getByLabelText(/^Justificativa/), rationale);
}
const submitButton = () =>
  screen.getByRole("button", {
    name: /Registrar (feedback|revisão corretiva)/,
  });

describe("UX-04B authentication and form", () => {
  it("authenticates, keeps the token out of storage and URLs, and focuses the form", async () => {
    const t = transport(s50Document());
    render(<S50Feedback value={s50Document()} />);
    expect(
      screen.getByRole("button", { name: "Autenticar para revisão" }),
    ).toHaveProperty("disabled", true);
    await authenticate();
    await waitFor(() =>
      expect(document.activeElement?.textContent).toBe("Sua avaliação"),
    );
    expect(screen.queryByDisplayValue(TOKEN)).toBeNull();
    expect(localStorage.length + sessionStorage.length).toBe(0);
    expect(document.cookie).toBe("");
    expect(t.urls.every((url) => !url.includes(TOKEN))).toBe(true);
    expect(screen.getByText(/Ticket válido até/)).toBeTruthy();
    expect(screen.getByText("Não é validação científica")).toBeTruthy();
  });
  it.each([
    [json({ error: "S50B_UNAUTHENTICATED" }, 403), "Token não aceito"],
    [
      json({ error: "S50B_DISABLED_OR_ORIGIN" }, 403),
      "Feedback indisponível neste ambiente",
    ],
    ["network" as const, "Serviço de feedback inacessível"],
    [
      json({ error: "/home/private/path" }, 409),
      "Serviço de feedback inacessível",
    ],
  ])("explains a failed authentication (%#)", async (reply, title) => {
    transport(s50Document(), { gets: [reply] });
    render(<S50Feedback value={s50Document()} />);
    await userEvent.type(
      screen.getByLabelText("Token local do operador"),
      TOKEN,
    );
    await userEvent.click(
      screen.getByRole("button", { name: "Autenticar para revisão" }),
    );
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain(title);
    expect(alert.textContent).not.toContain("/home/private");
    expect(screen.getByLabelText("Token local do operador")).toBeTruthy();
  });
  it("offers only authorized decisions as accessible radios", async () => {
    transport(s50Document(), { decisions: ["CONTEST", "FUTURE_CODE"] });
    render(<S50Feedback value={s50Document()} />);
    await authenticate();
    const group = screen.getByRole("group", { name: /Decisão/ });
    const radios = within(group).getAllByRole("radio");
    expect(radios).toHaveLength(2);
    expect(
      within(group).getByRole("radio", { name: /Contestação/ }),
    ).toBeTruthy();
    expect(within(group).getByText("FUTURE_CODE")).toBeTruthy();
    expect(
      within(group).queryByRole("radio", { name: /Pertinente/ }),
    ).toBeNull();
    radios[0]!.focus();
    await userEvent.keyboard(" ");
    expect((radios[0] as HTMLInputElement).checked).toBe(true);
  });
  it("blocks submission without authorized decisions", async () => {
    transport(s50Document(), { decisions: [] });
    render(<S50Feedback value={s50Document()} />);
    await authenticate();
    expect(screen.getByText(/Nenhuma decisão foi autorizada/)).toBeTruthy();
    expect(submitButton()).toHaveProperty("disabled", true);
  });
  it("validates locally without sending or rewriting the rationale", async () => {
    const t = transport(s50Document());
    render(<S50Feedback value={s50Document()} />);
    await authenticate();
    await userEvent.type(screen.getByLabelText(/^Justificativa/), "   ");
    await userEvent.click(submitButton());
    expect(screen.getByText("Escolha uma decisão.")).toBeTruthy();
    expect(screen.getByText(/espaços não contam/)).toBeTruthy();
    expect(
      screen.getByLabelText(/^Justificativa/).getAttribute("aria-invalid"),
    ).toBe("true");
    await userEvent.click(screen.getByRole("radio", { name: /Inconclusivo/ }));
    await userEvent.clear(screen.getByLabelText(/^Justificativa/));
    await userEvent.type(
      screen.getByLabelText(/^Justificativa/),
      "linha um{Enter}linha dois",
    );
    await userEvent.click(submitButton());
    expect(screen.getByText(/quebras de linha/)).toBeTruthy();
    expect(
      (screen.getByLabelText(/^Justificativa/) as HTMLTextAreaElement).value,
    ).toBe("linha um\nlinha dois");
    expect(t.posts).toHaveLength(0);
  });
  it("counts characters as code points and flags the limit", async () => {
    transport(s50Document());
    render(<S50Feedback value={s50Document()} />);
    await authenticate();
    const area = screen.getByLabelText(/^Justificativa/);
    await act(async () => {
      await userEvent.click(area);
      await userEvent.paste("x".repeat(2001));
    });
    expect(screen.getByText("2.001 de 2.000 caracteres")).toBeTruthy();
  });
});

describe("UX-04C submission, idempotency and history", () => {
  it("sends exactly the contract with selected evidence and confirms", async () => {
    const view = s50Document();
    const t = transport(view);
    render(<S50Feedback value={view} />);
    await authenticate();
    await fill();
    expect(screen.getByText("Nenhuma evidência selecionada.")).toBeTruthy();
    await userEvent.click(
      screen.getByRole("checkbox", { name: /Resistance was not detected/ }),
    );
    await userEvent.dblClick(submitButton());
    expect(await screen.findByText("Registro confirmado")).toBeTruthy();
    expect(t.posts).toHaveLength(1); // duplo clique não duplica
    const body = t.posts[0]!;
    expect(Object.keys(body).sort()).toEqual(
      [
        "decision",
        "evidence_ids",
        "rationale",
        "request_id",
        "signature",
        "supersedes",
        "ticket",
      ].sort(),
    );
    expect(body).toMatchObject({
      decision: "PERTINENT",
      rationale: "Evidência literal compatível",
      evidence_ids: [H("3")],
      supersedes: null,
    });
    expect(body.request_id).toMatch(/^[a-zA-Z0-9_-]{16,80}$/);
    await waitFor(() =>
      expect(screen.getByText(/Histórico atualizado/)).toBeTruthy(),
    );
    expect(screen.getByText("Confirmado agora")).toBeTruthy();
    expect(screen.getByText(/não uma validação científica/)).toBeTruthy();
  });
  it("keeps a confirmed record confirmed when the history refresh fails", async () => {
    const t = transport(s50Document());
    const base = t.fetcher.getMockImplementation()!;
    let gets = 0;
    // GET 1 = autenticação; GET 2 = releitura após o POST, que falha.
    t.fetcher.mockImplementation((url: string, init: RequestInit) => {
      if (init.method !== "POST" && ++gets === 2)
        return Promise.reject(new TypeError("network"));
      return base(url, init);
    });
    render(<S50Feedback value={s50Document()} />);
    await authenticate();
    await fill();
    await userEvent.click(submitButton());
    expect(await screen.findByText("Registro confirmado")).toBeTruthy();
    expect(
      await screen.findByText(/não pôde ser atualizado agora/),
    ).toBeTruthy();
    expect(screen.queryByText(/Submissão sem confirmação/)).toBeNull();
    expect(
      screen.getByRole("button", { name: "Registrar correção" }),
    ).toHaveProperty("disabled", true);
    await userEvent.click(
      screen.getByRole("button", { name: "Atualizar histórico" }),
    );
    expect(await screen.findByText(/Histórico atualizado/)).toBeTruthy();
    expect(t.posts).toHaveLength(1);
  });
  it("freezes an uncertain submission and never retries automatically", async () => {
    const t = transport(s50Document(), { posts: ["network"] });
    render(<S50Feedback value={s50Document()} />);
    await authenticate();
    await fill();
    await userEvent.click(submitButton());
    expect(await screen.findByText("Submissão sem confirmação")).toBeTruthy();
    await new Promise((resolve) => setTimeout(resolve, 50));
    expect(t.posts).toHaveLength(1);
    expect(screen.queryByLabelText(/^Justificativa/)).toBeNull();
    expect(screen.getByText("Evidência literal compatível")).toBeTruthy();
    await userEvent.click(
      screen.getByRole("button", { name: "Reenviar a mesma submissão" }),
    );
    expect(await screen.findByText("Registro confirmado")).toBeTruthy();
    expect(t.posts).toHaveLength(2);
    const [first, second] = t.posts;
    expect(second).toEqual(first);
  });
  it("resolves a lost response from history without a new POST", async () => {
    const t = transport(s50Document(), {
      posts: [persistedThen(json({ error: "gateway" }, 502))],
    });
    render(<S50Feedback value={s50Document()} />);
    await authenticate();
    await fill();
    await userEvent.click(submitButton());
    expect(await screen.findByText("Submissão sem confirmação")).toBeTruthy();
    await userEvent.click(
      screen.getByRole("button", { name: "Verificar no histórico" }),
    );
    expect(await screen.findByText("Registro confirmado")).toBeTruthy();
    expect(t.posts).toHaveLength(1);
    expect(t.history).toHaveLength(1);
  });
  it("after verifying absence, resends the same request with a fresh ticket", async () => {
    const t = transport(s50Document(), {
      posts: ["network"],
      firstExpires: Math.floor(Date.now() / 1000) - 5,
    });
    render(<S50Feedback value={s50Document()} />);
    await authenticate();
    await fill();
    await userEvent.click(submitButton());
    await screen.findByText("Submissão sem confirmação");
    // Ticket vencido: reenviar com ele seria recusado; nada é renovado em silêncio.
    expect(
      screen.getByRole("button", { name: "Reenviar a mesma submissão" }),
    ).toHaveProperty("disabled", true);
    expect(screen.getByText(/O ticket expirou/)).toBeTruthy();
    await userEvent.click(
      screen.getByRole("button", { name: "Verificar no histórico" }),
    );
    expect(
      await screen.findByText("Registro não encontrado no histórico"),
    ).toBeTruthy();
    expect(t.posts).toHaveLength(1);
    await userEvent.click(
      screen.getByRole("button", { name: "Reenviar a mesma submissão" }),
    );
    expect(await screen.findByText("Registro confirmado")).toBeTruthy();
    const [first, second] = t.posts;
    expect(second!.request_id).toBe(first!.request_id);
    expect({ ...second, ticket: null }).toEqual({ ...first, ticket: null });
    expect(second!.ticket).not.toEqual(first!.ticket);
  });
  it("keeps the uncertainty when a resend is rejected by the ticket check", async () => {
    const t = transport(s50Document(), {
      posts: ["network", json({ error: "S50B_TICKET" }, 409)],
    });
    render(<S50Feedback value={s50Document()} />);
    await authenticate();
    await fill();
    await userEvent.click(submitButton());
    await screen.findByText("Submissão sem confirmação");
    await userEvent.click(
      screen.getByRole("button", { name: "Reenviar a mesma submissão" }),
    );
    expect(await screen.findByText("Ticket expirado ou inválido")).toBeTruthy();
    expect(screen.getByText(/continua desconhecido/)).toBeTruthy();
    expect(
      screen.getByRole("button", { name: "Verificar no histórico" }),
    ).toBeTruthy();
    expect(t.posts[1]!.request_id).toBe(t.posts[0]!.request_id);
  });
  it("returns a first-try conflict to editing without retrying", async () => {
    const t = transport(s50Document(), {
      posts: [json({ error: "S50B_REVISION_CONFLICT" }, 409)],
    });
    render(<S50Feedback value={s50Document()} />);
    await authenticate();
    await fill();
    await userEvent.click(submitButton());
    expect((await screen.findByRole("alert")).textContent).toContain(
      "Histórico mudou",
    );
    expect(
      (screen.getByLabelText(/^Justificativa/) as HTMLTextAreaElement).value,
    ).toBe("Evidência literal compatível");
    expect(t.posts).toHaveLength(1);
    expect(
      screen.getByRole("button", { name: /Atualizar contexto/ }),
    ).toBeTruthy();
  });
  it("creates corrections as new events that keep the previous record", async () => {
    const t = transport(s50Document(), {
      history: [
        {
          event_sha256: H("a"),
          operator: "TEST_ONLY_OPERATOR",
          created_at: "2026-11-09T10:00:00+00:00",
          decision: "INCONCLUSIVE",
          rationale: "Primeira leitura",
          provenance: "HUMAN_FEEDBACK",
          alert_authorized: false,
          supersedes: null,
        },
      ],
    });
    render(<S50Feedback value={s50Document()} />);
    await authenticate();
    expect(
      screen.getByRole("heading", { name: "Registro corretivo" }),
    ).toBeTruthy();
    expect(screen.getByText("Feedback do operador")).toBeTruthy();
    await fill(/Contestação/, "Revisão após nova leitura");
    await userEvent.click(submitButton());
    await screen.findByText("Registro confirmado");
    expect(t.posts[0]!.supersedes).toBe(H("a"));
    await waitFor(() =>
      expect(screen.getByText(/Correção do registro #1/)).toBeTruthy(),
    );
    expect(screen.getByText("Primeira leitura")).toBeTruthy();
    expect(screen.getByText("Registro de teste (TEST_ONLY)")).toBeTruthy();
  });
});

describe("UX-04 closing review regressions", () => {
  it("treats a generic storage failure as uncertain, not as a rejection", async () => {
    const t = transport(s50Document(), {
      posts: [json({ error: "S50B_VALIDATION_OR_STORAGE_FAILED" }, 409)],
    });
    render(<S50Feedback value={s50Document()} />);
    await authenticate();
    await fill();
    await userEvent.click(submitButton());
    expect(await screen.findByText("Submissão sem confirmação")).toBeTruthy();
    expect(screen.getByText("S50B_VALIDATION_OR_STORAGE_FAILED")).toBeTruthy();
    expect(screen.queryByLabelText(/^Justificativa/)).toBeNull();
    expect(t.posts).toHaveLength(1);
  });
  it("keeps corrections blocked until the refreshed history holds the record", async () => {
    let release: (value: Response) => void = () => undefined;
    const t = transport(s50Document());
    const base = t.fetcher.getMockImplementation()!;
    let gets = 0;
    t.fetcher.mockImplementation((url: string, init: RequestInit) => {
      if (init.method !== "POST" && ++gets === 2)
        return new Promise<Response>((resolve) => {
          release = resolve;
        }).then(() => base(url, init));
      return base(url, init);
    });
    render(<S50Feedback value={s50Document()} />);
    await authenticate();
    await fill();
    await userEvent.click(submitButton());
    expect(await screen.findByText("Registro confirmado")).toBeTruthy();
    expect(screen.getByText("Atualizando o histórico…")).toBeTruthy();
    expect(
      screen.getByRole("button", { name: "Registrar correção" }),
    ).toHaveProperty("disabled", true);
    await act(async () => release(json({})));
    expect(await screen.findByText(/Histórico atualizado/)).toBeTruthy();
    expect(
      screen.getByRole("button", { name: "Registrar correção" }),
    ).toHaveProperty("disabled", false);
  });
  it("blocks resending when the renewed ticket describes another binding", async () => {
    const t = transport(s50Document(), {
      posts: ["network"],
      bindings: [{ result: "v1" }, { result: "v2" }],
    });
    render(<S50Feedback value={s50Document()} />);
    await authenticate();
    await fill();
    await userEvent.click(submitButton());
    await screen.findByText("Submissão sem confirmação");
    await userEvent.click(
      screen.getByRole("button", { name: "Verificar no histórico" }),
    );
    expect(await screen.findByText("Vínculo do resultado mudou")).toBeTruthy();
    expect(
      screen.getByRole("button", { name: "Reenviar a mesma submissão" }),
    ).toHaveProperty("disabled", true);
    expect(t.posts).toHaveLength(1);
  });
});

describe("UX-04D lifecycle", () => {
  it("asks before signing out with an uncertain submission and discards on confirm", async () => {
    transport(s50Document(), { posts: ["network"] });
    render(<S50Feedback value={s50Document()} />);
    await authenticate();
    await fill();
    await userEvent.click(submitButton());
    await screen.findByText("Submissão sem confirmação");
    await userEvent.click(
      screen.getByRole("button", { name: /Encerrar autenticação/ }),
    );
    expect(screen.getByText(/resultado continuará desconhecido/)).toBeTruthy();
    await userEvent.click(
      screen.getByRole("button", { name: "Continuar revisando" }),
    );
    expect(screen.getByText("Submissão sem confirmação")).toBeTruthy();
    await userEvent.click(
      screen.getByRole("button", { name: /Encerrar autenticação/ }),
    );
    await userEvent.click(
      screen.getByRole("button", { name: "Encerrar mesmo assim" }),
    );
    expect(screen.getByLabelText("Token local do operador")).toBeTruthy();
    expect(screen.queryByText("Evidência literal compatível")).toBeNull();
  });
  it("ignores a late context response after sign-out", async () => {
    let release: (value: Response) => void = () => undefined;
    const t = transport(s50Document());
    const base = t.fetcher.getMockImplementation()!;
    let gets = 0;
    t.fetcher.mockImplementation((url: string, init: RequestInit) => {
      if (init.method !== "POST" && ++gets === 2)
        return new Promise<Response>((resolve) => {
          release = resolve;
        });
      return base(url, init);
    });
    render(<S50Feedback value={s50Document()} />);
    await authenticate();
    await userEvent.click(
      screen.getByRole("button", { name: /Atualizar contexto/ }),
    );
    await userEvent.click(
      screen.getByRole("button", { name: /Encerrar autenticação/ }),
    );
    await act(async () => release(json({ error: "S50B_STALE" }, 409)));
    expect(screen.getByLabelText("Token local do operador")).toBeTruthy();
    expect(screen.queryByRole("alert")).toBeNull();
  });
  it("discards the review and ignores late responses when the document changes", async () => {
    const other = H("2");
    const base = s50Overview();
    const overview: S50Overview = {
      ...base,
      batch: { ...base.batch, documents: 2, counts: { COMPLETE: 2 } },
      items: [
        base.items[0]!,
        {
          ...base.items[0]!,
          query_identity: other,
          document_id: "author-fixture-2",
        },
      ],
    };
    const second = s50Document();
    second.query_identity = other;
    second.document.identity.document_id = "author-fixture-2";
    const docs: Record<string, S50Document> = {
      [queryIdentity]: s50Document(),
      [other]: second,
    };
    let release: (value: Response) => void = () => undefined;
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string) => {
        if (url.startsWith("/feedback/context"))
          return new Promise<Response>((resolve) => {
            release = resolve;
          });
        const id = new URL(url, "http://local").searchParams.get("id");
        return Promise.resolve(
          json(url.includes("s50/document") ? docs[id!] : overview),
        );
      }),
    );
    render(
      <QueryClientProvider client={createQueryClient()}>
        <MemoryRouter initialEntries={["/s50"]}>
          <App />
        </MemoryRouter>
      </QueryClientProvider>,
    );
    await userEvent.click(
      await screen.findByRole("button", { name: "Abrir author-fixture-1" }),
    );
    await screen.findByRole("heading", { level: 2, name: "author-fixture-1" });
    await userEvent.type(
      screen.getByLabelText("Token local do operador"),
      TOKEN,
    );
    await userEvent.click(
      screen.getByRole("button", { name: "Autenticar para revisão" }),
    );
    await userEvent.click(
      screen.getByRole("button", { name: "Abrir author-fixture-2" }),
    );
    await screen.findByRole("heading", { level: 2, name: "author-fixture-2" });
    await act(async () =>
      release(
        json({
          operator: "TEST_ONLY_OPERATOR",
          ticket: {},
          signature: "s",
          history: [],
          decisions: ["PERTINENT"],
          alert_authorized: false,
          view: s50Document(),
        }),
      ),
    );
    expect(screen.queryByText(/Operador autenticado/)).toBeNull();
    const token = screen.getByLabelText(
      "Token local do operador",
    ) as HTMLInputElement;
    expect(token.value).toBe("");
    // Feedback não altera a observação A09 de revisão.
    expect(screen.getByText("Revisão realizada: não observada.")).toBeTruthy();
  });
});

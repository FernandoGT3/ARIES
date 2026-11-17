import { afterEach, describe, expect, it, vi } from "vitest";
import {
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
import { s51Api } from "../src/services/api";
import {
  codePointSlice,
  s51DocumentSchema,
  s51OverviewSchema,
} from "../src/services/s51-contracts";
import { s51Document, s51Ids, s51Overview } from "./s51-fixtures";

function mount() {
  const client = createQueryClient();
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={["/experiments"]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return client;
}
type Handler = (url: string) => Response | Promise<Response>;
function serve(handler: Handler) {
  const fetcher = vi.fn((url: string) => Promise.resolve(handler(url)));
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
}
const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status });
function serveFixtures(overview = s51Overview(), doc = s51Document()) {
  return serve((url) =>
    url.includes("/api/s51/document") ? json(doc) : json(overview),
  );
}
afterEach(() => vi.unstubAllGlobals());

describe("S51 contracts", () => {
  it("accept the authored fixtures", () => {
    expect(s51OverviewSchema.safeParse(s51Overview()).success).toBe(true);
    expect(s51OverviewSchema.safeParse(s51Overview(true)).success).toBe(true);
    expect(s51DocumentSchema.safeParse(s51Document()).success).toBe(true);
  });
  it("reject redacted items carrying derived results", () => {
    const value = s51Overview();
    value.items[2]!.stages.A05 = {
      status: "SUCCEEDED",
      label: "relevant",
      decision: "classified",
    };
    expect(s51OverviewSchema.safeParse(value).success).toBe(false);
    const titled = s51Overview();
    titled.items[2]!.title = "leaked";
    expect(s51OverviewSchema.safeParse(titled).success).toBe(false);
  });
  it("reject inconsistent counts, science claims and C1", () => {
    const counts = s51Overview();
    counts.availability.displayable = 3;
    expect(s51OverviewSchema.safeParse(counts).success).toBe(false);
    const science = {
      ...s51Overview(),
      validity: { ...s51Overview().validity },
    };
    (science.validity as Record<string, unknown>).scientific_evaluation =
      "PERFORMED";
    expect(s51OverviewSchema.safeParse(science).success).toBe(false);
    expect(
      s51OverviewSchema.safeParse({ ...s51Overview(), condition: "C1" })
        .success,
    ).toBe(false);
    const metrics = s51Overview();
    (metrics.summary as Record<string, unknown>).metrics = { f1: 0.9 };
    expect(s51OverviewSchema.safeParse(metrics).success).toBe(false);
  });
  it("reject redacted details with content or dangling evidence links", () => {
    const redacted = s51Document();
    redacted.document.display.state = "REDACTED";
    redacted.document.display.reason = "RIGHTS_EXPIRED";
    expect(s51DocumentSchema.safeParse(redacted).success).toBe(false);
    const dangling = s51Document();
    dangling.document.evidence.pop();
    expect(s51DocumentSchema.safeParse(dangling).success).toBe(false);
    const extra = s51Document() as unknown as Record<string, unknown>;
    (extra.document as Record<string, unknown>).prompt = "x";
    expect(s51DocumentSchema.safeParse(extra).success).toBe(false);
  });
  it("slice by Unicode code points like the backend offsets", () => {
    expect(codePointSlice("a😀bc", 1, 3)).toBe("😀b");
  });
});

describe("S51 API client", () => {
  it("discards a detail from another corpus or execution", async () => {
    serveFixtures();
    await expect(
      s51Api.document("C0", s51Ids.relevant, {
        corpus_sha256: "9".repeat(64),
        execution_sha256: "d".repeat(64),
      }),
    ).rejects.toMatchObject({ code: "IDENTITY_MISMATCH" });
  });
  it("discards a response for another condition or identity", async () => {
    serve(() => json({ ...s51Document(), query_identity: s51Ids.abstained }));
    await expect(
      s51Api.document("C0", s51Ids.relevant, {
        corpus_sha256: "c".repeat(64),
        execution_sha256: "d".repeat(64),
      }),
    ).rejects.toMatchObject({ code: "IDENTITY_MISMATCH" });
  });
  it("uses only same-origin GET with the condition parameter", async () => {
    const fetcher = serveFixtures();
    await s51Api.overview("C0");
    const [url, init] = fetcher.mock.calls[0] as unknown as [
      string,
      RequestInit,
    ];
    expect(url).toBe("/api/s51/overview?condition=C0");
    expect(init.method ?? "GET").toBe("GET");
    expect(init.credentials).toBe("omit");
  });
});

describe("Experiments page", () => {
  it("shows the overview, composition and the document list", async () => {
    serveFixtures();
    mount();
    expect(
      await screen.findByRole("heading", {
        name: "Baseline determinística por regras",
      }),
    ).toBeTruthy();
    expect(screen.getByText("Avaliação científica não realizada")).toBeTruthy();
    expect(screen.getByText("RAG não executado")).toBeTruthy();
    const table = screen.getByRole("table");
    expect(within(table).getAllByRole("row")).toHaveLength(4);
    expect(within(table).getByText("Authored resistance fixture")).toBeTruthy();
    expect(
      within(table).getByText("Título protegido pelos direitos de exibição"),
    ).toBeTruthy();
    expect(screen.queryByText(/accuracy de/i)).toBeNull();
    // C1-v3 encerrada é consultável como vista própria, não como condição dos 23.
    const c1v3 = screen.getByRole("radio", { name: /C1-v3 · r1 encerrada/ });
    expect((c1v3 as HTMLInputElement).disabled).toBe(false);
    const c1v2 = screen.getByRole("radio", { name: /C1-v2 · gpt-oss-20b/ });
    expect((c1v2 as HTMLInputElement).disabled).toBe(false);
  });
  it("filters by category, classification and display state", async () => {
    serveFixtures();
    mount();
    await screen.findByRole("table");
    await userEvent.selectOptions(
      screen.getByRole("combobox", { name: "Categoria" }),
      "NEWS",
    );
    expect(within(screen.getByRole("table")).getAllByRole("row")).toHaveLength(
      2,
    );
    await userEvent.click(
      screen.getByRole("button", { name: "Limpar filtros" }),
    );
    await userEvent.selectOptions(
      screen.getByRole("combobox", { name: "Classificação" }),
      "abstained",
    );
    expect(
      within(screen.getByRole("table")).getByText("Authored ambiguous fixture"),
    ).toBeTruthy();
    await userEvent.click(
      screen.getByRole("button", { name: "Limpar filtros" }),
    );
    await userEvent.selectOptions(
      screen.getByRole("combobox", { name: "Exibição" }),
      "REDACTED",
    );
    expect(within(screen.getByRole("table")).getAllByRole("row")).toHaveLength(
      2,
    );
    await userEvent.type(
      screen.getByRole("searchbox", { name: "Buscar no corpus" }),
      "nada-corresponde",
    );
    expect(
      screen.getByText("Nenhum documento corresponde aos filtros"),
    ).toBeTruthy();
  });
  it("opens a document, links findings to literal evidence and returns focus", async () => {
    const fetcher = serveFixtures();
    mount();
    await userEvent.click(
      await screen.findByRole("button", { name: "Abrir fixture-sci-001" }),
    );
    const heading = await screen.findByRole("heading", {
      name: "Authored resistance fixture",
      level: 2,
    });
    await waitFor(() => expect(document.activeElement).toBe(heading));
    expect(fetcher.mock.calls.map(([url]) => url)).toContain(
      `/api/s51/document?condition=C0&id=${s51Ids.relevant}`,
    );
    expect(screen.getByText("Fixture Author et al.")).toBeTruthy();
    expect(screen.getByText("Referenciada pelo resumo A08")).toBeTruthy();
    expect(screen.getByText(/Nenhum evento candidato extraído/)).toBeTruthy();
    const region = screen.getByRole("region", {
      name: "Texto preparado do documento",
    });
    expect(region.querySelector("mark")).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "Ver trecho 1" }));
    await waitFor(() =>
      expect(region.querySelector("mark")?.textContent).toBe(
        "carbapenem resistance",
      ),
    );
    expect(document.activeElement).toBe(region);
    await userEvent.click(
      screen.getByRole("button", { name: "Voltar à lista" }),
    );
    await waitFor(() =>
      expect(document.activeElement?.id).toBe(`s51-open-${s51Ids.relevant}`),
    );
  });
  it("never shows S50 feedback, A09 score or alerts for S51", async () => {
    serveFixtures();
    mount();
    await userEvent.click(
      await screen.findByRole("button", { name: "Abrir fixture-sci-001" }),
    );
    await screen.findByRole("heading", {
      name: "Authored resistance fixture",
      level: 2,
    });
    expect(screen.queryByText(/Prioridade consultiva/)).toBeNull();
    expect(screen.queryByRole("button", { name: /feedback/i })).toBeNull();
    expect(screen.queryByText(/Registrar revisão/)).toBeNull();
  });
  it("explains an unconfigured condition without fabricating results", async () => {
    serve(() => json({ state: "S51_CONDITION_UNAVAILABLE" }, 503));
    mount();
    expect(
      await screen.findByText("Indisponível neste servidor: Resultados C0"),
    ).toBeTruthy();
    expect(screen.queryByRole("table")).toBeNull();
  });
  it("blocks content when the contract rejects the reopening", async () => {
    serve(() => json({ state: "VALIDATION_BLOCKED" }, 409));
    mount();
    expect(
      await screen.findByText("Consulta bloqueada pelo contrato"),
    ).toBeTruthy();
    expect(screen.queryByRole("table")).toBeNull();
  });
  it("rejects a structurally invalid response", async () => {
    serve(() => json({ ...s51Overview(), presentation_version: "other" }));
    mount();
    expect(
      await screen.findByText(/Resposta estruturalmente inválida/),
    ).toBeTruthy();
    expect(screen.queryByRole("table")).toBeNull();
  });
  it("drops previously shown content when a later revalidation is blocked", async () => {
    let blocked = false;
    serve((url) =>
      blocked
        ? json({ state: "VALIDATION_BLOCKED" }, 409)
        : url.includes("/document")
          ? json(s51Document())
          : json(s51Overview()),
    );
    mount();
    await userEvent.click(
      await screen.findByRole("button", { name: "Abrir fixture-sci-001" }),
    );
    await screen.findByText("Fixture Author et al.");
    blocked = true;
    await userEvent.click(
      screen.getByRole("button", { name: "Voltar à lista" }),
    );
    await userEvent.click(
      screen.getByRole("button", { name: "Abrir fixture-nws-002" }),
    );
    await waitFor(() =>
      expect(screen.queryByText("Fixture Author et al.")).toBeNull(),
    );
    expect(await screen.findAllByRole("alert")).not.toHaveLength(0);
  });
  it("shows a redacted document with identity only", async () => {
    const redacted = s51Document();
    const doc = redacted.document;
    redacted.query_identity = s51Ids.redacted;
    doc.display = {
      state: "REDACTED",
      reason: "RIGHTS_EXPIRED",
      purpose: doc.display.purpose,
      fields: [],
      valid_until: doc.display.valid_until,
      may_redistribute: false,
    };
    doc.content = null;
    doc.evidence = [];
    doc.stages = {
      A05: { status: "SUCCEEDED", reason: null, result: null },
      A06: {
        status: "SKIPPED",
        reason: "A05_DID_NOT_FORWARD_RELEVANT",
        result: null,
      },
      A08: {
        status: "SKIPPED",
        reason: "A05_DID_NOT_FORWARD_RELEVANT",
        result: null,
      },
    };
    delete doc.identity.source_name;
    serveFixtures(s51Overview(), redacted);
    mount();
    await userEvent.click(
      await screen.findByRole("button", { name: "Abrir fixture-off-003" }),
    );
    expect(
      await screen.findByText(/Conteúdo e resultados derivados redigidos/),
    ).toBeTruthy();
    expect(
      screen.queryByRole("region", { name: "Texto preparado do documento" }),
    ).toBeNull();
    expect(screen.queryByText("Direitos e atribuição")).toBeNull();
  });
});

describe("S51 original source link (D3-F1)", () => {
  async function openRelevant(doc: ReturnType<typeof s51Document>) {
    serveFixtures(s51Overview(), doc);
    mount();
    await userEvent.click(
      await screen.findByRole("button", { name: "Abrir fixture-sci-001" }),
    );
    await screen.findByRole("heading", {
      name: "Authored resistance fixture",
      level: 2,
    });
  }
  it("links the recorded original publication in a new tab when allowed", async () => {
    const doc = s51Document();
    doc.document.identity.original_url = "https://example.org/article/1";
    await openRelevant(doc);
    const link = screen.getByRole("link", {
      name: /Abrir publicação original/,
    });
    expect(link.getAttribute("href")).toBe("https://example.org/article/1");
    expect(link.getAttribute("target")).toBe("_blank");
    expect(link.getAttribute("rel")).toBe("noopener noreferrer");
    expect(screen.getByText("Fonte original")).toBeTruthy();
  });
  it("omits the link when the URL is absent or not a safe http(s) URL", async () => {
    for (const unsafe of [
      undefined,
      "javascript:alert(1)",
      "data:text/html,x",
      "https://user:pw@example.org/",
      "/relative/path",
    ]) {
      const doc = s51Document();
      if (unsafe !== undefined) doc.document.identity.original_url = unsafe;
      await openRelevant(doc);
      expect(
        screen.queryByRole("link", { name: /publicação original/ }),
      ).toBeNull();
      expect(screen.queryByText("Fonte original")).toBeNull();
      cleanup();
      vi.unstubAllGlobals();
    }
  });
  it("rejects a redacted detail that carries an original URL", () => {
    const doc = s51Document();
    doc.document.display = {
      state: "REDACTED",
      reason: "RIGHTS_EXPIRED",
      purpose: doc.document.display.purpose,
      fields: [],
      valid_until: doc.document.display.valid_until,
      may_redistribute: false,
    };
    doc.document.content = null;
    doc.document.evidence = [];
    doc.document.stages = {
      A05: { status: "SUCCEEDED", reason: null, result: null },
      A06: {
        status: "SKIPPED",
        reason: "A05_DID_NOT_FORWARD_RELEVANT",
        result: null,
      },
      A08: {
        status: "SKIPPED",
        reason: "A05_DID_NOT_FORWARD_RELEVANT",
        result: null,
      },
    };
    delete doc.document.identity.source_name;
    expect(s51DocumentSchema.safeParse(doc).success).toBe(true);
    doc.document.identity.original_url = "https://example.org/article/1";
    expect(s51DocumentSchema.safeParse(doc).success).toBe(false);
  });
});

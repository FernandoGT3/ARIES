import { describe, expect, it, vi } from "vitest";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { QueryClientProvider } from "@tanstack/react-query";
import { App } from "../src/app/App";
import { createQueryClient } from "../src/app/context";
import type { S50Document, S50Overview } from "../src/services/s50-contracts";
import { queryIdentity, s50Document, s50Overview } from "./s50-fixtures";

function mount() {
  const client = createQueryClient();
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={["/s50"]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return client;
}
function serve(overview: S50Overview, doc: S50Document) {
  vi.stubGlobal(
    "fetch",
    vi.fn((url: string) =>
      Promise.resolve(
        new Response(
          JSON.stringify(url.includes("s50/document") ? doc : overview),
        ),
      ),
    ),
  );
}
function mockS50(redacted = false) {
  serve(s50Overview("PROSPECTIVE_BATCH", redacted), s50Document(redacted));
}
/** Três itens autorais com classificações, estados e A09 distintos. */
function mixedOverview(): S50Overview {
  const base = s50Overview();
  const [first] = base.items;
  const items: S50Overview["items"] = [
    first!,
    {
      ...first!,
      query_identity: "a".repeat(64),
      document_id: "author-fixture-2",
      status: "FAILED",
      classification: {
        status: "SUCCEEDED",
        decision: "classified",
        label: "irrelevant",
      },
      a09: { score: 0, alert_authorized: false, state: "S34_COMPATIBLE" },
    },
    {
      ...first!,
      query_identity: "b".repeat(64),
      document_id: "author-fixture-3",
      status: "COMPLETE",
      classification: { status: "ABSTAINED", decision: "abstained" },
      a09: { score: null, alert_authorized: false, state: "ABSTAINED" },
    },
  ];
  return {
    ...base,
    batch: {
      ...base.batch,
      counts: { COMPLETE: 2, FAILED: 1 },
      documents: items.length,
    },
    items,
  };
}
async function openFixture() {
  await screen.findByText("author-fixture-1");
  await userEvent.click(
    screen.getByRole("button", { name: "Abrir author-fixture-1" }),
  );
  return screen.findByRole("heading", { level: 2, name: "author-fixture-1" });
}

describe("S50-A read-only results", () => {
  it("navigates to the overview and renders allowed detail, evidence, RAG and A09", async () => {
    mockS50();
    mount();
    expect(
      await screen.findByRole("heading", { name: "Resultados persistidos" }),
    ).toBeTruthy();
    await openFixture();
    expect(
      screen.getByRole("heading", { level: 3, name: "Classificação" }),
    ).toBeTruthy();
    // UX-02: o trecho aparece na lista (prévia) e no inspetor selecionado.
    const inspector = screen.getByRole("region", {
      name: "Inspetor de evidência",
    });
    expect(
      within(inspector).getByText("Resistance was not detected"),
    ).toBeTruthy();
    // Valor de qualificador sem tradução continua visível como código.
    expect(
      within(inspector).getByText(/Negação: valor não traduzido/),
    ).toBeTruthy();
    expect(within(inspector).getAllByText("NEGATED").length).toBeGreaterThan(0);
    // UX-03: o painel RAG virou matriz por agente + explorador; a intenção
    // (lista presente, lista vazia e campo ausente distintos) é preservada.
    expect(screen.getAllByText(/chunk-authored-1/).length).toBeGreaterThan(0);
    const a05 = within(screen.getByRole("article", { name: /Classificação/ }));
    const cell = (label: string) =>
      a05.getByText(label).nextElementSibling?.textContent;
    expect(cell("Incluída no contexto")).toMatch(/^1 referência/);
    expect(cell("Enviada ao endpoint")).toBe("Nenhuma (lista vazia)");
    // `cited` ausente no contrato não vira zero.
    expect(cell("Citada na resposta")).toBe("Não informado");
    expect(screen.getByText("alert_authorized=false")).toBeTruthy();
    expect(screen.getAllByText("NOT_PERFORMED").length).toBeGreaterThan(0);
    expect(
      screen.getAllByText("Avaliação científica não realizada").length,
    ).toBeGreaterThan(0);
  });
  it("moves focus to the opened document and back to its row on return", async () => {
    mockS50();
    mount();
    const source = await screen.findByRole("radio", {
      name: /Lote prospectivo governado/,
    });
    source.focus();
    expect(document.activeElement).toBe(source);
    const open = await screen.findByRole("button", {
      name: "Abrir author-fixture-1",
    });
    open.focus();
    await userEvent.keyboard("{Enter}");
    const heading = await screen.findByRole("heading", {
      level: 2,
      name: "author-fixture-1",
    });
    await waitFor(() => expect(document.activeElement).toBe(heading));
    expect(open.closest("tr")?.getAttribute("aria-current")).toBe("true");
    expect(open.textContent).toContain("Aberto");
    screen.getByRole("button", { name: "Voltar à lista" }).focus();
    await userEvent.keyboard("{Enter}");
    await waitFor(() =>
      expect(
        screen.queryByRole("heading", { level: 2, name: "author-fixture-1" }),
      ).toBeNull(),
    );
    expect(document.activeElement).toBe(
      screen.getByRole("button", { name: "Abrir author-fixture-1" }),
    );
  });
  it("shows redaction and never renders protected result content", async () => {
    mockS50(true);
    mount();
    await screen.findByText("Redigido");
    await openFixture();
    expect(
      screen.getByText("Conteúdo redigido pelos direitos de exibição."),
    ).toBeTruthy();
    expect(screen.queryByText("Resistance was not detected")).toBeNull();
    expect(
      screen.getAllByText(
        "Resultado protegido: conteúdo redigido pelos direitos de exibição.",
      ),
    ).toHaveLength(3);
    expect(
      screen.getByText("Evidências redigidas pelos direitos de exibição."),
    ).toBeTruthy();
  });
  it("keeps abstention, invalid response and skipped stages distinct", async () => {
    const doc = s50Document();
    doc.document.processing.agents.classification.result = {
      decision: "abstained",
      label: null,
      reason_code: "INSUFFICIENT_EVIDENCE",
    };
    doc.document.processing.agents.extraction = {
      status: "INVALID_RESPONSE",
      error: "INVALID_RESPONSE",
      result: null,
    };
    doc.document.processing.agents.summarization = {
      status: "SKIPPED",
      error: null,
      result: null,
    };
    serve(s50Overview(), doc);
    mount();
    await openFixture();
    const detail = screen.getByRole("region", { name: "author-fixture-1" });
    expect(within(detail).getAllByText("Abstenção").length).toBeGreaterThan(0);
    expect(within(detail).queryByText("Irrelevante")).toBeNull();
    expect(within(detail).getByText("Resposta inválida")).toBeTruthy();
    expect(
      within(detail).getByText(/Resposta rejeitada pelo validador/),
    ).toBeTruthy();
    expect(within(detail).getByText("Não executada")).toBeTruthy();
    expect(within(detail).getByText(/Não é falha operacional/)).toBeTruthy();
    expect(within(detail).getByText("INSUFFICIENT_EVIDENCE")).toBeTruthy();
    expect(within(detail).getAllByText("SKIPPED").length).toBeGreaterThan(0);
  });
  it("never replaces absent optional fields by zero or a negative answer", async () => {
    const doc = s50Document();
    doc.document.processing.agents.extraction.result = { state: "x" };
    doc.document.rag.agents = { extraction: {} };
    serve(s50Overview(), doc);
    mount();
    await openFixture();
    expect(screen.getByText(/Menções textuais/).nextSibling?.textContent).toBe(
      "não informado",
    );
    // UX-03: agente presente sem campos → cada observação "Não informado".
    const a06 = within(screen.getByRole("article", { name: /Extração/ }));
    for (const label of [
      "Incluída no contexto",
      "Enviada ao endpoint",
      "Citada na resposta",
    ])
      expect(a06.getByText(label).nextElementSibling?.textContent).toBe(
        "Não informado",
      );
    expect(a06.getByText("Consumo não informado")).toBeTruthy();
    expect(a06.getByText("Não informada")).toBeTruthy();
    expect(screen.queryByText(/0 menções/)).toBeNull();
  });
  it("summarizes the batch from returned fields only", async () => {
    serve(mixedOverview(), s50Document());
    mount();
    await screen.findByText("author-fixture-3");
    expect(screen.getAllByText("Execução simulada").length).toBeGreaterThan(0);
    expect(screen.queryByText(/LIVE/)).toBeNull();
    const review = screen
      .getByText("Revisão humana indicada")
      .closest("div")!.parentElement!;
    expect(within(review).getByText("1")).toBeTruthy();
    const priority = screen.getByRole("figure", {
      name: /Prioridade consultiva A09/,
    });
    const nulls = within(priority).getByText("Não calculada (score nulo)");
    expect(nulls.nextSibling?.textContent).toBe("2");
    expect(
      within(priority).getByText("Prioridade 0").nextSibling?.textContent,
    ).toBe("1");
    const rows = screen.getAllByRole("row");
    expect(within(rows[3]!).getByText("Abstenção")).toBeTruthy();
    expect(within(rows[3]!).getByText("Prioridade não calculada")).toBeTruthy();
    expect(within(rows[2]!).getByText("Prioridade 0")).toBeTruthy();
    expect(within(rows[2]!).getByText("Falhou")).toBeTruthy();
  });
  it("filters and searches only within the loaded batch", async () => {
    serve(mixedOverview(), s50Document());
    mount();
    await screen.findByText("author-fixture-3");
    expect(screen.getByText(/Mostrando 3 de 3 documentos/)).toBeTruthy();
    await userEvent.type(
      screen.getByRole("searchbox", { name: "Buscar neste lote" }),
      "fixture-2",
    );
    expect(screen.getByText(/Mostrando 1 de 3 documentos/)).toBeTruthy();
    expect(screen.queryByText("author-fixture-1")).toBeNull();
    await userEvent.click(
      screen.getByRole("button", { name: "Limpar filtros" }),
    );
    await userEvent.selectOptions(
      screen.getByRole("combobox", { name: "Classificação" }),
      "abstained",
    );
    expect(screen.getByText("author-fixture-3")).toBeTruthy();
    expect(screen.queryByText("author-fixture-2")).toBeNull();
    await userEvent.selectOptions(
      screen.getByRole("combobox", { name: "Processamento" }),
      "FAILED",
    );
    expect(
      screen.getByText("Nenhum documento corresponde aos filtros"),
    ).toBeTruthy();
  });
  it("cancels the old source and removes its cached data", async () => {
    let finish: (value: Response) => void = () => undefined;
    let oldSignal: AbortSignal | undefined;
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string, options: RequestInit) => {
        if (url.includes("PROSPECTIVE_BATCH")) {
          oldSignal = options.signal ?? undefined;
          return new Promise<Response>((resolve) => {
            finish = resolve;
          });
        }
        return Promise.resolve(
          new Response(JSON.stringify(s50Overview("FUNCTIONAL_BATCH"))),
        );
      }),
    );
    const client = mount();
    expect(await screen.findByRole("status")).toBeTruthy();
    await userEvent.click(
      screen.getByRole("radio", { name: /Lote funcional offline/ }),
    );
    expect(await screen.findByText("author-fixture-1")).toBeTruthy();
    expect(oldSignal?.aborted).toBe(true);
    expect(
      client.getQueryData(["s50", "PROSPECTIVE_BATCH", "overview"]),
    ).toBeUndefined();
    finish(new Response(JSON.stringify(s50Overview())));
  });
  it("discards the open document when the source changes", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string) =>
        Promise.resolve(
          new Response(
            JSON.stringify(
              url.includes("s50/document")
                ? s50Document()
                : s50Overview(
                    url.includes("FUNCTIONAL")
                      ? "FUNCTIONAL_BATCH"
                      : "PROSPECTIVE_BATCH",
                  ),
            ),
          ),
        ),
      ),
    );
    const client = mount();
    await openFixture();
    await userEvent.click(
      screen.getByRole("radio", { name: /Lote funcional offline/ }),
    );
    await screen.findByText("author-fixture-1");
    expect(
      screen.queryByRole("heading", { level: 2, name: "author-fixture-1" }),
    ).toBeNull();
    expect(
      client.getQueryData([
        "s50",
        "PROSPECTIVE_BATCH",
        "document",
        queryIdentity,
      ]),
    ).toBeUndefined();
  });
  it("replaces all S50 content with a sanitized backend failure", async () => {
    const fetcher = vi
      .fn()
      .mockResolvedValueOnce(new Response(JSON.stringify(s50Overview())))
      .mockResolvedValue(new Response("private path", { status: 409 }));
    vi.stubGlobal("fetch", fetcher);
    mount();
    await screen.findByText("author-fixture-1");
    await userEvent.click(
      screen.getByRole("button", { name: "Abrir author-fixture-1" }),
    );
    expect(await screen.findByRole("alert")).toBeTruthy();
    expect(screen.queryByText("private path")).toBeNull();
    await waitFor(() =>
      expect(screen.queryByText("author-fixture-1")).toBeNull(),
    );
  });
  it("preserves the historical S35/S37 source selector outside S50-A", async () => {
    mockS50();
    mount();
    expect(
      screen.queryByRole("combobox", { name: "Origem dos resultados" }),
    ).toBeNull();
    await userEvent.click(screen.getByRole("link", { name: "Visão geral" }));
    expect(
      screen.getByRole("combobox", { name: "Origem dos resultados" }),
    ).toBeTruthy();
  });
});

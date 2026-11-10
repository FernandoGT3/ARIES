import { describe, expect, it, vi } from "vitest";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { QueryClientProvider } from "@tanstack/react-query";
import { App } from "../src/app/App";
import { createQueryClient } from "../src/app/context";
import type { S50Document, S50Overview } from "../src/services/s50-contracts";
import { queryIdentity, s50Document, s50Overview } from "./s50-fixtures";

const H = (c: string) => c.repeat(64);
type Rag = S50Document["document"]["rag"];

/** Metadados RAG autorais: vínculos explícitos, ausentes e sem tipo. */
function ragFixture(): Rag {
  return {
    retrieval_status: "SUCCEEDED",
    retrieval_sha256: H("4"),
    hits: [
      {
        chunk_id: H("a"),
        prepared_id: "prep-1",
        content_sha256: H("1"),
        rank: 1,
        score: 0.8123,
      },
      { chunk_id: H("b"), content_sha256: H("2"), rank: 2, score: 0.7 },
      { chunk_id: H("c"), content_sha256: H("3"), rank: 3, score: 0.61 },
    ],
    agents: {
      classification: {
        included: [
          { id: H("a"), sha256: H("d") },
          { id: H("b"), sha256: H("e") },
        ],
        sent: [],
        cited: [{ id: H("a"), sha256: H("d") }],
        accessed: "NOT_OBSERVED",
        retrieval_consumed: false,
        citation_provenance: "SIMULATED",
        contract_validated: true,
      },
      extraction: {
        included: [{ id: H("f"), sha256: H("9") }],
        cited: ["loose-reference"],
        contract_validated: false,
      },
    },
  };
}
function documentWith(rag: Rag, redacted = false): S50Document {
  const value = s50Document(redacted);
  value.document.rag = rag;
  return value;
}
function serve(doc: S50Document, overview: S50Overview = s50Overview()) {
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
async function mountAndOpen() {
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
}
const panel = () =>
  within(
    screen
      .getByRole("heading", { name: "Contexto recuperado (RAG)" })
      .closest("section")!,
  );
const card = (name: RegExp) => within(screen.getByRole("article", { name }));
const cell = (scope: ReturnType<typeof card>, label: string) =>
  scope.getByText(label).nextElementSibling?.textContent;
const inspector = () =>
  within(screen.getByRole("region", { name: "Inspetor de referência RAG" }));
const list = () =>
  within(screen.getByRole("list", { name: "Lista de referências RAG" }));

describe("UX-03 RAG overview and per-agent trace", () => {
  it("summarizes retrieval from returned fields only", async () => {
    serve(documentWith(ragFixture()));
    await mountAndOpen();
    const rag = panel();
    expect(rag.getByText("Recuperação concluída")).toBeTruthy();
    const fact = (label: RegExp) =>
      rag.getByText(label).closest("div")!.querySelector("dd")!.textContent;
    expect(fact(/trechos recuperados/)).toBe("3");
    expect(fact(/trechos com observação de agente/)).toBe("2");
    expect(fact(/de 3 agentes com observação/)).toBe("2");
    expect(fact(/referências sem associação/)).toBe("2");
    expect(rag.getByText("execução simulada")).toBeTruthy();
    expect(
      rag.getByText(/não documentos científicos independentes/),
    ).toBeTruthy();
  });
  it("keeps inclusion, sending, consumption and citation distinct per agent", async () => {
    serve(documentWith(ragFixture()));
    await mountAndOpen();
    const a05 = card(/Classificação/);
    expect(cell(a05, "Incluída no contexto")).toBe(
      "2 referênciastodas associadas a trechos",
    );
    expect(cell(a05, "Enviada ao endpoint")).toBe("Nenhuma (lista vazia)");
    expect(cell(a05, "Citada na resposta")).toMatch(/^1 referência/);
    expect(a05.getByText("Consumo não registrado")).toBeTruthy();
    expect(a05.getByText("Contrato validado")).toBeTruthy();
    expect(
      a05.getByText("Acesso ao texto não observado nesta projeção"),
    ).toBeTruthy();
    const a06 = card(/Extração/);
    expect(cell(a06, "Incluída no contexto")).toBe(
      "1 referência0 associadas a trechos",
    );
    expect(cell(a06, "Enviada ao endpoint")).toBe("Não informado");
    expect(a06.getByText("Consumo não informado")).toBeTruthy();
    expect(a06.getByText("Contrato não validado")).toBeTruthy();
    const a08 = card(/Sumarização/);
    expect(a08.getByText("Sem observação registrada")).toBeTruthy();
    expect(a08.getAllByText("Não observado")).toHaveLength(7);
    expect(a08.queryByRole("button")).toBeNull();
  });
  it.each([
    ["FAILED", "Recuperação falhou"],
    ["SKIPPED", "Recuperação não executada"],
  ])(
    "translates retrieval %s without inventing hits",
    async (status, label) => {
      serve(documentWith({ retrieval_status: status, hits: [], agents: {} }));
      await mountAndOpen();
      expect(panel().getByText(label)).toBeTruthy();
      expect(
        panel().getByText(/Ausência de contexto não indica ausência/),
      ).toBeTruthy();
    },
  );
  it("separates a successful retrieval with zero hits from missing metadata", async () => {
    serve(
      documentWith({ retrieval_status: "SUCCEEDED", hits: [], agents: {} }),
    );
    await mountAndOpen();
    expect(panel().getByText(/concluída sem retornar trechos/)).toBeTruthy();
  });
  it("reports missing retrieval metadata as not returned", async () => {
    serve(documentWith({ hits: [], agents: {} }));
    await mountAndOpen();
    expect(panel().getByText("Recuperação não informada")).toBeTruthy();
    expect(
      panel().getByText(/Nenhum metadado de recuperação foi retornado/),
    ).toBeTruthy();
  });
});

describe("UX-03 RAG explorer", () => {
  it("inspects a hit with explicit observations and no chunk text", async () => {
    serve(documentWith(ragFixture()));
    await mountAndOpen();
    const view = inspector();
    expect(view.getByRole("heading", { level: 3 }).textContent).toContain(
      "Trecho no rank 1",
    );
    expect(view.getByText(H("a"))).toBeTruthy();
    expect(view.getByText("prep-1")).toBeTruthy();
    expect(view.getByText(/não é confiança, probabilidade/)).toBeTruthy();
    expect(view.getByText(/O texto do trecho não é exposto/)).toBeTruthy();
    const row = within(
      view.getByRole("button", { name: /Classificação/ }).closest("tr")!,
    );
    expect(row.getAllByText("Registrada")).toHaveLength(2); // incluída e citada
    expect(row.getByText("Não registrada")).toBeTruthy(); // enviada
    expect(
      view.getByText(/não é atribuído a trechos específicos/),
    ).toBeTruthy();
  });
  it("shows an unlinked hit and unmatched references conservatively", async () => {
    serve(documentWith(ragFixture()));
    await mountAndOpen();
    await userEvent.click(list().getAllByRole("button")[2]!);
    expect(
      inspector().getByText(
        "Nenhuma observação de agente foi associada explicitamente a este trecho.",
      ),
    ).toBeTruthy();
    await userEvent.click(list().getAllByRole("button")[3]!);
    expect(
      inspector().getByText(
        /Não foi possível estabelecer uma associação inequívoca/,
      ),
    ).toBeTruthy();
    expect(
      inspector().getByText("Nenhum trecho recuperado com esta identidade"),
    ).toBeTruthy();
    await userEvent.click(list().getAllByRole("button")[4]!);
    expect(inspector().getByText(/Texto sem tipo/)).toBeTruthy();
    expect(inspector().getByText("loose-reference")).toBeTruthy();
  });
  it("navigates from an agent card to its references and back", async () => {
    serve(documentWith(ragFixture()));
    await mountAndOpen();
    const trigger = card(/Classificação/).getByRole("button", {
      name: "Ver referências",
    });
    await userEvent.click(trigger);
    const heading = screen.getByRole("heading", { name: "Referências" });
    await waitFor(() => expect(document.activeElement).toBe(heading));
    expect(
      panel().getByText(/Mostrando 2 de 5 itens · Classificação/),
    ).toBeTruthy();
    await userEvent.click(
      panel().getByRole("button", { name: "Voltar às observações por agente" }),
    );
    expect(document.activeElement).toBe(trigger);
  });
  it("filters by agent, observation and association", async () => {
    serve(documentWith(ragFixture()));
    await mountAndOpen();
    const rag = panel();
    await userEvent.selectOptions(rag.getByLabelText("Associação"), "unlinked");
    expect(rag.getByText(/Mostrando 3 de 5 itens/)).toBeTruthy();
    await userEvent.selectOptions(rag.getByLabelText("Associação"), "all");
    await userEvent.selectOptions(rag.getByLabelText("Observação"), "cited");
    expect(rag.getByText(/Mostrando 2 de 5 itens/)).toBeTruthy();
    await userEvent.click(rag.getByRole("button", { name: "A06" }));
    expect(rag.getByText(/Mostrando 1 de 5 itens/)).toBeTruthy();
    await userEvent.click(rag.getByRole("button", { name: "Limpar filtros" }));
    expect(rag.getByText(/Mostrando 5 de 5 itens/)).toBeTruthy();
  });
  it("keeps every item reachable by keyboard and marks the selection in text", async () => {
    serve(documentWith(ragFixture()));
    await mountAndOpen();
    const second = list().getAllByRole("button")[1]!;
    second.focus();
    await userEvent.keyboard("{Enter}");
    expect(second.getAttribute("aria-pressed")).toBe("true");
    expect(second.textContent).toContain("selecionado");
    expect(
      inspector().getByRole("heading", { level: 3 }).textContent,
    ).toContain("Trecho no rank 2");
  });
  it("represents duplicated chunk ids as ambiguous instead of choosing", async () => {
    const rag = ragFixture();
    rag.hits = [
      { chunk_id: H("a"), rank: 1 },
      { chunk_id: H("a"), rank: 2 },
    ];
    serve(documentWith(rag));
    await mountAndOpen();
    expect(list().getAllByText(/identificador repetido/)).toHaveLength(2);
    expect(
      inspector().getByText(/mesmo chunk_id aparece em mais de um trecho/),
    ).toBeTruthy();
    expect(
      list().getAllByText(/Identidade repetida entre trechos/).length,
    ).toBeGreaterThan(0);
  });
  it("shows only metadata for redacted documents", async () => {
    serve(documentWith(ragFixture(), true), s50Overview(undefined, true));
    await mountAndOpen();
    expect(
      panel().getByText(/estes metadados não permitem reconstruir o conteúdo/),
    ).toBeTruthy();
    expect(screen.queryByText("Resistance was not detected")).toBeNull();
    expect(document.querySelector('a[href*="chunk"]')).toBeNull();
  });
  it("resets the RAG inspection when another document is opened", async () => {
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
    const second = documentWith({
      retrieval_status: "SUCCEEDED",
      hits: [{ chunk_id: "chunk-second", rank: 7 }],
      agents: {},
    });
    second.query_identity = other;
    second.document.identity.document_id = "author-fixture-2";
    const docs: Record<string, S50Document> = {
      [queryIdentity]: documentWith(ragFixture()),
      [other]: second,
    };
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string) => {
        const id = new URL(url, "http://local").searchParams.get("id");
        return Promise.resolve(
          new Response(
            JSON.stringify(url.includes("s50/document") ? docs[id!] : overview),
          ),
        );
      }),
    );
    await mountAndOpen();
    await userEvent.click(list().getAllByRole("button")[1]!);
    await userEvent.click(
      screen.getByRole("button", { name: "Abrir author-fixture-2" }),
    );
    await screen.findByRole("heading", { level: 2, name: "author-fixture-2" });
    expect(
      inspector().getByRole("heading", { level: 3 }).textContent,
    ).toContain("Trecho no rank 7");
    expect(screen.queryByText(H("a"))).toBeNull();
  });
});

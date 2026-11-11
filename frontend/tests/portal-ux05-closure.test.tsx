import { describe, expect, it, vi } from "vitest";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { QueryClientProvider } from "@tanstack/react-query";
import { App } from "../src/app/App";
import { createQueryClient } from "../src/app/context";
import type {
  DocumentResponse,
  EvidenceResponse,
} from "../src/services/contracts";
import { EvidenceView } from "../src/components/EvidenceView";
import { document, item, overview } from "./fixtures";

/**
 * Fechamento UX-05: páginas históricas com rótulos legíveis e códigos
 * auditáveis, tabelas preparadas para o modo cartão e inspetor traduzido.
 * O comportamento de layout é medido em navegador real (`npm run
 * test:layout`); aqui ficam a semântica e a estrutura que o sustentam.
 */
function evidence(stage = "classification"): EvidenceResponse {
  return {
    presentation_version: "functional-demo-integration-v1",
    bundle_kind: "PROSPECTIVE_S37",
    query_identity: item().query_identity,
    document_id: item().document_id,
    document_version: "test-v1",
    prepared_id: "prepared-fixture",
    stage: stage as EvidenceResponse["stage"],
    coordinate_system: "PREPARED_UNICODE_CODEPOINTS_HALF_OPEN",
    evidence: { field: "prepared_text", start: 0, end: 5 },
    text: "Texto",
  };
}
function withMention(): DocumentResponse {
  const doc = document();
  doc.analysis.stages.extraction.result!.mentions = [
    {
      text: "Texto",
      category: "resistance",
      evidence: { field: "prepared_text", start: 0, end: 5 },
    },
  ];
  doc.analysis.stages.extraction.result!.state = "SUPPORTED_EXTRACTION";
  return doc;
}
function mount(path: string, detail: DocumentResponse = document()) {
  vi.stubGlobal(
    "fetch",
    vi.fn((url: string) => {
      const u = new URL(url, "http://127.0.0.1");
      const body = u.pathname.endsWith("overview")
        ? overview()
        : u.pathname.endsWith("document")
          ? detail
          : evidence(u.searchParams.get("stage") ?? "classification");
      return Promise.resolve(new Response(JSON.stringify(body)));
    }),
  );
  render(
    <QueryClientProvider client={createQueryClient()}>
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("UX-05 closure: historical pages", () => {
  it("labels evidence cards in Portuguese and keeps the original codes", async () => {
    mount("/evidence", withMention());
    await userEvent.click(
      await screen.findByRole("button", { name: "Carregar referências" }),
    );
    await userEvent.click(
      await screen.findByRole("button", { name: /Carregar até 8 trechos/ }),
    );
    await screen.findByRole("button", { name: "Inspecionar trecho 1" });
    const cards = document_cards();
    const mention = cards.find((card) => within(card).queryByText("Menção"))!;
    expect(within(mention).getByText("Resistência")).toBeTruthy();
    expect(within(mention).getByText("mentions · resistance")).toBeTruthy();
    expect(screen.queryByText(/SUCCEEDED/)).toBeNull();
    const stage = screen.getByLabelText("Etapa da evidência");
    expect(
      within(stage)
        .getByRole("option", { name: "Menção" })
        .getAttribute("value"),
    ).toBe("mentions");
    expect(
      screen.getByRole("region", { name: "Filtros do recorte" }),
    ).toBeTruthy();
  });
  it("prepares the documents table for card mode without a scroll region", async () => {
    mount("/documents");
    const table = await screen.findByRole("table", {
      name: "Documentos da origem consultada",
    });
    const cells = within(table).getAllByRole("cell");
    expect(cells.map((cell) => cell.getAttribute("data-label"))).toEqual([
      null,
      "Classificação",
      "Processamento",
      "Prioridade",
    ]);
    expect(table.closest(".table-wrap")?.hasAttribute("tabindex")).toBe(false);
  });
  it("labels each stage count for card mode on the overview", async () => {
    mount("/");
    const table = await screen.findByRole("table", {
      name: /Documentos por estado em cada etapa/,
    });
    const labels = within(table)
      .getAllByRole("cell")
      .slice(0, 3)
      .map((cell) => cell.getAttribute("data-label"));
    expect(labels).toEqual(["Concluída", "Falhou", "Não executada"]);
  });
  it("translates run distributions while keeping the codes", async () => {
    mount("/runs");
    const classification = await screen.findByRole("figure", {
      name: /Classificação · base/,
    });
    expect(within(classification).getByText("Relevante")).toBeTruthy();
    expect(within(classification).getByText("relevant")).toBeTruthy();
    const priorities = screen.getByRole("figure", {
      name: /Prioridades ordinais · base/,
    });
    expect(within(priorities).getByText("Prioridade 1")).toBeTruthy();
  });
  it("translates mention categories and extraction state in the detail", async () => {
    mount("/documents/selection-fixture-v1", withMention());
    const chip = await screen.findByRole("button", { name: /Resistência/ });
    expect(within(chip).getByText("resistance")).toBeTruthy();
    expect(screen.getByText(/Menções ou eventos suportados/)).toBeTruthy();
    expect(screen.getAllByText("SUPPORTED_EXTRACTION").length).toBeGreaterThan(
      0,
    );
  });
});

describe("UX-05 closure: evidence inspector", () => {
  it("shows readable labels next to the original codes", () => {
    render(
      <MemoryRouter>
        <EvidenceView
          data={{
            ...evidence("mentions"),
            qualifiers: { negation: "explicit" },
            used_by_priority: true,
          }}
        />
      </MemoryRouter>,
    );
    expect(screen.getByText(/TRECHO LITERAL · texto preparado/)).toBeTruthy();
    expect(screen.getByText(/Origem: Prospectivo · S37-P/)).toBeTruthy();
    expect(screen.getByText("Negação")).toBeTruthy();
    expect(screen.getByText(/negação explícita no texto/)).toBeTruthy();
    expect(screen.getByText("explicit")).toBeTruthy();
    expect(screen.getByText("Identificador da preparação")).toBeTruthy();
    expect(screen.getByText("Sim, usado pela prioridade")).toBeTruthy();
    expect(screen.queryByText("Prepared ID")).toBeNull();
  });
});

function document_cards() {
  return [...window.document.querySelectorAll<HTMLElement>(".evidence-card")];
}

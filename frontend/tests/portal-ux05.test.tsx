import { describe, expect, it, vi } from "vitest";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { QueryClientProvider } from "@tanstack/react-query";
import { App } from "../src/app/App";
import { createQueryClient } from "../src/app/context";
import { locate } from "../src/app/Layout";
import { document as s38Document, overview } from "./fixtures";
import { s50Document, s50Overview } from "./s50-fixtures";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

/**
 * Último valor de `property` em regras de topo (fora de @media) cujo seletor
 * inclui exatamente `selector`. O jsdom não calcula layout; estas asserções
 * fixam as regras que impedem o overflow medido no navegador (doc UX-05 §9).
 */
const theme = readFileSync(
  resolve(__dirname, "../src/styles/theme.css"),
  "utf8",
);
function declared(selector: string, property: string) {
  let value: string | undefined;
  const css = theme.replace(/\/\*[\s\S]*?\*\//g, "");
  for (const [, selectors, body] of css.matchAll(
    /^([^\s@}][^{]*)\{([^}]*)\}/gm,
  ))
    if (selectors!.split(",").some((item) => item.trim() === selector))
      for (const [, name, found] of body!.matchAll(/([\w-]+)\s*:\s*([^;]+);/g))
        if (name === property) value = found!.trim();
  return value;
}

/** Roteia S38 e S50 pelas URLs reais, com fixtures autorais dos testes. */
function serve(redacted = false) {
  const fetcher = vi.fn((url: string) => {
    const body = url.includes("/s50/document")
      ? s50Document(redacted)
      : url.includes("/s50/overview")
        ? s50Overview("PROSPECTIVE_BATCH", redacted)
        : url.includes("/document?")
          ? s38Document()
          : overview();
    return Promise.resolve(new Response(JSON.stringify(body)));
  });
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
}
function mount(path: string) {
  render(
    <QueryClientProvider client={createQueryClient()}>
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}
const sidebar = () =>
  within(
    screen.getAllByRole("navigation", { name: "Navegação principal" })[0]!,
  );

describe("UX-05A global navigation", () => {
  it("groups pages by area and contract and marks the current page", async () => {
    serve();
    mount("/triage");
    const nav = sidebar();
    const documental = nav.getByRole("group", { name: /Consulta documental/ });
    expect(
      within(documental)
        .getAllByRole("link")
        .map((link) => link.textContent),
    ).toEqual([
      "Visão geral",
      "Documentos",
      "Evidências",
      "Triagem",
      "Execuções",
    ]);
    expect(within(documental).getByText("S35/S37")).toBeTruthy();
    const persisted = nav.getByRole("group", {
      name: /Resultados persistidos/,
    });
    expect(within(persisted).getByText("S50")).toBeTruthy();
    expect(
      within(persisted).getByRole("link", { name: "Lotes e revisão" }),
    ).toBeTruthy();
    expect(nav.getByRole("group", { name: "Plataforma" })).toBeTruthy();
    expect(
      nav.getByRole("link", { name: "Triagem" }).getAttribute("aria-current"),
    ).toBe("page");
  });
  it.each([
    ["/", true],
    ["/documents", true],
    ["/documents/selection-fixture-v1", true],
    ["/evidence", true],
    ["/triage", true],
    ["/runs", true],
    ["/s50", false],
    ["/experiments", false],
    ["/settings", false],
    ["/rota-inexistente", false],
  ])("shows the S35/S37 origin selector on %s: %s", async (path, visible) => {
    serve();
    mount(path);
    await waitFor(() =>
      expect(
        screen.queryByRole("combobox", { name: "Origem dos resultados" }) !==
          null,
      ).toBe(visible),
    );
  });
  it("shows a real location trail and tab title for a historical document", async () => {
    serve();
    mount("/documents/selection-fixture-v1");
    const trail = within(
      screen.getByRole("navigation", { name: "Localização" }),
    );
    expect(trail.getByText(/Consulta documental/)).toBeTruthy();
    expect(
      trail.getByRole("link", { name: "Documentos" }).getAttribute("href"),
    ).toBe("/documents");
    expect(
      trail.getByText("selection-fixture-v1").getAttribute("aria-current"),
    ).toBe("page");
    await waitFor(() =>
      expect(document.title).toBe("selection-fixture-v1 · Documento · ARIES"),
    );
    expect(
      await screen.findByRole("heading", { level: 1, name: "fixture-001" }),
    ).toBeTruthy();
  });
  it("names unknown pages explicitly", async () => {
    serve();
    mount("/rota-inexistente");
    expect(
      await screen.findByRole("heading", { name: "Página não encontrada" }),
    ).toBeTruthy();
    await waitFor(() =>
      expect(document.title).toBe("Página não encontrada · ARIES"),
    );
  });
  it("locates routes without inventing hierarchy", () => {
    expect(locate("/")?.page).toBe("Visão geral");
    expect(locate("/documents/a%20b")?.documentId).toBe("a b");
    expect(locate("/documents/%E0%A4%A")?.documentId).toBe("%E0%A4%A");
    expect(locate("/s50")?.group.id).toBe("persisted");
    expect(locate("/settingsx")).toBeNull();
  });
});

describe("UX-05A S50 section index", () => {
  async function openS50(redacted = false) {
    serve(redacted);
    mount("/s50");
    await userEvent.click(
      await screen.findByRole("button", { name: "Abrir author-fixture-1" }),
    );
    await screen.findByRole("heading", { level: 2, name: "author-fixture-1" });
    return within(
      screen.getByRole("navigation", { name: "Seções deste documento" }),
    );
  }
  it("links only to sections that exist and moves focus to the section heading", async () => {
    const index = await openS50();
    const links = index.getAllByRole("link");
    expect(links.map((link) => link.textContent)).toEqual([
      "Documento",
      "Análise e A09",
      "Achados",
      "Evidências",
      "Contexto RAG",
      "Diagnóstico",
      "Revisão",
    ]);
    for (const link of links)
      expect(
        document.getElementById(link.getAttribute("href")!.slice(1)),
      ).not.toBeNull();
    await userEvent.click(index.getByRole("link", { name: "Contexto RAG" }));
    expect(document.activeElement?.textContent).toBe(
      "Contexto recuperado (RAG)",
    );
    await userEvent.click(index.getByRole("link", { name: "Revisão" }));
    expect(document.activeElement?.textContent).toBe(
      "Revisão consultiva · S50-B",
    );
    // Sem título na seção, o foco vai ao <summary>, que continua tabulável.
    await userEvent.click(index.getByRole("link", { name: "Diagnóstico" }));
    expect(document.activeElement?.tagName).toBe("SUMMARY");
    expect(document.activeElement?.textContent).toBe(
      "Diagnóstico técnico e códigos originais",
    );
    expect(document.activeElement?.hasAttribute("tabindex")).toBe(false);
  });
  it("omits the review entry when the document is redacted", async () => {
    const index = await openS50(true);
    expect(index.queryByRole("link", { name: "Revisão" })).toBeNull();
    expect(document.getElementById("s50-sec-review")).toBeNull();
  });
});

describe("UX-05 reflow guards", () => {
  it("keeps the S50 detail column within the page while the index scrolls locally", async () => {
    // Regressão: a trilha implícita adotava o min-content do índice nowrap
    // (689 px de página em 390 px de largura).
    expect(declared(".s50-detail", "grid-template-columns")).toBe(
      "minmax(0, 1fr)",
    );
    expect(declared(".section-index ol", "overflow-x")).toBe("auto");
    expect(declared(".section-index a", "white-space")).toBe("nowrap");
    serve();
    mount("/s50");
    await userEvent.click(
      await screen.findByRole("button", { name: "Abrir author-fixture-1" }),
    );
    const index = await screen.findByRole("navigation", {
      name: "Seções deste documento",
    });
    expect(index.parentElement?.classList.contains("s50-detail")).toBe(true);
  });
  it("lets enlarged text reflow in the RAG inspector, agent cards and stage strip", () => {
    expect(declared(".rag-inspector", "grid-template-columns")).toBe(
      "minmax(0, 1fr)",
    );
    expect(declared(".inspector-relations", "container")).toBe(
      "relations / inline-size",
    );
    expect(declared(".stage-card header", "flex-wrap")).toBe("wrap");
    expect(declared(".stage-strip", "grid-template-columns")).toMatch(
      /^repeat\(auto-fit, minmax\(min\(100%, [\d.]+rem\), 1fr\)\)$/,
    );
  });
});

describe("UX-05C page harmonization", () => {
  it("scopes the dashboard to the consulted origin and points to S50 separately", async () => {
    serve();
    mount("/");
    expect(
      await screen.findByRole("heading", {
        level: 1,
        name: "Panorama da origem consultada",
      }),
    ).toBeTruthy();
    const header = screen.getByRole("heading", { level: 1 }).closest("div")!;
    expect(within(header).getByText(/não entram nestes números/)).toBeTruthy();
    expect(
      within(header)
        .getByRole("link", { name: "Lotes e revisão" })
        .getAttribute("href"),
    ).toBe("/s50");
  });
  it("translates run provenance while keeping the original codes", async () => {
    const data = overview();
    data.mode = "EXISTING_RESULTS_CONSOLIDATION";
    data.summary.scientific_evaluation = "NOT_PERFORMED";
    vi.stubGlobal(
      "fetch",
      vi.fn(() => Promise.resolve(new Response(JSON.stringify(data)))),
    );
    mount("/runs");
    expect(
      await screen.findByText("Consolidação de resultados existentes"),
    ).toBeTruthy();
    expect(screen.getByText("EXISTING_RESULTS_CONSOLIDATION")).toBeTruthy();
    expect(screen.getAllByText("PROSPECTIVE_S37").length).toBeGreaterThan(0);
    expect(screen.getByText("Avaliação científica não realizada")).toBeTruthy();
  });
  it("translates historical event qualifiers and keeps the codes", async () => {
    const doc = s38Document();
    doc.analysis.stages.extraction.result!.events = [
      {
        text: "Texto",
        event_type: "resistance_detection",
        negation: "explicit",
        uncertainty: "not_detected",
        state: "TEXTUAL_CANDIDATE_NOT_CONFIRMED",
        evidence: { field: "prepared_text", start: 0, end: 5 },
      },
    ];
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string) =>
        Promise.resolve(
          new Response(
            JSON.stringify(url.includes("/document?") ? doc : overview()),
          ),
        ),
      ),
    );
    mount("/documents/selection-fixture-v1");
    expect(
      await screen.findByText("Detecção de resistência relatada no texto"),
    ).toBeTruthy();
    const qualifiers = screen
      .getByText(/negação explícita no texto/)
      .closest("p")!;
    expect(within(qualifiers).getByText("explicit")).toBeTruthy();
    expect(within(qualifiers).getByText("not_detected")).toBeTruthy();
  });
  it("describes contracts and limits accurately in settings", async () => {
    serve();
    mount("/settings");
    expect(
      await screen.findByText("functional-demo-integration-v1"),
    ).toBeTruthy();
    expect(screen.getByText("s50-a-presentation-v1")).toBeTruthy();
    expect(
      screen.getByText(/Feedback S50-B por proxy local opcional/),
    ).toBeTruthy();
    expect(screen.queryByText(/S39-UI/)).toBeNull();
  });
  it("keeps experiments unavailable without fabricated results", async () => {
    serve();
    mount("/experiments");
    // Sem condição S51 válida, a página não exibe resultados nem contagens.
    expect(
      await screen.findByRole("heading", { name: "Consulta indisponível" }),
    ).toBeTruthy();
    expect(screen.queryByText(/S39-UI/)).toBeNull();
    expect(screen.queryByRole("table")).toBeNull();
  });
});

import { describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { QueryClientProvider } from "@tanstack/react-query";
import { App } from "../src/app/App";
import { createQueryClient } from "../src/app/context";
import { document, item, overview } from "./fixtures";

function mount(path = "/") {
  const client = createQueryClient();
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return client;
}
function mockOverview(data = overview()) {
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockImplementation(() =>
        Promise.resolve(new Response(JSON.stringify(data))),
      ),
  );
}
describe("Application navigation and states", () => {
  it("renders shell, real payload aggregates and navigation", async () => {
    mockOverview();
    mount();
    expect(
      screen.getByRole("navigation", { name: "Navegação principal" }),
    ).toBeTruthy();
    expect(await screen.findByText("Panorama da classificação")).toBeTruthy();
    await userEvent.click(screen.getByRole("link", { name: "Experimentos" }));
    expect(
      await screen.findByRole("heading", { name: "Experimentos" }),
    ).toBeTruthy();
    // A origem S38 simulada não atende o contrato S51: nada é exibido.
    expect(
      await screen.findByText(/Resposta estruturalmente inválida/),
    ).toBeTruthy();
    expect(screen.getByText("Condição experimental")).toBeTruthy();
  });
  it("shows loading while awaiting origin", () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(() => new Promise(() => undefined)),
    );
    mount();
    expect(screen.getByRole("status").textContent).toContain("Verificando");
  });
  it("shows empty source and filter-empty separately", async () => {
    mockOverview(overview([]));
    mount("/documents");
    expect(await screen.findByText("Nenhum documento disponível")).toBeTruthy();
  });
  it("filters documents and maintains explicit null score", async () => {
    mockOverview(overview([item({ score: null })]));
    mount("/documents");
    await screen.findByText("1 de 1 documentos");
    expect(screen.getByRole("cell", { name: "Indisponível" })).toBeTruthy();
    await userEvent.type(
      screen.getByRole("textbox", { name: "Buscar documentos" }),
      "no-match",
    );
    expect(
      screen.getByText("Nenhum resultado para estes filtros"),
    ).toBeTruthy();
  });
  it("changes source, clears cache, and prevents previous content from remaining", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string) =>
        Promise.resolve(
          new Response(
            JSON.stringify(
              url.includes("HISTORICAL_S35")
                ? overview([], "HISTORICAL_S35")
                : overview(),
            ),
          ),
        ),
      ),
    );
    const client = mount();
    await screen.findByText("Panorama da classificação");
    await userEvent.selectOptions(
      screen.getByRole("combobox", { name: "Origem dos resultados" }),
      "HISTORICAL_S35",
    );
    expect(await screen.findByText("Nenhum documento disponível")).toBeTruthy();
    expect(
      client.getQueryData(["PROSPECTIVE_S37", "overview"]),
    ).toBeUndefined();
    expect(
      screen.queryByText(
        "Texto autoral sobre vigilância para teste de interface.",
      ),
    ).toBeNull();
  });
  it("does not display stale results after failed revalidation", async () => {
    const fetcher = vi
      .fn()
      .mockResolvedValueOnce(new Response(JSON.stringify(overview())))
      .mockResolvedValue(new Response("private diagnostics", { status: 409 }));
    vi.stubGlobal("fetch", fetcher);
    const client = mount();
    await screen.findByText("Panorama da classificação");
    await userEvent.click(
      screen.getByRole("button", { name: "Atualizar consulta" }),
    );
    expect(await screen.findByRole("alert")).toBeTruthy();
    expect(screen.queryByText("Panorama da classificação")).toBeNull();
    expect(screen.queryByText("private diagnostics")).toBeNull();
    expect(
      client.getQueryData(["PROSPECTIVE_S37", "overview"]),
    ).toBeUndefined();
  });
  it("renders untrusted document strings as text and blocks unsafe URL", async () => {
    const data = document();
    data.analysis.source.original_url = "javascript:alert(1)";
    data.analysis.stages.summarization.result!.summary =
      "<img src=x onerror=alert(1)>";
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(new Response(JSON.stringify(data))),
    );
    mount("/documents/selection-fixture-v1");
    expect(
      await screen.findByText("<img src=x onerror=alert(1)>"),
    ).toBeTruthy();
    expect(screen.queryByRole("img")).toBeNull();
    expect(screen.queryByRole("link", { name: "Abrir fonte" })).toBeNull();
  });
  it("opens accessible mobile sheet and closes with Escape", async () => {
    mockOverview();
    mount("/settings");
    await userEvent.click(
      screen.getByRole("button", { name: "Abrir navegação" }),
    );
    expect(
      screen.getByRole("dialog", { name: "Navegação ARIES" }),
    ).toBeTruthy();
    await userEvent.keyboard("{Escape}");
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(documentActiveLabel()).toBe("Abrir navegação");
  });
  it("does not query the old document identity after changing origin", async () => {
    const fetcher = vi.fn((url: string) =>
      Promise.resolve(
        new Response(
          JSON.stringify(
            url.includes("/document?")
              ? document()
              : overview([], "HISTORICAL_S35"),
          ),
        ),
      ),
    );
    vi.stubGlobal("fetch", fetcher);
    mount("/documents/selection-fixture-v1");
    await screen.findByText("Proveniência e identidade");
    await userEvent.selectOptions(
      screen.getByRole("combobox", { name: "Origem dos resultados" }),
      "HISTORICAL_S35",
    );
    await screen.findByText("Nenhum documento disponível");
    expect(
      fetcher.mock.calls.some(
        ([url]) => url.includes("/document?") && url.includes("HISTORICAL_S35"),
      ),
    ).toBe(false);
  });
  it("hides the entire document when evidence revalidation fails", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string) =>
        Promise.resolve(
          url.includes("/evidence?")
            ? new Response("private", { status: 409 })
            : new Response(JSON.stringify(document())),
        ),
      ),
    );
    mount("/documents/selection-fixture-v1");
    await screen.findByText("Proveniência e identidade");
    await userEvent.click(
      screen.getByRole("button", { name: "Classificação 1" }),
    );
    await screen.findByRole("alert");
    expect(screen.queryByText("Proveniência e identidade")).toBeNull();
    expect(
      screen.queryByText(
        "Texto autoral sobre vigilância para teste de interface.",
      ),
    ).toBeNull();
  });
  it("ignores a late response from an aborted old origin", async () => {
    let finish: (r: Response) => void = () => undefined;
    let oldSignal: AbortSignal | undefined;
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string, options: RequestInit) => {
        if (url.includes("PROSPECTIVE_S37")) {
          oldSignal = options.signal ?? undefined;
          return new Promise<Response>((resolve) => {
            finish = resolve;
          });
        }
        return Promise.resolve(
          new Response(JSON.stringify(overview([], "HISTORICAL_S35"))),
        );
      }),
    );
    mount();
    await userEvent.selectOptions(
      screen.getByRole("combobox", { name: "Origem dos resultados" }),
      "HISTORICAL_S35",
    );
    await screen.findByText("Nenhum documento disponível");
    expect(oldSignal?.aborted).toBe(true);
    finish(new Response(JSON.stringify(overview())));
    await waitFor(() =>
      expect(
        screen.queryByText(
          "Texto autoral sobre vigilância para teste de interface.",
        ),
      ).toBeNull(),
    );
  });
});
function documentActiveLabel() {
  return globalThis.document.activeElement?.getAttribute("aria-label");
}

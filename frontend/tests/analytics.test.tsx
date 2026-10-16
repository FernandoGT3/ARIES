import { describe, expect, it, vi } from "vitest";
import { render, screen, within, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { QueryClientProvider } from "@tanstack/react-query";
import { App } from "../src/app/App";
import { createQueryClient } from "../src/app/context";
import { CountDistribution } from "../src/components/CountDistribution";
import { Pager } from "../src/features/EvidenceExplorer";
import { document as detailFixture, item, overview } from "./fixtures";
import type { Overview } from "../src/services/contracts";

function mount(path = "/", data = overview()) {
  const fetcher = vi.fn((url: string) => {
    const u = new URL(url, "http://127.0.0.1");
    return Promise.resolve(
      new Response(
        JSON.stringify(
          u.pathname.endsWith("overview")
            ? data
            : u.pathname.endsWith("document")
              ? detailFixture()
              : {
                  presentation_version: "functional-demo-integration-v1",
                  bundle_kind: "PROSPECTIVE_S37",
                  query_identity: item().query_identity,
                  document_id: item().document_id,
                  document_version: "test-v1",
                  prepared_id: "prepared-fixture",
                  stage: u.searchParams.get("stage"),
                  coordinate_system: "PREPARED_UNICODE_CODEPOINTS_HALF_OPEN",
                  evidence: { field: "prepared_text", start: 0, end: 5 },
                  text: "Texto",
                },
        ),
      ),
    );
  });
  vi.stubGlobal("fetch", fetcher);
  render(
    <QueryClientProvider client={createQueryClient()}>
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return fetcher;
}
function queueData(): Overview {
  const a = item();
  const b = item({
    query_identity: "second-v2",
    selection_key: "second-v2",
    document_id: "second",
    document_version: "v2",
    prepared_id: "second-prepared",
    score: 2,
  });
  const data = overview([a, b]);
  data.queue = {
    schema_version: "fixture",
    human_review_performed: false,
    alert_authorized: false,
    review_items: [a, b].map((i) => ({
      query_identity: i.query_identity,
      document_id: i.document_id,
      document_version: i.document_version,
      prepared_id: i.prepared_id!,
      result_id: `result-${i.query_identity}`,
      result_sha256: "test-only",
      review_priority: i.score,
      alert_authorized: false,
      decision: { review_priority: i.score, reason_code: "SYNTHETIC" },
    })),
  };
  return data;
}

describe("S41 analytical counts", () => {
  it("distinguishes absent counts and zero without a fabricated empty bar", () => {
    const { container } = render(
      <CountDistribution
        label="Test"
        total={4}
        rows={[
          { label: "Unknown", count: undefined },
          { label: "Zero", count: 0 },
          { label: "Two", count: 2 },
        ]}
      />,
    );
    const rows = screen.getAllByRole("listitem");
    expect(within(rows[0]!).getByText("Indisponível")).toBeTruthy();
    expect(rows[0]!.querySelector(".count-track")).toBeNull();
    expect(within(rows[1]!).getByText("0")).toBeTruthy();
    expect(
      container.querySelectorAll<HTMLElement>(".count-track > div")[1]!.style
        .width,
    ).toBe("50%");
    expect(
      screen.getByRole("figure", { name: /base: 4 documentos/ }),
    ).toBeTruthy();
  });
  it("handles an empty origin without NaN or fake data", () => {
    const { container } = render(
      <CountDistribution label="Empty" total={0} rows={[]} />,
    );
    expect(screen.getByText("Distribuição indisponível.")).toBeTruthy();
    expect(container.innerHTML).not.toContain("NaN");
  });
  it("renders untrusted source labels as literal text", () => {
    const { container } = render(
      <CountDistribution
        label="Sources"
        total={1}
        rows={[{ label: "<img src=x onerror=alert(1)>", count: 1 }]}
      />,
    );
    expect(container.querySelector("img")).toBeNull();
    expect(screen.getByText(/<img src=x/)).toBeTruthy();
  });
  it("presents missing scores, null and operational failures separately", async () => {
    const a = item({
      score: null,
      label: null,
      classification_decision: "abstained",
    });
    a.stages.extraction = "FAILED";
    const data = overview([a]);
    data.summary.scores = { "0": 0 };
    mount("/", data);
    await screen.findByText("Scores experimentais");
    const scores = screen.getByRole("figure", { name: /Prioridades ordinais/ });
    expect(within(scores).getAllByText("Indisponível")).toHaveLength(2);
    expect(screen.getByText(/Score indisponível em 1/)).toBeTruthy();
    const row = screen
      .getByRole("rowheader", { name: "Extração" })
      .closest("tr")!;
    expect(
      within(row)
        .getAllByRole("cell")
        .map((c) => c.textContent),
    ).toEqual(["0", "1", "0"]);
    const classification = screen
      .getByRole("rowheader", { name: "Classificação" })
      .closest("tr")!;
    expect(
      within(classification)
        .getAllByRole("cell")
        .map((c) => c.textContent),
    ).toEqual(["1", "0", "0"]);
    expect(document.body.textContent).not.toMatch(/precision|recall|Wilson|F1/);
  });
  it("presents consulted execution distributions without a fictional history", async () => {
    mount("/runs");
    await screen.findByText("Bundle consultado");
    expect(screen.getByText(/não é um catálogo completo/)).toBeTruthy();
    expect(screen.getAllByText("Distribuição indisponível.")).toHaveLength(2);
    expect(screen.getAllByText("Indisponível no overview S38")).toHaveLength(2);
  });
});

describe("S41 investigation and keyboard navigation", () => {
  it("keeps the original queue position after filtering and resets explicitly", async () => {
    const fetcher = mount("/triage", queueData());
    await screen.findByText("Posição 2 na fila original");
    await userEvent.selectOptions(
      screen.getByLabelText("Prioridade experimental"),
      "2",
    );
    expect(screen.queryByText("Posição 1 na fila original")).toBeNull();
    expect(screen.getByText("Posição 2 na fila original")).toBeTruthy();
    expect(screen.getByLabelText("Filtros ativos").textContent).toContain(
      "Score: 2",
    );
    await userEvent.click(
      screen.getByRole("button", { name: "Limpar filtros" }),
    );
    expect(screen.getByText("Posição 1 na fila original")).toBeTruthy();
    expect(fetcher).toHaveBeenCalledTimes(1);
  });
  it("resets combined evidence filters without fetching details", async () => {
    const fetcher = mount("/evidence?document=selection-fixture-v1");
    await screen.findByText("Carregar referências");
    await userEvent.selectOptions(
      screen.getByLabelText("Classificação", { selector: "select" }),
      "abstained",
    );
    expect(
      screen.getByText("Nenhum documento para estes filtros"),
    ).toBeTruthy();
    expect(screen.getByLabelText("Filtros ativos").textContent).toContain(
      "Versão: test-v1",
    );
    await userEvent.click(
      screen.getByRole("button", { name: "Limpar filtros" }),
    );
    expect(screen.getByText("Carregar referências")).toBeTruthy();
    expect(fetcher).toHaveBeenCalledTimes(1);
  });
  it("opens the addressed stage after a document is validated", async () => {
    mount("/documents/selection-fixture-v1#stage-classification");
    await screen.findByText("Cinco etapas e referências");
    const details = document.getElementById(
      "stage-classification",
    ) as HTMLDetailsElement;
    expect(details.open).toBe(true);
    expect(document.activeElement).toBe(details.querySelector("summary"));
    const link = screen.getByRole("link", { name: /Extração Concluída/ });
    link.focus();
    await userEvent.keyboard("{Enter}");
    const next = document.getElementById(
      "stage-extraction",
    ) as HTMLDetailsElement;
    expect(next.open).toBe(true);
    expect(document.activeElement).toBe(next.querySelector("summary"));
    next.open = false;
    link.focus();
    await userEvent.keyboard("{Enter}");
    expect(next.open).toBe(true);
    expect(document.activeElement).toBe(next.querySelector("summary"));
  });
  it("opens a summary evidence and focuses its inspection region", async () => {
    mount("/documents/selection-fixture-v1");
    await userEvent.click(
      await screen.findByRole("button", {
        name: "Inspecionar evidência do resumo",
      }),
    );
    expect(document.activeElement).toBe(
      screen.getByRole("region", {
        name: "Inspeção de evidências do documento",
      }),
    );
    const evidence = await screen.findByRole("region", {
      name: "Evidência literal",
    });
    expect(within(evidence).getByText("Texto")).toBeTruthy();
    expect(within(evidence).getByRole("link").getAttribute("href")).toBe(
      "/documents/selection-fixture-v1#stage-summarization",
    );
  });
  it("moves keyboard focus to the inspector and restores it to the exact trigger", async () => {
    mount("/evidence");
    await userEvent.click(
      await screen.findByRole("button", { name: "Carregar referências" }),
    );
    await userEvent.click(
      await screen.findByRole("button", { name: /Carregar até 8 trechos/ }),
    );
    const trigger = await screen.findByRole("button", {
      name: "Inspecionar trecho 1",
    });
    trigger.focus();
    await userEvent.keyboard("{Enter}");
    expect(document.activeElement).toBe(
      screen.getByRole("region", { name: "Detalhes da evidência" }),
    );
    await userEvent.click(
      screen.getByRole("button", { name: "Voltar ao trecho selecionado" }),
    );
    expect(document.activeElement).toBe(trigger);
    expect(trigger.getAttribute("aria-controls")).toBe(
      screen.getByRole("region", { name: "Detalhes da evidência" }).id,
    );
  });
  it("announces page range and preserves last page boundaries", async () => {
    const change = vi.fn();
    render(
      <Pager page={1} total={11} size={8} onChange={change} label="trechos" />,
    );
    expect(screen.getByRole("status").textContent).toContain(
      "9–11 de 11 trechos",
    );
    expect(
      (
        screen.getByRole("button", {
          name: "Próxima · trechos",
        }) as HTMLButtonElement
      ).disabled,
    ).toBe(true);
    await userEvent.click(
      screen.getByRole("button", { name: "Anterior · trechos" }),
    );
    expect(change).toHaveBeenCalledWith(0);
  });
  it("sets a useful browser title after route changes", async () => {
    mount("/runs");
    await screen.findByText("Bundle consultado");
    await waitFor(() => expect(document.title).toBe("Execuções · ARIES"));
  });
});

import { afterEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { QueryClientProvider } from "@tanstack/react-query";
import { App } from "../src/app/App";
import { createQueryClient } from "../src/app/context";
import { s51Api } from "../src/services/api";
import {
  s51C1v3DocumentSchema,
  s51C1v3OverviewSchema,
} from "../src/services/s51-contracts";
import {
  c1v3Document,
  c1v3Id,
  c1v3Overview,
  s51Document,
  s51Overview,
} from "./s51-fixtures";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status });
function serve(overrides: Partial<Record<string, () => Response>> = {}) {
  const fetcher = vi.fn((url: string) => {
    for (const [pattern, respond] of Object.entries(overrides))
      if (url.includes(pattern)) return Promise.resolve(respond!());
    if (url.includes("condition=C1-v3"))
      return Promise.resolve(
        json(url.includes("/s51/document") ? c1v3Document() : c1v3Overview()),
      );
    return Promise.resolve(
      json(url.includes("/s51/document") ? s51Document() : s51Overview()),
    );
  });
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
}
function mount() {
  render(
    <QueryClientProvider client={createQueryClient()}>
      <MemoryRouter initialEntries={["/experiments"]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}
async function openC1v3() {
  await userEvent.click(
    await screen.findByRole("radio", { name: /C1-v3 · r1 encerrada/ }),
  );
  return screen.findByRole("heading", {
    name: "Nenhuma configuração satisfez todos os critérios pré-registrados",
  });
}
afterEach(() => vi.unstubAllGlobals());

describe("S51 C1-v3 contracts", () => {
  it("accept the authored fixtures", () => {
    expect(s51C1v3OverviewSchema.safeParse(c1v3Overview()).success).toBe(true);
    expect(s51C1v3DocumentSchema.safeParse(c1v3Document()).success).toBe(true);
  });
  it("reject a selected variant or a non-official outcome", () => {
    const selected = c1v3Overview() as unknown as {
      conclusion: Record<string, unknown>;
    };
    selected.conclusion.selected = "P+V1";
    expect(s51C1v3OverviewSchema.safeParse(selected).success).toBe(false);
    const outcome = c1v3Overview() as unknown as {
      conclusion: Record<string, unknown>;
    };
    outcome.conclusion.outcome = "SELECTED";
    expect(s51C1v3OverviewSchema.safeParse(outcome).success).toBe(false);
  });
  it("reject content not reproduced from the sealed hash", () => {
    const value = c1v3Document();
    value.document.conditions["P·r1:P+V1"]!.content_verified = false;
    expect(s51C1v3DocumentSchema.safeParse(value).success).toBe(false);
  });
  it("reject redacted items or details that leak derived results", () => {
    const overview = c1v3Overview();
    overview.items[0]!.display_state = "REDACTED";
    overview.items[0]!.display_reason = "RIGHTS_EXPIRED";
    overview.availability = { documents: 13, displayable: 12, redacted: 1 };
    expect(s51C1v3OverviewSchema.safeParse(overview).success).toBe(false);
    const detail = c1v3Document();
    detail.document.display.state = "REDACTED";
    detail.document.display.reason = "RIGHTS_EXPIRED";
    expect(s51C1v3DocumentSchema.safeParse(detail).success).toBe(false);
  });
  it("discard a detail from another closure", async () => {
    serve();
    await expect(
      s51Api.c1v3Document(c1v3Id(23), {
        corpus_sha256: "c".repeat(64),
        closure_sha256: "0".repeat(64),
      }),
    ).rejects.toMatchObject({ code: "IDENTITY_MISMATCH" });
  });
});

describe("Experiments page with C1-v3", () => {
  it("highlights the official negative outcome and the design", async () => {
    serve();
    mount();
    await openC1v3();
    expect(
      screen.getAllByText("NONE_ELIGIBLE_AND_SATISFACTORY").length,
    ).toBeGreaterThan(0);
    expect(screen.getByText("selected = null")).toBeTruthy();
    expect(
      screen.getAllByText(/avaliação automatizada exploratória, não gold/)
        .length,
    ).toBeGreaterThan(0);
    expect(
      screen.getByText(/Não é uma execução sobre os 23 documentos/),
    ).toBeTruthy();
    const criteria = screen.getByRole("table", {
      name: /Critérios H0, C1, C2 e C3/,
    });
    expect(within(criteria).getAllByRole("row")).toHaveLength(5);
    expect(within(criteria).getAllByText("Não atende").length).toBe(8);
    const documents = screen.getByRole("table", {
      name: /Desfechos A06 e A08 de cada documento de P13/,
    });
    expect(within(documents).getAllByRole("row")).toHaveLength(14);
    expect(screen.queryByText(/vencedora:/i)).toBeNull();
  });
  it("filters P13 by population", async () => {
    serve();
    mount();
    await openC1v3();
    await userEvent.selectOptions(
      screen.getByRole("combobox", { name: "População" }),
      "P7",
    );
    const documents = screen.getByRole("table", {
      name: /Desfechos A06 e A08 de cada documento de P13/,
    });
    expect(within(documents).getAllByRole("row")).toHaveLength(8);
  });
  it("opens a document, switches condition and links accepted evidence", async () => {
    const fetcher = serve();
    mount();
    await openC1v3();
    await userEvent.click(
      screen.getByRole("button", { name: "Abrir fixture-c1v3-23 na C1-v3" }),
    );
    const heading = await screen.findByRole("heading", {
      name: "Authored resistance fixture",
      level: 2,
    });
    await waitFor(() => expect(document.activeElement).toBe(heading));
    expect(fetcher.mock.calls.map(([u]) => String(u))).toContain(
      `/api/s51/document?condition=C1-v3&id=${c1v3Id(23)}`,
    );
    const detail = heading.closest("section")!;
    // A variante P foi rejeitada: só a estrutura, sem conteúdo.
    expect(
      within(detail).getAllByText("Rejeitado pelo validador").length,
    ).toBeGreaterThan(0);
    await userEvent.click(
      within(detail).getByRole("radio", { name: /P\+V1 Variante/ }),
    );
    expect(within(detail).getByText("Aceito parcialmente (V1)")).toBeTruthy();
    expect(
      within(detail).getByText(/Conteúdo reproduzido e conferido/),
    ).toBeTruthy();
    const region = within(detail).getByRole("region", {
      name: "Texto preparado do documento",
    });
    await userEvent.click(
      within(detail).getByRole("button", { name: "Ver no texto" }),
    );
    await waitFor(() =>
      expect(region.querySelector("mark")?.textContent).toBe(
        "carbapenem resistance",
      ),
    );
    expect(within(detail).getByText("Parcialmente informativa")).toBeTruthy();
    const table = within(detail).getByRole("table", {
      name: /Desfechos e avaliação Q-v2 do documento por condição/,
    });
    expect(within(table).getByText("C0")).toBeTruthy();
    await userEvent.click(
      within(detail).getByRole("button", { name: "Voltar à lista" }),
    );
    await waitFor(() =>
      expect(document.activeElement?.id).toBe(`s51-v3-open-${c1v3Id(23)}`),
    );
  });
  it("explains an unconfigured C1-v3 without fabricating results", async () => {
    serve({ "condition=C1-v3": () => json({ state: "X" }, 503) });
    mount();
    await userEvent.click(
      await screen.findByRole("radio", { name: /C1-v3 · r1 encerrada/ }),
    );
    expect(
      await screen.findByText("Indisponível neste servidor: Resultados C1-v3"),
    ).toBeTruthy();
    expect(screen.queryByRole("table")).toBeNull();
  });
});

describe("C1-v3 original source link (D3-F1)", () => {
  async function openDetail(doc: ReturnType<typeof c1v3Document>) {
    serve({ "condition=C1-v3&id": () => json(doc) });
    mount();
    await openC1v3();
    await userEvent.click(
      screen.getByRole("button", { name: "Abrir fixture-c1v3-23 na C1-v3" }),
    );
  }
  it("links the recorded original publication when the detail is displayable", async () => {
    const doc = c1v3Document();
    doc.document.identity.original_url = "https://example.org/c1v3";
    await openDetail(doc);
    const link = await screen.findByRole("link", {
      name: /Abrir publicação original/,
    });
    expect(link.getAttribute("href")).toBe("https://example.org/c1v3");
    expect(link.getAttribute("target")).toBe("_blank");
    expect(link.getAttribute("rel")).toBe("noopener noreferrer");
  });
  it("omits unsafe or absent URLs", async () => {
    const doc = c1v3Document();
    doc.document.identity.original_url = "javascript:alert(1)";
    await openDetail(doc);
    await screen.findByText(/DOCUMENTO ABERTO · C1-V3 R1/);
    expect(
      screen.queryByRole("link", { name: /publicação original/ }),
    ).toBeNull();
  });
});

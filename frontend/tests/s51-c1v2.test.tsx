import { afterEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { QueryClientProvider } from "@tanstack/react-query";
import { App } from "../src/app/App";
import { createQueryClient } from "../src/app/context";
import { s51Api } from "../src/services/api";
import {
  s51C1v2DocumentSchema,
  s51C1v2OverviewSchema,
  s51ComparisonSchema,
  s51OverviewSchema,
} from "../src/services/s51-contracts";
import {
  c1v2Document,
  c1v2Ids,
  c1v2Overview,
  s51ComparisonFixture,
  s51Document,
  s51Overview,
} from "./s51-fixtures";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status });
function serve(overrides: Partial<Record<string, () => Response>> = {}) {
  const fetcher = vi.fn((url: string) => {
    for (const [pattern, respond] of Object.entries(overrides))
      if (url.includes(pattern)) return Promise.resolve(respond!());
    if (url.includes("/s51/comparison"))
      return Promise.resolve(json(s51ComparisonFixture()));
    if (url.includes("condition=C1-v2")) {
      if (url.includes("/s51/document"))
        return Promise.resolve(
          json(
            c1v2Document(url.includes(c1v2Ids.error) ? "error" : "relevant"),
          ),
        );
      return Promise.resolve(json(c1v2Overview()));
    }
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
const urls = (fetcher: ReturnType<typeof serve>) =>
  fetcher.mock.calls.map(([url]) => String(url));
afterEach(() => vi.unstubAllGlobals());

describe("S51 C1-v2 and comparison contracts", () => {
  it("accept the authored fixtures", () => {
    expect(s51C1v2OverviewSchema.safeParse(c1v2Overview()).success).toBe(true);
    expect(s51C1v2DocumentSchema.safeParse(c1v2Document()).success).toBe(true);
    expect(s51C1v2DocumentSchema.safeParse(c1v2Document("error")).success).toBe(
      true,
    );
    expect(s51ComparisonSchema.safeParse(s51ComparisonFixture()).success).toBe(
      true,
    );
  });
  it("keep C0 and C1-v2 contracts distinct", () => {
    expect(s51OverviewSchema.safeParse(c1v2Overview()).success).toBe(false);
    expect(s51C1v2OverviewSchema.safeParse(s51Overview()).success).toBe(false);
    const v3 = { ...c1v2Overview(), condition: "C1-v3" };
    expect(s51C1v2OverviewSchema.safeParse(v3).success).toBe(false);
  });
  it("reject redacted items revealing a valid-empty extraction", () => {
    const value = c1v2Overview();
    value.items[2]!.stages.A06 = {
      status: "SUCCEEDED",
      outcome: "VALID_EMPTY",
      stage_reason: null,
    };
    expect(s51C1v2OverviewSchema.safeParse(value).success).toBe(false);
  });
  it("reject inconsistent attempts and science claims", () => {
    const attempts = c1v2Overview();
    attempts.summary.attempts.total = 9;
    expect(s51C1v2OverviewSchema.safeParse(attempts).success).toBe(false);
    const metrics = c1v2Overview() as unknown as {
      summary: Record<string, unknown>;
    };
    metrics.summary.metrics = { accuracy: 0.9 };
    expect(s51C1v2OverviewSchema.safeParse(metrics).success).toBe(false);
  });
  it("reject redacted comparison rows with derived results", () => {
    const value = s51ComparisonFixture();
    value.rows[2]!.A05 = {
      C0: "relevant",
      "C1-v2": "relevant",
      agreement: "AGREE",
      evidence_overlap: null,
    };
    expect(s51ComparisonSchema.safeParse(value).success).toBe(false);
    const counts = s51ComparisonFixture();
    counts.a05.crosstab.relevant!.relevant = 5;
    expect(s51ComparisonSchema.safeParse(counts).success).toBe(false);
    // Agregado que inclui o par redigido permitiria deduzi-lo por subtração.
    const leaky = s51ComparisonFixture();
    leaky.a05.crosstab.relevant!.relevant = 2;
    leaky.a05.by_stratum[2]!.documents = 1;
    expect(s51ComparisonSchema.safeParse(leaky).success).toBe(false);
    const hidden = s51ComparisonFixture();
    hidden.pairing.redacted = 0;
    hidden.pairing.compared = 3;
    expect(s51ComparisonSchema.safeParse(hidden).success).toBe(false);
  });
});

describe("S51 C1-v2 API client", () => {
  it("discards a detail from another manifest", async () => {
    serve();
    await expect(
      s51Api.document("C1-v2", c1v2Ids.relevant, {
        corpus_sha256: "c".repeat(64),
        execution_sha256: "1".repeat(64),
      }),
    ).rejects.toMatchObject({ code: "IDENTITY_MISMATCH" });
  });
  it("requests the comparison with an explicit pair", async () => {
    const fetcher = serve();
    await s51Api.comparison();
    expect(urls(fetcher)).toContain(
      "/api/s51/comparison?baseline=C0&condition=C1-v2",
    );
  });
});

describe("Experiments page with C1-v2", () => {
  it("switches condition, discards C0 data and shows C1-v2 outcomes", async () => {
    const fetcher = serve();
    mount();
    expect(
      await screen.findByRole("heading", {
        name: "Baseline determinística por regras",
      }),
    ).toBeTruthy();
    await userEvent.click(
      screen.getByRole("radio", { name: /C1-v2 · gpt-oss-20b/ }),
    );
    expect(
      await screen.findByRole("heading", {
        name: "Modelo gpt-oss-20b em sessões supervisionadas",
      }),
    ).toBeTruthy();
    expect(
      screen.queryByRole("heading", {
        name: "Baseline determinística por regras",
      }),
    ).toBeNull();
    expect(urls(fetcher)).toContain("/api/s51/overview?condition=C1-v2");
    const table = screen.getByRole("table", {
      name: /Documentos do corpus E23/,
    });
    expect(within(table).getByText("Válido vazio")).toBeTruthy();
    expect(within(table).getByText("Rejeitado")).toBeTruthy();
    expect(within(table).getAllByText("Erro operacional").length).toBe(1);
    expect(within(table).getAllByText("Falha anterior").length).toBe(3);
    // "Concluída"/SUCCEEDED nunca rotula correção.
    expect(screen.queryByText("Concluída")).toBeNull();
    expect(screen.getByText("Indicadores operacionais")).toBeTruthy();
    expect(screen.getByText("7.400")).toBeTruthy();
    expect(
      screen.getByText(/Parcial: respostas rejeitadas não registraram usage/),
    ).toBeTruthy();
  });
  it("filters C1-v2 documents by stage outcome", async () => {
    serve();
    mount();
    await userEvent.click(
      await screen.findByRole("radio", { name: /C1-v2 · gpt-oss-20b/ }),
    );
    await screen.findByText("Indicadores operacionais");
    await userEvent.selectOptions(
      screen.getByRole("combobox", { name: "Desfecho A06/A08" }),
      "REJECTED",
    );
    const table = screen.getByRole("table", {
      name: /Documentos do corpus E23/,
    });
    expect(within(table).getAllByRole("row")).toHaveLength(2);
    expect(within(table).getByText("fixture-off-003")).toBeTruthy();
  });
  it("opens a C1-v2 detail with outcomes and operational indicators", async () => {
    const fetcher = serve();
    mount();
    await userEvent.click(
      await screen.findByRole("radio", { name: /C1-v2 · gpt-oss-20b/ }),
    );
    await userEvent.click(
      await screen.findByRole("button", { name: "Abrir fixture-sci-001" }),
    );
    const heading = await screen.findByRole("heading", {
      name: "Authored resistance fixture",
      level: 2,
    });
    await waitFor(() => expect(document.activeElement).toBe(heading));
    expect(urls(fetcher)).toContain(
      `/api/s51/document?condition=C1-v2&id=${c1v2Ids.relevant}`,
    );
    const detail = heading.closest("section")!;
    expect(within(detail).getByText("Válido, sem menções")).toBeTruthy();
    expect(within(detail).getAllByText("Tokens de entrada").length).toBe(3);
    expect(within(detail).getByText("Fixture Author et al.")).toBeTruthy();
    expect(within(detail).getAllByText(/manifest_sha256/).length).toBe(1);
    await userEvent.click(
      within(detail).getByRole("button", { name: "Voltar à lista" }),
    );
    await waitFor(() =>
      expect(document.activeElement?.id).toBe(`s51-open-${c1v2Ids.relevant}`),
    );
  });
  it("shows an operational error as no model observation", async () => {
    serve();
    mount();
    await userEvent.click(
      await screen.findByRole("radio", { name: /C1-v2 · gpt-oss-20b/ }),
    );
    await userEvent.click(
      await screen.findByRole("button", { name: "Abrir fixture-nws-002" }),
    );
    const heading = await screen.findByRole("heading", {
      name: "Authored ambiguous fixture",
      level: 2,
    });
    const detail = heading.closest("section")!;
    expect(within(detail).getByText("Não houve (sem envio)")).toBeTruthy();
    expect(
      within(detail).getByText(/Falha de contrato antes de qualquer resposta/),
    ).toBeTruthy();
    expect(
      within(detail).getAllByText("Não executado: falha anterior").length,
    ).toBe(2);
  });
});

describe("Comparison C0 × C1-v2", () => {
  it("states that agreement is not accuracy and shows paired results", async () => {
    serve();
    mount();
    await userEvent.click(
      await screen.findByRole("radio", { name: /Comparação C0 × C1-v2/ }),
    );
    expect(
      await screen.findByText("Concordância não é acurácia."),
    ).toBeTruthy();
    const crosstab = screen.getByRole("table", {
      name: /Contagem de documentos por decisão A05/,
    });
    expect(within(crosstab).getByText("Sem observação")).toBeTruthy();
    expect(screen.getByText("Indefinido para estes pares")).toBeTruthy();
    const pairs = screen.getByRole("table", {
      name: /Desfechos A05, A06 e A08 por documento/,
    });
    expect(within(pairs).getAllByRole("row")).toHaveLength(4);
    expect(within(pairs).getAllByText("Protegido")).toHaveLength(3);
    expect(within(pairs).getByText("C1-v2 sem observação")).toBeTruthy();
    expect(
      screen.getByText("2 comparados · 1 redigidos fora dos agregados"),
    ).toBeTruthy();
    expect(screen.queryByText(/acurácia de|precision|recall|F1/i)).toBeNull();
  });
  it("filters pairs by agreement", async () => {
    serve();
    mount();
    await userEvent.click(
      await screen.findByRole("radio", { name: /Comparação C0 × C1-v2/ }),
    );
    await screen.findByText("Concordância não é acurácia.");
    await userEvent.selectOptions(
      screen.getByRole("combobox", { name: "A05" }),
      "AGREE",
    );
    const pairs = screen.getByRole("table", {
      name: /Desfechos A05, A06 e A08 por documento/,
    });
    expect(within(pairs).getAllByRole("row")).toHaveLength(2);
    expect(within(pairs).queryByText("fixture-off-003")).toBeNull();
  });
  it("opens the paired document in the chosen condition", async () => {
    const fetcher = serve();
    mount();
    await userEvent.click(
      await screen.findByRole("radio", { name: /Comparação C0 × C1-v2/ }),
    );
    await userEvent.click(
      await screen.findByRole("button", {
        name: "Abrir fixture-sci-001 em C1-v2",
      }),
    );
    expect(
      await screen.findByRole("heading", {
        name: "Authored resistance fixture",
        level: 2,
      }),
    ).toBeTruthy();
    expect(
      (
        screen.getByRole("radio", {
          name: /C1-v2 · gpt-oss-20b/,
        }) as HTMLInputElement
      ).checked,
    ).toBe(true);
    expect(urls(fetcher)).toContain(
      `/api/s51/document?condition=C1-v2&id=${c1v2Ids.relevant}`,
    );
  });
  it("explains an unavailable comparison without fabricating counts", async () => {
    serve({ "/s51/comparison": () => json({ state: "X" }, 503) });
    mount();
    await userEvent.click(
      await screen.findByRole("radio", { name: /Comparação C0 × C1-v2/ }),
    );
    expect(
      await screen.findByText(
        "Indisponível neste servidor: Comparação C0 × C1-v2",
      ),
    ).toBeTruthy();
    expect(screen.queryByRole("table")).toBeNull();
  });
});

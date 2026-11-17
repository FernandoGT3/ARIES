import { afterEach, describe, expect, it, vi } from "vitest";
import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { focusManager, QueryClientProvider } from "@tanstack/react-query";
import { App } from "../src/app/App";
import { createQueryClient } from "../src/app/context";
import {
  a09DocumentSchema,
  a09ItemSchema,
  a09OverviewSchema,
  a09QueueSchema,
} from "../src/services/a09-contracts";
import { a09Document, a09Ids, a09Overview, a09Queue } from "./a09-fixtures";
import { s51Document, s51Overview } from "./s51-fixtures";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status });
function serve(overrides: Partial<Record<string, () => Response>> = {}) {
  const fetcher = vi.fn((url: string) => {
    for (const [pattern, respond] of Object.entries(overrides))
      if (url.includes(pattern)) return Promise.resolve(respond!());
    if (url.includes("/a09/overview"))
      return Promise.resolve(json(a09Overview()));
    if (url.includes("/a09/queue"))
      return Promise.resolve(
        json(a09Queue(url.includes("C1-v2") ? "C1-v2" : "C0")),
      );
    if (url.includes("/a09/document"))
      return Promise.resolve(json(a09Document()));
    return Promise.resolve(
      json(url.includes("/s51/document") ? s51Document() : s51Overview()),
    );
  });
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
}
async function openQueue() {
  const user = userEvent.setup();
  render(
    <QueryClientProvider client={createQueryClient()}>
      <MemoryRouter initialEntries={["/experiments"]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  await user.click(
    await screen.findByRole("radio", { name: /Priorização consultiva · A09/ }),
  );
  return user;
}
const urls = (fetcher: ReturnType<typeof serve>) =>
  fetcher.mock.calls.map(([url]) => String(url));
afterEach(() => vi.unstubAllGlobals());

describe("A09 queue contracts", () => {
  it("accept the authored fixtures", () => {
    expect(a09OverviewSchema.safeParse(a09Overview()).success).toBe(true);
    expect(a09QueueSchema.safeParse(a09Queue("C0")).success).toBe(true);
    expect(a09QueueSchema.safeParse(a09Queue("C1-v2")).success).toBe(true);
    expect(a09DocumentSchema.safeParse(a09Document()).success).toBe(true);
  });
  it("reject scores outside S34 and areas inconsistent with the indication", () => {
    const [generative] = a09Queue("C1-v2").items;
    const forged = [
      { ...generative, score: 1, routing: "S34_COMPATIBLE" },
      { ...a09Queue("C0").items[0], score: 1 },
      { ...generative, area: "NOT_INDICATED" },
    ];
    for (const value of forged)
      expect(a09ItemSchema.safeParse(value).success).toBe(false);
    const overview = a09Overview();
    overview.conditions["C1-v2"].s34_scored = 1;
    expect(a09OverviewSchema.safeParse(overview).success).toBe(false);
    expect(
      a09DocumentSchema.safeParse({
        ...a09Document(),
        assessment: { ...a09Document().assessment, alert_authorized: true },
      }).success,
    ).toBe(false);
  });
});

describe("A09 consultative queue", () => {
  it("separates documents from assessments and organizes three areas", async () => {
    const fetcher = serve();
    await openQueue();
    expect(
      await screen.findByRole("heading", {
        name: "Priorização consultiva · A09",
      }),
    ).toBeTruthy();
    expect(screen.getByText("Documentos do corpus")).toBeTruthy();
    expect(screen.getByText("Avaliações documento–condição")).toBeTruthy();
    expect(screen.getByText("46")).toBeTruthy();
    expect(
      await screen.findByRole("heading", { name: /Revisão indicada \(2\)/ }),
    ).toBeTruthy();
    expect(
      screen.getByRole("heading", { name: /Pendências técnicas \(0\)/ }),
    ).toBeTruthy();
    expect(
      screen.getByRole("heading", { name: /Sem revisão indicada \(1\)/ }),
    ).toBeTruthy();
    // S34 com score e encaminhamento sem score ficam em tabelas separadas.
    const s34 = screen.getByRole("region", {
      name: /Revisão indicada: prioridade S34/,
    });
    expect(within(s34).getByText("Posição 2")).toBeTruthy();
    const unscored = screen.getByRole("region", {
      name: /Revisão indicada: encaminhamentos sem score/,
    });
    expect(within(unscored).getByText("Posição 1")).toBeTruthy();
    expect(within(unscored).getByText("não aplicável")).toBeTruthy();
    expect(
      urls(fetcher).some((url) => url.includes("/a09/queue?condition=C0")),
    ).toBe(true);
    expect(urls(fetcher).every((url) => !url.includes("data/"))).toBe(true);
  });

  it("labels every summary cell for the responsive card layout (D3-F2)", async () => {
    serve();
    await openQueue();
    const region = await screen.findByRole("region", {
      name: "Distribuição por condição",
    });
    const table = within(region).getByRole("table");
    const headers = within(table)
      .getAllByRole("columnheader")
      .map((th) => th.textContent?.trim());
    const rows = within(table).getAllByRole("row").slice(1);
    expect(rows.length).toBeGreaterThan(0);
    for (const row of rows) {
      const cells = [...row.querySelectorAll("td")];
      expect(cells.length).toBe(headers.length - 1);
      cells.forEach((cell, index) =>
        expect(cell.getAttribute("data-label")).toBe(headers[index + 1]),
      );
    }
  });

  it("keeps C1-v2 without score and filters locally", async () => {
    serve();
    const user = await openQueue();
    await user.click(
      within(
        await screen.findByRole("group", { name: "Condição da fila" }),
      ).getByRole("radio", { name: /C1-v2 · gpt-oss-20b/ }),
    );
    expect(
      await screen.findByRole("heading", { name: /Pendências técnicas \(1\)/ }),
    ).toBeTruthy();
    const scores = document.querySelectorAll(
      ".a09-table td[data-label='Score S34']",
    );
    expect(scores).toHaveLength(3);
    for (const cell of scores) expect(cell.textContent).toBe("não aplicável");
    expect(screen.queryByText("Prioridade S34 · score decrescente")).toBeNull();
    await user.selectOptions(
      screen.getByLabelText("Encaminhamento"),
      "PROCESSING_ERROR",
    );
    expect(screen.getByText(/Mostrando 1 de 3 avaliações/)).toBeTruthy();
    await user.click(screen.getByRole("button", { name: "Limpar filtros" }));
    expect(screen.getByText(/Mostrando 3 de 3 avaliações/)).toBeTruthy();
  });

  it("explains the justification and returns focus when closed", async () => {
    serve();
    const user = await openQueue();
    const trigger = await screen.findByRole("button", {
      name: "Ver justificativa da posição 2 na condição C0",
    });
    await user.click(trigger);
    const heading = await screen.findByRole("heading", {
      name: /Posição 2 · Prioridade S34 preservada/,
    });
    await waitFor(() => expect(document.activeElement).toBe(heading));
    expect(screen.getByText(/a pontuação não foi recalculada/)).toBeTruthy();
    expect(
      screen.getByText(/Prioridade S34 1 \(menção de resistência\)/),
    ).toBeTruthy();
    expect(
      screen.getByText("Nenhuma revisão registrada", { selector: "p" }),
    ).toBeTruthy();
    // Evidência indisponível é explicada, sem navegação fictícia.
    expect(
      screen.getAllByRole("button", { name: "Ver trecho no documento" }),
    ).toHaveLength(1);
    expect(screen.getByText(/nada foi reconstruído/)).toBeTruthy();
    await user.click(
      screen.getByRole("button", { name: /Fechar justificativa/ }),
    );
    await waitFor(() =>
      expect(document.activeElement?.id).toBe(`a09-open-${a09Ids.scored}`),
    );
  });

  it("opens the authorized excerpt in the existing S51 detail", async () => {
    const fetcher = serve();
    const user = await openQueue();
    await user.click(
      await screen.findByRole("button", {
        name: "Ver justificativa da posição 2 na condição C0",
      }),
    );
    await user.click(
      await screen.findByRole("button", { name: "Ver trecho no documento" }),
    );
    const mark = await screen.findByText("carbapenem resistance", {
      selector: "mark",
    });
    expect(mark).toBeTruthy();
    expect(
      urls(fetcher).some((url) => url.includes("/s51/document?condition=C0")),
    ).toBe(true);
    await user.click(screen.getByRole("button", { name: /Voltar à lista/ }));
    await waitFor(() =>
      expect(document.activeElement?.id).toBe("a09-evidence-0"),
    );
  });

  it("shows unavailable, blocked and mismatched states without data", async () => {
    serve({ "/a09/overview": () => json({ state: "A09_UNAVAILABLE" }, 503) });
    await openQueue();
    expect(
      await screen.findByText(
        /Indisponível neste servidor: Fila consultiva A09/,
      ),
    ).toBeTruthy();
    vi.unstubAllGlobals();
    document.body.innerHTML = "";
    serve({
      "/a09/overview": () => json({ state: "VALIDATION_BLOCKED" }, 409),
    });
    await openQueue();
    expect(
      await screen.findByText("Consulta bloqueada pelo contrato"),
    ).toBeTruthy();
    vi.unstubAllGlobals();
    document.body.innerHTML = "";
    serve({
      "/a09/queue": () =>
        json({ ...a09Queue("C0"), manifest_sha256: "0".repeat(64) }),
    });
    await openQueue();
    expect(
      await screen.findByText(
        "A resposta não corresponde à saída A09 consultada.",
      ),
    ).toBeTruthy();
    expect(screen.queryByText("Posição 1")).toBeNull();
  });

  it("never presents calibrated risk or automatic alerts", async () => {
    serve();
    const user = await openQueue();
    await screen.findByRole("heading", { name: /Revisão indicada \(2\)/ });
    await user.click(
      screen.getByRole("button", {
        name: "Ver justificativa da posição 2 na condição C0",
      }),
    );
    await screen.findByRole("heading", { name: /Posição 2/ });
    const text = document.body.textContent?.toLowerCase() ?? "";
    for (const phrase of [
      "risco alto",
      "surto confirmado",
      "alerta urgente",
      "alerta automático",
      "risco calibrado",
    ])
      expect(text).not.toContain(phrase);
  });
});

describe("A09 rights revoked after a successful query", () => {
  /** Servidor autoral cujo bloqueio (409) começa depois das primeiras respostas. */
  function revocable() {
    const state = { blocked: false };
    const blocked = () => json({ state: "VALIDATION_BLOCKED" }, 409);
    const fetcher = serve();
    fetcher.mockImplementation((url: string) => {
      if (state.blocked && (url.includes("/a09/") || url.includes("/s51/")))
        return Promise.resolve(blocked());
      if (url.includes("/a09/overview"))
        return Promise.resolve(json(a09Overview()));
      if (url.includes("/a09/queue"))
        return Promise.resolve(
          json(a09Queue(url.includes("C1-v2") ? "C1-v2" : "C0")),
        );
      if (url.includes("/a09/document"))
        return Promise.resolve(json(a09Document()));
      return Promise.resolve(
        json(url.includes("/s51/document") ? s51Document() : s51Overview()),
      );
    });
    return { state, fetcher };
  }
  function refocus() {
    act(() => {
      focusManager.setFocused(false);
      focusManager.setFocused(true);
    });
  }

  it("clears the queue and justification when a refetch is blocked", async () => {
    const { state } = revocable();
    const user = await openQueue();
    await user.click(
      await screen.findByRole("button", {
        name: "Ver justificativa da posição 2 na condição C0",
      }),
    );
    expect(
      await screen.findByText(/a pontuação não foi recalculada/),
    ).toBeTruthy();
    state.blocked = true;
    refocus();
    expect(
      await screen.findByText("Consulta bloqueada pelo contrato"),
    ).toBeTruthy();
    expect(screen.queryByText(/a pontuação não foi recalculada/)).toBeNull();
    expect(screen.queryByText("Posição 2")).toBeNull();
    expect(screen.queryByText("Posição 1")).toBeNull();
  });

  it("does not reuse a previously loaded condition after revocation", async () => {
    const { state, fetcher } = revocable();
    const user = await openQueue();
    await screen.findByText("Posição 2");
    const picker = await screen.findByRole("group", {
      name: "Condição da fila",
    });
    await user.click(
      within(picker).getByRole("radio", { name: /C1-v2 · gpt-oss-20b/ }),
    );
    await screen.findByRole("heading", { name: /Pendências técnicas \(1\)/ });
    state.blocked = true;
    const before = fetcher.mock.calls.length;
    await user.click(
      within(screen.getByRole("group", { name: "Condição da fila" })).getByRole(
        "radio",
        { name: /C0 · Baseline/ },
      ),
    );
    expect(
      await screen.findByText("Consulta bloqueada pelo contrato"),
    ).toBeTruthy();
    // A fila C0 já vista não volta do cache: houve nova consulta, recusada.
    expect(
      urls(fetcher)
        .slice(before)
        .some((url) => url.includes("/a09/queue?condition=C0")),
    ).toBe(true);
    expect(screen.queryByText("Posição 2")).toBeNull();
  });

  it("removes the S51 excerpt opened from the queue when rights are revoked", async () => {
    const { state } = revocable();
    const user = await openQueue();
    await user.click(
      await screen.findByRole("button", {
        name: "Ver justificativa da posição 2 na condição C0",
      }),
    );
    await user.click(
      await screen.findByRole("button", { name: "Ver trecho no documento" }),
    );
    expect(
      await screen.findByText("carbapenem resistance", { selector: "mark" }),
    ).toBeTruthy();
    state.blocked = true;
    refocus();
    await waitFor(() =>
      expect(
        screen.queryByText("carbapenem resistance", { selector: "mark" }),
      ).toBeNull(),
    );
    expect(
      screen.getAllByText(/Consulta bloqueada|bloqueada pelo contrato/).length,
    ).toBeGreaterThan(0);
  });
});

import { afterEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { QueryClientProvider } from "@tanstack/react-query";
import { App } from "../src/app/App";
import { createQueryClient } from "../src/app/context";
import {
  briefingOverviewSchema,
  briefingPeriodSchema,
} from "../src/services/briefing-contracts";
import {
  briefingArchive,
  briefingOverview,
  briefingPeriod,
} from "./briefing-fixtures";
import { s51Document, s51Overview } from "./s51-fixtures";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status });
function serve(overrides: Partial<Record<string, () => Response>> = {}) {
  const fetcher = vi.fn((url: string) => {
    for (const [pattern, respond] of Object.entries(overrides))
      if (url.includes(pattern)) return Promise.resolve(respond!());
    if (url.includes("/briefing/overview"))
      return Promise.resolve(json(briefingOverview()));
    if (url.includes("/briefing/period?period=archive"))
      return Promise.resolve(json(briefingArchive()));
    if (url.includes("/briefing/period"))
      return Promise.resolve(json(briefingPeriod()));
    return Promise.resolve(
      json(url.includes("/s51/document") ? s51Document() : s51Overview()),
    );
  });
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
}
function openBriefing() {
  const user = userEvent.setup();
  render(
    <QueryClientProvider client={createQueryClient()}>
      <MemoryRouter initialEntries={["/briefing"]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return user;
}
afterEach(() => vi.unstubAllGlobals());

describe("Briefing contracts", () => {
  it("accept the authored fixtures", () => {
    expect(briefingOverviewSchema.safeParse(briefingOverview()).success).toBe(
      true,
    );
    expect(briefingPeriodSchema.safeParse(briefingPeriod()).success).toBe(true);
    expect(briefingPeriodSchema.safeParse(briefingArchive()).success).toBe(
      true,
    );
  });
  it("reject alerts, gold claims, unsafe links and incoherent processing", () => {
    const overview = briefingOverview();
    expect(
      briefingOverviewSchema.safeParse({
        ...overview,
        validity: { ...overview.validity, alert_authorized: true },
      }).success,
    ).toBe(false);
    const period = briefingPeriod();
    const [linked, pending] = period.sources;
    for (const forged of [
      { ...pending, url: "javascript:alert(1)" },
      { ...pending, aries_processed: true },
      { ...linked, e23: null },
    ])
      expect(
        briefingPeriodSchema.safeParse({ ...period, sources: [forged] })
          .success,
      ).toBe(false);
    const content = period.period as { findings: unknown[] };
    expect(
      briefingPeriodSchema.safeParse({
        ...period,
        period: {
          ...period.period,
          findings: [
            { ...(content.findings[0] as object), scientific_status: "GOLD" },
          ],
        },
      }).success,
    ).toBe(false);
  });
});

describe("Briefing page", () => {
  it("is reachable from the navigation", async () => {
    serve();
    openBriefing();
    expect(
      await screen.findByRole("heading", { name: "Briefing ARIES", level: 1 }),
    ).toBeTruthy();
    expect(screen.getByRole("link", { name: /Briefing/ })).toBeTruthy();
  });

  it("shows the archive panorama, provenance and an opened report", async () => {
    serve();
    const user = openBriefing();
    expect(await screen.findByText("Achados nos reportes")).toBeTruthy();
    const table = screen.getByRole("table", { name: /Reportes semanais/ });
    expect(
      within(table).getByText("Execução automática comprovada"),
    ).toBeTruthy();
    expect(within(table).getByText("Reconstrução retrospectiva")).toBeTruthy();
    await user.click(
      screen.getByRole("button", { name: /Abrir o reporte de 23\/10\/2026/ }),
    );
    const detail = await screen.findByRole("region", {
      name: /Authored weekly report 2026-10-23/,
    });
    expect(within(detail).getByText("Linked finding")).toBeTruthy();
    const link = within(detail).getByRole("link", { name: "Pending source" });
    expect(link.getAttribute("target")).toBe("_blank");
    expect(link.getAttribute("rel")).toBe("noopener noreferrer");
    expect(
      within(detail).getByText(/não processado pelos agentes ARIES/),
    ).toBeTruthy();
    expect(within(detail).getByText(/síntese externa do ChatGPT/)).toBeTruthy();
  });

  it("filters by verification and by ARIES processing", async () => {
    serve();
    const user = openBriefing();
    await user.click(
      await screen.findByRole("button", {
        name: /Abrir o reporte de 23\/10\/2026/,
      }),
    );
    await screen.findByText("Unprocessed finding");
    await user.selectOptions(
      screen.getByLabelText("Verificação da fonte"),
      "VERIFIED",
    );
    await waitFor(() =>
      expect(screen.queryByText("Unprocessed finding")).toBeNull(),
    );
    expect(screen.getByText("Linked finding")).toBeTruthy();
    await user.selectOptions(screen.getByLabelText("Verificação da fonte"), "");
    await user.selectOptions(
      screen.getByLabelText("Processamento ARIES"),
      "not-processed",
    );
    await waitFor(() =>
      expect(screen.queryByText("Linked finding")).toBeNull(),
    );
    expect(screen.getByText("Unprocessed finding")).toBeTruthy();
    await user.selectOptions(
      screen.getByLabelText("Proveniência do reporte"),
      "RETROSPECTIVE_RECONSTRUCTION",
    );
    const table = screen.getByRole("table", { name: /Reportes semanais/ });
    expect(
      within(table).queryByText("Execução automática comprovada"),
    ).toBeNull();
  });

  it("opens the existing S51 detail for a document analysed by ARIES", async () => {
    const fetcher = serve();
    const user = openBriefing();
    await user.click(
      await screen.findByRole("button", {
        name: /Abrir o reporte de 23\/10\/2026/,
      }),
    );
    await user.click(
      await screen.findByRole("button", { name: /Analisado pelo ARIES/ }),
    );
    await waitFor(() =>
      expect(
        fetcher.mock.calls.some(([url]) =>
          String(url).includes("/s51/document"),
        ),
      ).toBe(true),
    );
  });

  it("lists E23 documents with their sealed ARIES results", async () => {
    serve();
    const user = openBriefing();
    await user.click(
      await screen.findByRole("radio", { name: /Documentos E23/ }),
    );
    const table = screen.getByRole("table", { name: /Documentos E23/ });
    expect(within(table).getByText("Authored E23 article")).toBeTruthy();
    expect(within(table).getByText(/S34 compatible · S34 1/)).toBeTruthy();
    expect(within(table).getByText(/Relevante \/ —/)).toBeTruthy();
    expect(within(table).getByText(/reportes 23\/10\/2026/)).toBeTruthy();
  });

  it("shows the complementary archive", async () => {
    serve();
    const user = openBriefing();
    await user.click(
      await screen.findByRole("radio", { name: /Acervo complementar/ }),
    );
    expect(await screen.findByText("Archive finding")).toBeTruthy();
  });

  it("discards a period from another briefing record", async () => {
    serve({
      "/briefing/period": () =>
        json({ ...briefingPeriod(), briefing_sha256: "c".repeat(64) }),
    });
    const user = openBriefing();
    await user.click(
      await screen.findByRole("button", {
        name: /Abrir o reporte de 23\/10\/2026/,
      }),
    );
    expect(await screen.findByText(/não corresponde ao Briefing/)).toBeTruthy();
    expect(screen.queryByText("Linked finding")).toBeNull();
  });
});

import { afterEach, describe, expect, it, vi } from "vitest";
import {
  cleanup,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { QueryClientProvider } from "@tanstack/react-query";
import { App } from "../src/app/App";
import { createQueryClient } from "../src/app/context";
import {
  briefingOverviewSchema,
  briefingPeriodSchema,
  briefingPilotSchema,
  PILOT_LABEL,
  pilotDocumentSchema,
} from "../src/services/briefing-contracts";
import {
  briefingArchive,
  briefingOverview,
  briefingPeriod,
  briefingPeriodWithPilot,
  briefingPilot,
  pilotDocument,
  pilotSummary,
} from "./briefing-fixtures";
import {
  c1v2Document,
  c1v2Overview,
  c1v3Document,
  c1v3Overview,
  s51Document,
  s51Overview,
} from "./s51-fixtures";
import { a09Document, a09Overview } from "./a09-fixtures";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status });
function serve(overrides: Partial<Record<string, () => Response>> = {}) {
  const fetcher = vi.fn((url: string) => {
    for (const [pattern, respond] of Object.entries(overrides))
      if (url.includes(pattern)) return Promise.resolve(respond!());
    if (url.includes("/briefing/overview"))
      return Promise.resolve(json(briefingOverview()));
    if (url.includes("/briefing/pilot/document"))
      return Promise.resolve(json(pilotDocument()));
    if (url.includes("/briefing/pilot"))
      return Promise.resolve(json(briefingPilot()));
    if (url.includes("/briefing/period?period=archive"))
      return Promise.resolve(json(briefingArchive()));
    if (url.includes("/briefing/period"))
      return Promise.resolve(json(briefingPeriod()));
    const document = url.includes("/s51/document");
    if (url.includes("condition=C1-v3"))
      return Promise.resolve(json(document ? c1v3Document() : c1v3Overview()));
    if (url.includes("condition=C1-v2"))
      return Promise.resolve(json(document ? c1v2Document() : c1v2Overview()));
    if (url.includes("/a09/overview"))
      return Promise.resolve(json(a09Overview()));
    if (url.includes("/a09/document"))
      return Promise.resolve(json(a09Document()));
    return Promise.resolve(json(document ? s51Document() : s51Overview()));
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
      within(detail).getByText(/sem documento ARIES exibível/),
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
    expect(within(table).getByText(/Relevante \/ Relevante/)).toBeTruthy();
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

  it("renders imported Markdown as escaped text, never HTML or unsafe links", async () => {
    serve();
    const user = openBriefing();
    await user.click(
      await screen.findByRole("button", {
        name: /Abrir o reporte de 23\/10\/2026/,
      }),
    );
    const detail = await screen.findByRole("region", {
      name: /Authored weekly report 2026-10-23/,
    });
    expect(within(detail).getAllByText("description")[0]!.tagName).toBe(
      "STRONG",
    );
    expect(detail.querySelector("script")).toBeNull();
    expect(
      within(detail).getAllByText(/<script>alert\(1\)<\/script>/).length,
    ).toBeGreaterThan(0);
    expect(within(detail).queryByRole("link", { name: "bad" })).toBeNull();
    const good = within(detail).getAllByRole("link", { name: "good" })[0]!;
    expect(good.getAttribute("href")).toBe("https://example.org/x");
    expect(good.getAttribute("rel")).toBe("noopener noreferrer");
    expect(
      within(detail).getAllByText(
        /Dimensões de Saúde Única registradas pelo ChatGPT: humana, animal/,
      ).length,
    ).toBe(1);
  });

  it("keeps partial, summary-only and mention-only reports explicit", async () => {
    for (const [completeness, notice] of [
      ["PARTIAL", /Texto recuperado parcialmente/],
      ["SUMMARY_ONLY", /texto original não foi recuperado/],
      ["MENTION_ONLY", /só é mencionado/],
    ] as const) {
      const period = briefingPeriod();
      serve({
        "/briefing/period": () =>
          json({ ...period, period: { ...period.period, completeness } }),
      });
      const user = openBriefing();
      await user.click(
        await screen.findByRole("button", {
          name: /Abrir o reporte de 23\/10\/2026/,
        }),
      );
      expect(await screen.findByText(notice)).toBeTruthy();
      cleanup();
      vi.unstubAllGlobals();
    }
  });

  it("describes AMR pertinence and One Health scope without new labels", async () => {
    const overview = briefingOverview();
    const doc = overview.documents[0]!;
    doc.conditions.C0!.stages.A05 = {
      status: "SUCCEEDED",
      decision: "classified",
      label: "irrelevant",
    };
    serve({ "/briefing/overview": () => json(overview) });
    const user = openBriefing();
    await user.click(
      await screen.findByRole("button", {
        name: /Abrir o reporte de 23\/10\/2026/,
      }),
    );
    const note = await screen.findByText(
      /Pertinência AMR atribuída pelo A05: C0 Irrelevante/,
    );
    expect(note.textContent).toMatch(
      /outro escopo e não indica erro de classificação/,
    );
  });

  it("shows redacted E23 documents without title or labels", async () => {
    const overview = briefingOverview();
    const original = overview.documents[0]!;
    overview.documents[0] = {
      ...original,
      display_state: "REDACTED",
      title: null,
      publication_date: null,
      conditions: {
        C0: {
          query_identity: original.conditions.C0!.query_identity,
          display_state: "REDACTED",
          stages: {
            A05: { status: "SUCCEEDED" },
            A06: { status: "SUCCEEDED" },
          },
        },
      },
    };
    serve({ "/briefing/overview": () => json(overview) });
    const user = openBriefing();
    await user.click(
      await screen.findByRole("radio", { name: /Documentos E23/ }),
    );
    const table = screen.getByRole("table", { name: /Documentos E23/ });
    expect(within(table).getByText("Título não exibível")).toBeTruthy();
    expect(within(table).getByText(/não exibível \/ —/)).toBeTruthy();
    expect(within(table).queryByText("Authored E23 article")).toBeNull();
  });

  it("warns when display rights could not be revalidated", async () => {
    serve({
      "/briefing/overview": () =>
        json({ ...briefingOverview(), display_revalidated: false }),
    });
    openBriefing();
    expect(await screen.findByText(/não puderam ser revalidados/)).toBeTruthy();
  });

  it("rejects incoherent coverage counts", () => {
    const overview = briefingOverview();
    overview.stats.sources_in_reports_not_processed = 5;
    expect(briefingOverviewSchema.safeParse(overview).success).toBe(false);
  });

  it("shows a source whose E23 link was withdrawn exactly like one without ARIES document", async () => {
    const period = briefingPeriod();
    const [linked, pending] = period.sources;
    const withdrawn = {
      ...linked!,
      e23: null,
      s51a_candidate: null,
      identity_basis: null,
      aries_processed: false,
    };
    serve({
      "/briefing/period": () =>
        json({ ...period, sources: [withdrawn, pending] }),
    });
    const user = openBriefing();
    await user.click(
      await screen.findByRole("button", {
        name: /Abrir o reporte de 23\/10\/2026/,
      }),
    );
    const detail = await screen.findByRole("region", {
      name: /Authored weekly report 2026-10-23/,
    });
    expect(
      within(detail).getByRole("link", { name: "Verified source" }),
    ).toBeTruthy();
    expect(
      within(detail).getAllByText(/sem documento ARIES exibível/).length,
    ).toBe(2);
    expect(
      within(detail).queryByRole("button", { name: /Analisado pelo ARIES/ }),
    ).toBeNull();
    expect(screen.queryByText(/não exibível agora/)).toBeNull();
  });

  it("rejects any leftover withdrawal marker or dangling identity basis", () => {
    const period = briefingPeriod();
    const [linked, pending] = period.sources;
    for (const forged of [
      { ...pending!, e23_redacted: true },
      { ...pending!, identity_basis: "URL_EXACT" },
      { ...linked!, aries_processed: false },
    ])
      expect(
        briefingPeriodSchema.safeParse({ ...period, sources: [forged] })
          .success,
      ).toBe(false);
  });

  it("opens the ARIES analysis from a report finding with sealed evidence", async () => {
    serve();
    const user = openBriefing();
    await user.click(
      await screen.findByRole("button", {
        name: /Abrir o reporte de 23\/10\/2026/,
      }),
    );
    await user.click(
      await screen.findByRole("button", {
        name: /Analisado pelo ARIES · ver análise/,
      }),
    );
    const analysis = await screen.findByRole("region", {
      name: "Authored E23 article",
    });
    const a06 = within(analysis)
      .getByRole("heading", { name: "Extração (A06)" })
      .closest("section")!;
    await waitFor(() =>
      expect(
        within(a06).getAllByText("carbapenem resistance").length,
      ).toBeGreaterThan(0),
    );
    expect(
      within(a06).getAllByText("Nenhum evento candidato registrado.").length,
    ).toBeGreaterThan(0);
    const a08 = within(analysis)
      .getByRole("heading", { name: "Sumarização (A08)" })
      .closest("section")!;
    await waitFor(() =>
      expect(within(a08).getAllByText("Aceito").length).toBeGreaterThan(0),
    );
    const a09 = within(analysis)
      .getByRole("heading", { name: "Priorização consultiva (A09)" })
      .closest("section")!;
    expect(
      await within(a09).findByText(/Prioridade ordinal S34 preservada/),
    ).toBeTruthy();
    expect(
      within(a09).getByText(/Sem avaliação A09 para esta condição/),
    ).toBeTruthy();
    expect(analysis.textContent).toMatch(
      /não comprova revisão humana realizada/,
    );
    expect(analysis.textContent).toMatch(/Nenhuma variante foi selecionada/);
  });

  it("opens the analysis from the E23 documents table", async () => {
    serve();
    const user = openBriefing();
    await user.click(
      await screen.findByRole("radio", { name: /Documentos E23/ }),
    );
    await user.click(
      screen.getByRole("button", { name: /Ver a análise ARIES da posição 1/ }),
    );
    expect(
      await screen.findByRole("region", { name: "Authored E23 article" }),
    ).toBeTruthy();
  });

  it("does not query any content for a document that is not displayable now", async () => {
    const overview = briefingOverview();
    const original = overview.documents[0]!;
    overview.documents[0] = {
      ...original,
      display_state: "REDACTED",
      title: null,
      publication_date: null,
    };
    const fetcher = serve({ "/briefing/overview": () => json(overview) });
    const user = openBriefing();
    await user.click(
      await screen.findByRole("radio", { name: /Documentos E23/ }),
    );
    await user.click(
      screen.getByRole("button", { name: /Ver a análise ARIES da posição 1/ }),
    );
    expect(
      await screen.findByText(
        /direito de exibição deste documento não está ativo/,
      ),
    ).toBeTruthy();
    const urls = fetcher.mock.calls.map(([url]) => String(url));
    expect(
      urls.some((url) => url.includes("/s51/") || url.includes("/a09/")),
    ).toBe(false);
  });

  it("consolidates AMR and One Health by period without new labels", async () => {
    serve();
    openBriefing();
    const table = await screen.findByRole("table", {
      name: "AMR e Saúde Única por período",
    });
    expect(within(table).getAllByText(/animal 1, humana 1/).length).toBe(2);
    expect(within(table).getAllByText("relevante 1 / relevante 1").length).toBe(
      2,
    );
    expect(within(table).getAllByText(/Reported finding 2/).length).toBe(2);
  });
});

describe("Briefing pilot E3-B (E3-D)", () => {
  async function openPilotTab(user: ReturnType<typeof userEvent.setup>) {
    await user.click(await screen.findByRole("radio", { name: /Piloto E3-B/ }));
    return screen.findByRole("table", { name: "Documentos do piloto E3-B" });
  }

  it("accepts the authored pilot fixtures and refuses incoherent ones", () => {
    expect(briefingPilotSchema.safeParse(briefingPilot()).success).toBe(true);
    expect(pilotDocumentSchema.safeParse(pilotDocument()).success).toBe(true);
    const counts = briefingPilot();
    counts.pilot!.counts.not_displayable = 5;
    expect(briefingPilotSchema.safeParse(counts).success).toBe(false);
    const link = briefingPeriodWithPilot();
    link.sources[1]!.pilot_identity_basis = null;
    expect(briefingPeriodSchema.safeParse(link).success).toBe(false);
    const priority = pilotDocument();
    (
      priority.s34 as unknown as { review_performed: boolean }
    ).review_performed = true;
    expect(pilotDocumentSchema.safeParse(priority).success).toBe(false);
    const label = briefingPilot();
    (label.pilot as unknown as { label: string }).label = "Validado";
    expect(briefingPilotSchema.safeParse(label).success).toBe(false);
  });

  it("lists the pilot documents apart from E23, with the mandatory label", async () => {
    serve();
    const user = openBriefing();
    const table = await openPilotTab(user);
    expect(within(table).getByText("Authored pilot article")).toBeTruthy();
    expect(within(table).getByText("Authored reserve article")).toBeTruthy();
    expect(within(table).getByText(/reserva no lugar de T3/)).toBeTruthy();
    expect(screen.getAllByText(PILOT_LABEL).length).toBeGreaterThan(0);
    expect(screen.getByText(/Diagnóstico operacional do piloto/)).toBeTruthy();
    expect(screen.getByText(/não encontrou resultado/)).toBeTruthy();
    // T3 é diagnóstico, nunca um terceiro documento analisado.
    expect(within(table).queryByText(/T3$/)).toBeNull();
    expect(screen.queryByText(/C1-v3/)).toBeNull();
  });

  it("shows each agent result without new scientific labels", async () => {
    serve();
    const user = openBriefing();
    const table = await openPilotTab(user);
    await user.click(
      within(table).getByRole("button", { name: /análise do piloto de T1/ }),
    );
    const detail = await screen.findByRole("region", {
      name: "Authored pilot article",
    });
    expect(within(detail).getByText("Pertinente a AMR")).toBeTruthy();
    expect(
      within(detail).getByText(/nenhum evento candidato registrado/),
    ).toBeTruthy();
    expect(within(detail).getByText("Authored first sentence.")).toBeTruthy();
    expect(within(detail).getByText(/Estruturalmente válido/)).toBeTruthy();
    expect(
      within(detail).getByText(/Não é probabilidade nem risco/),
    ).toBeTruthy();
    expect(within(detail).getByText(/indicada · não\s+realizada/)).toBeTruthy();
    expect(
      within(detail).getByText(/revisão humana não realizada/),
    ).toBeTruthy();
    expect(
      within(detail).getByText(/s-pending · identidade exata/),
    ).toBeTruthy();
  });

  it("never shows an invalid summary as a summary", async () => {
    const invalid = pilotDocument();
    invalid.a08!.structurally_valid = false;
    serve({ "/briefing/pilot/document": () => json(invalid) });
    const user = openBriefing();
    const table = await openPilotTab(user);
    await user.click(
      within(table).getByRole("button", { name: /análise do piloto de T1/ }),
    );
    const detail = await screen.findByRole("region", {
      name: "Authored pilot article",
    });
    expect(within(detail).getByText(/Estruturalmente inválido/)).toBeTruthy();
    expect(within(detail).queryByText("Authored first sentence.")).toBeNull();
  });

  it("explains empty, unconfigured and failed states", async () => {
    const empty = briefingPilot([], 2);
    empty.pilot!.available = true;
    serve({ "/briefing/pilot": () => json(empty) });
    let user = openBriefing();
    await user.click(await screen.findByRole("radio", { name: /Piloto E3-B/ }));
    expect(
      await screen.findByText(/Nenhum documento do piloto exibível agora/),
    ).toBeTruthy();
    expect(screen.getByText(/2 não exibíveis por direitos agora/)).toBeTruthy();
    cleanup();

    const unconfigured = { ...briefingPilot(), pilot: null };
    serve({ "/briefing/pilot": () => json(unconfigured) });
    user = openBriefing();
    await user.click(await screen.findByRole("radio", { name: /Piloto E3-B/ }));
    expect(
      await screen.findByText(/não está configurado neste portal/),
    ).toBeTruthy();
    cleanup();

    serve({ "/briefing/pilot": () => json({ error: "x" }, 503) });
    user = openBriefing();
    await user.click(await screen.findByRole("radio", { name: /Piloto E3-B/ }));
    expect(await screen.findByRole("alert")).toBeTruthy();
  });

  it("treats a document hidden after listing as not displayable", async () => {
    serve({
      "/briefing/pilot/document": () => json({ error: "NOT_FOUND" }, 404),
    });
    const user = openBriefing();
    const table = await openPilotTab(user);
    await user.click(
      within(table).getByRole("button", { name: /análise do piloto de T1/ }),
    );
    expect(
      await screen.findByRole("heading", {
        name: "Documento do piloto não exibível agora",
      }),
    ).toBeTruthy();
    expect(screen.queryByText("Authored first sentence.")).toBeNull();
  });

  it("navigates from a report source to the pilot document", async () => {
    serve({ "/briefing/period": () => json(briefingPeriodWithPilot()) });
    const user = openBriefing();
    await user.click(
      await screen.findByRole("button", {
        name: /Abrir o reporte de 23\/10\/2026/,
      }),
    );
    const detail = await screen.findByRole("region", {
      name: /Authored weekly report 2026-10-23/,
    });
    expect(
      within(detail).getByText(/1 com documento do piloto E3-B/),
    ).toBeTruthy();
    await user.click(
      within(detail).getByRole("button", { name: /Processado no piloto E3-B/ }),
    );
    expect(
      await screen.findByRole("region", { name: "Authored pilot article" }),
    ).toBeTruthy();
    await user.selectOptions(
      screen.getByLabelText("Processamento ARIES"),
      "pilot",
    );
    await waitFor(() =>
      expect(screen.queryByText("Linked finding")).toBeNull(),
    );
    expect(screen.getByText("Unprocessed finding")).toBeTruthy();
  });

  it("does not mark a source whose pilot document is hidden", async () => {
    serve({
      "/briefing/pilot": () =>
        json(briefingPilot([pilotSummary("R1", "Only reserve")], 1)),
    });
    const user = openBriefing();
    await user.click(
      await screen.findByRole("button", {
        name: /Abrir o reporte de 23\/10\/2026/,
      }),
    );
    const detail = await screen.findByRole("region", {
      name: /Authored weekly report 2026-10-23/,
    });
    expect(
      within(detail).queryByRole("button", {
        name: /Processado no piloto E3-B/,
      }),
    ).toBeNull();
    expect(
      within(detail).getAllByText(/sem documento ARIES exibível/).length,
    ).toBe(1);
  });
});

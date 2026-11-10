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
const otherIdentity = H("2");

/** Documento autoral com achados vinculados, não vinculados e A09 parcial. */
function richDocument(): S50Document {
  const value = s50Document();
  const doc = value.document;
  doc.processing.agents.extraction.result = {
    mentions: [
      {
        mention_id: "m1",
        category: "resistance",
        text: "carbapenem-resistant",
      },
      { mention_id: "m2", category: "microorganism", text: "Klebsiella" },
      { category: "date", text: "September 2026" },
    ],
    events: [
      {
        event_id: "e1",
        event_type: "resistance_detection",
        text: "no resistance was detected",
        negation: "explicit",
        uncertainty: "not_detected",
        state: "TEXTUAL_CANDIDATE_NOT_CONFIRMED",
        rule_id: "rule-a",
      },
      {
        event_id: "e2",
        event_type: "outbreak",
        text: "a possible outbreak",
        negation: "not_detected",
        uncertainty: "explicit",
        state: "TEXTUAL_CANDIDATE_NOT_CONFIRMED",
        rule_id: "rule-a",
      },
    ],
  };
  doc.evidence = [
    {
      evidence_id: H("c"),
      stage: "classification",
      kind: "literal_span",
      span: { field: "normalized_title", start: 0, end: 31 },
    },
    {
      evidence_id: H("a"),
      stage: "extraction",
      kind: "mention",
      mention_id: "m1",
      category: "resistance",
      text: "carbapenem-resistant",
      span: { field: "prepared_text", start: 22, end: 42 },
    },
    {
      evidence_id: H("b"),
      stage: "extraction",
      kind: "event_candidate",
      event_id: "e1",
      event_type: "resistance_detection",
      text: "no resistance was detected",
      negation: "explicit",
      uncertainty: "not_detected",
      span: { field: "prepared_text", start: 60, end: 86 },
    },
  ];
  doc.processing.a09 = {
    score: 1,
    alert_authorized: false,
    state: "S34_COMPATIBLE",
    requires_human_review: true,
  };
  doc.processing.a09_explanation = {
    schema: "s50-a09-explanation-v1",
    eligibility: "ELIGIBLE",
    review_status: "REQUIRED",
    review_performed: "NOT_OBSERVED",
    reference_status: "NOT_AVAILABLE",
    assessment_sha256: H("9"),
    references: [
      { kind: "mention", id: "m1", evidence_id: H("a") },
      { kind: "event", id: "e2" },
    ],
    event_reviews: [],
  };
  return value;
}
function twoItemOverview(): S50Overview {
  const base = s50Overview();
  const item = base.items[0]!;
  return {
    ...base,
    batch: { ...base.batch, documents: 2, counts: { COMPLETE: 2 } },
    items: [
      item,
      {
        ...item,
        query_identity: otherIdentity,
        document_id: "author-fixture-2",
      },
    ],
  };
}
function serve(docs: Record<string, S50Document>, overview = s50Overview()) {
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
}
function mount() {
  render(
    <QueryClientProvider client={createQueryClient()}>
      <MemoryRouter initialEntries={["/s50"]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}
async function open(name = "author-fixture-1") {
  await userEvent.click(
    await screen.findByRole("button", { name: `Abrir ${name}` }),
  );
  await screen.findByRole("heading", { level: 2, name });
}
const inspector = () =>
  screen.getByRole("region", { name: "Inspetor de evidência" });
const findings = () =>
  screen
    .getByRole("heading", { name: "Achados da extração" })
    .closest("section")!;

describe("UX-02 findings and evidence exploration", () => {
  it("renders mentions and candidate events with qualifiers and link states", async () => {
    serve({ [queryIdentity]: richDocument() });
    mount();
    await open();
    const panel = within(findings());
    expect(panel.getAllByText(/Evento candidato/).length).toBe(2);
    expect(
      panel.getByText("Detecção de resistência relatada no texto"),
    ).toBeTruthy();
    expect(panel.getByText("Negação: negação explícita no texto")).toBeTruthy();
    expect(
      panel.getByText("Incerteza: incerteza explícita no texto"),
    ).toBeTruthy();
    expect(panel.getAllByText(/não é confirmação epidemiológica/)).toHaveLength(
      2,
    );
    expect(
      panel.getByRole("region", { name: "Menções: Resistência" }),
    ).toBeTruthy();
    expect(panel.getByRole("region", { name: "Menções: Data" })).toBeTruthy();
    expect(
      panel.getAllByText("Evidência vinculada não disponível").length,
    ).toBe(2); // m2 e e2
    expect(
      panel.getByText("Sem identificador para vincular evidência"),
    ).toBeTruthy();
    expect(panel.queryByText(/confirmado$/)).toBeNull();
  });
  it("opens linked evidence from a finding and returns focus to it", async () => {
    serve({ [queryIdentity]: richDocument() });
    mount();
    await open();
    const trigger = screen.getByRole("button", {
      name: "Ver evidência de “carbapenem-resistant”",
    });
    await userEvent.click(trigger);
    const heading = within(inspector()).getByRole("heading", { level: 3 });
    await waitFor(() => expect(document.activeElement).toBe(heading));
    expect(heading.textContent).toBe("Menção textual");
    expect(within(inspector()).getByText("carbapenem-resistant")).toBeTruthy();
    expect(within(inspector()).getByText(/caracteres/).textContent).toContain(
      "22–42",
    );
    expect(trigger.textContent).toContain("Em inspeção");
    await userEvent.click(
      within(inspector()).getByRole("button", { name: "Voltar à menção" }),
    );
    expect(document.activeElement).toBe(trigger);
  });
  it("navigates by keyboard from event to evidence and back to the finding", async () => {
    serve({ [queryIdentity]: richDocument() });
    mount();
    await open();
    screen
      .getByRole("button", {
        name: "Ver evidência de “no resistance was detected”",
      })
      .focus();
    await userEvent.keyboard("{Enter}");
    const heading = within(inspector()).getByRole("heading", { level: 3 });
    await waitFor(() => expect(document.activeElement).toBe(heading));
    expect(heading.textContent).toBe("Evento candidato · não confirmado");
    within(inspector())
      .getByRole("button", {
        name: "Ir ao evento “no resistance was detected”",
      })
      .focus();
    await userEvent.keyboard("{Enter}");
    expect(document.activeElement?.id).toBe("finding-event-0");
  });
  it("shows position only when the literal span is not provided", async () => {
    serve({ [queryIdentity]: richDocument() });
    mount();
    await open();
    const list = screen.getByRole("list", { name: "Lista de evidências" });
    await userEvent.click(within(list).getAllByRole("button")[0]!);
    expect(
      within(inspector()).getByText(
        /Trecho literal não disponibilizado pela projeção; apenas a posição/,
      ),
    ).toBeTruthy();
    expect(within(inspector()).getByText(/título normalizado/)).toBeTruthy();
    expect(
      within(inspector()).getByText(
        "Nenhum achado vinculado explicitamente a esta evidência.",
      ),
    ).toBeTruthy();
  });
  it("links A09 only to confirmed evidence and reports partial support", async () => {
    serve({ [queryIdentity]: richDocument() });
    mount();
    await open();
    const a09 = screen
      .getByRole("heading", { name: "Situação consultiva · A09" })
      .closest("section")!;
    const links = within(a09).getAllByRole("link", {
      name: "Ver evidência permitida",
    });
    expect(links).toHaveLength(1);
    expect(
      within(a09).getByText(/evidência não informada pela explicação/),
    ).toBeTruthy();
    expect(within(a09).getByText(/Suporte parcial: 1 de 2/)).toBeTruthy();
    await userEvent.click(links[0]!);
    expect(
      within(inspector()).getByText("Referenciada pela explicação A09"),
    ).toBeTruthy();
    await userEvent.click(
      within(inspector()).getByRole("button", {
        name: "Voltar à explicação A09",
      }),
    );
    expect(document.activeElement).toBe(links[0]);
  });
  it("never renders evidence anchors without an existing target", async () => {
    serve({ [queryIdentity]: richDocument() });
    mount();
    await open();
    const anchors = document.querySelectorAll('a[href^="#evidence-"]');
    expect(anchors.length).toBeGreaterThan(0);
    anchors.forEach((anchor) => {
      const id = anchor.getAttribute("href")!.slice(1);
      expect(document.getElementById(id)).not.toBeNull();
    });
  });
  it("rejects A09 references that point to another finding", async () => {
    const value = richDocument();
    value.document.processing.a09_explanation!.references = [
      { kind: "event", id: "e1", evidence_id: H("a") },
    ];
    serve({ [queryIdentity]: value });
    mount();
    await open();
    expect(
      screen.getByText(
        /referência não corresponde a uma evidência deste documento/,
      ),
    ).toBeTruthy();
    expect(
      screen.queryByRole("link", { name: "Ver evidência permitida" }),
    ).toBeNull();
  });
  it("filters findings by type, link and qualifiers", async () => {
    serve({ [queryIdentity]: richDocument() });
    mount();
    await open();
    const panel = within(findings());
    await userEvent.click(panel.getByRole("button", { name: /^Eventos/ }));
    expect(panel.queryByText("Klebsiella")).toBeNull();
    expect(panel.getByText(/Mostrando 2 de 5 achados/)).toBeTruthy();
    await userEvent.click(panel.getByRole("button", { name: /^Todos/ }));
    await userEvent.click(panel.getByLabelText("Com evidência vinculada"));
    expect(panel.getByText(/Mostrando 2 de 5 achados/)).toBeTruthy();
    await userEvent.click(panel.getByLabelText("Com evidência vinculada"));
    await userEvent.click(
      panel.getByLabelText("Negação ou incerteza explícitas"),
    );
    expect(panel.getByText(/Mostrando 2 de 5 achados/)).toBeTruthy();
    expect(panel.queryByText("carbapenem-resistant")).toBeNull();
    await userEvent.click(
      panel.getByRole("button", { name: "Limpar filtros" }),
    );
    expect(panel.getByText(/Mostrando 5 de 5 achados/)).toBeTruthy();
  });
  it("reports incompatible lists without inventing findings", async () => {
    const value = richDocument();
    value.document.processing.agents.extraction.result = {
      mentions: "broken",
      events: [{ event_id: 3 }],
    };
    serve({ [queryIdentity]: value });
    mount();
    await open();
    expect(
      screen.getByText(/Ausência lexical não comprova ausência de resistência/),
    ).toBeTruthy();
    expect(
      screen.getByText(/Lista de eventos em formato incompatível/),
    ).toBeTruthy();
    expect(
      screen.getByText(/Lista de menções em formato incompatível/),
    ).toBeTruthy();
  });
  it("keeps redacted documents free of findings and evidence", async () => {
    serve({ [queryIdentity]: s50Document(true) }, s50Overview(undefined, true));
    mount();
    await open();
    expect(
      screen.getByText("Achados redigidos pelos direitos de exibição."),
    ).toBeTruthy();
    expect(
      screen.getByText("Evidências redigidas pelos direitos de exibição."),
    ).toBeTruthy();
    expect(screen.queryByRole("button", { name: /Ver evidência/ })).toBeNull();
    expect(screen.queryByText("Resistance was not detected")).toBeNull();
  });
  it("resets the inspection when another document is opened", async () => {
    const second = s50Document();
    second.query_identity = otherIdentity;
    second.document.identity.document_id = "author-fixture-2";
    second.document.evidence = [
      {
        evidence_id: H("e"),
        stage: "summarization",
        kind: "summary_source",
        text: "Second document source sentence",
      },
    ];
    serve(
      { [queryIdentity]: richDocument(), [otherIdentity]: second },
      twoItemOverview(),
    );
    mount();
    await open();
    await userEvent.click(
      screen.getByRole("button", {
        name: "Ver evidência de “carbapenem-resistant”",
      }),
    );
    await open("author-fixture-2");
    expect(
      within(inspector()).getByText("Second document source sentence"),
    ).toBeTruthy();
    expect(
      within(inspector()).queryByRole("button", { name: /Voltar/ }),
    ).toBeNull();
    expect(screen.queryByText("carbapenem-resistant")).toBeNull();
  });
  it("reveals a mention hidden by the 12-item limit when going to it", async () => {
    // Regressão: "Ir à menção" para uma menção além do limite não tinha alvo.
    const value = richDocument();
    const mentions = Array.from({ length: 14 }, (_, i) => ({
      mention_id: `r${i}`,
      category: "resistance",
      text: `resistant isolate ${i}`,
    }));
    value.document.processing.agents.extraction.result = {
      mentions,
      events: [],
    };
    value.document.evidence = [
      {
        evidence_id: H("d"),
        stage: "extraction",
        kind: "mention",
        mention_id: "r13",
        text: "resistant isolate 13",
      },
    ];
    serve({ [queryIdentity]: value });
    mount();
    await open();
    expect(document.getElementById("finding-mention-13")).toBeNull();
    await userEvent.click(
      within(inspector()).getByRole("button", {
        name: "Ir à menção “resistant isolate 13”",
      }),
    );
    await waitFor(() =>
      expect(document.activeElement?.id).toBe("finding-mention-13"),
    );
  });
  it("returns to a mention hidden by a filter after inspection", async () => {
    // Regressão: alterar filtros durante a inspeção removia o acionador.
    serve({ [queryIdentity]: richDocument() });
    mount();
    await open();
    await userEvent.click(
      screen.getByRole("button", {
        name: "Ver evidência de “carbapenem-resistant”",
      }),
    );
    await userEvent.click(
      within(findings()).getByRole("button", { name: /^Eventos/ }),
    );
    expect(document.getElementById("finding-action-mention-0")).toBeNull();
    await userEvent.click(
      within(inspector()).getByRole("button", { name: "Voltar à menção" }),
    );
    await waitFor(() =>
      expect(document.activeElement?.id).toBe("finding-action-mention-0"),
    );
    expect(
      within(findings()).getByText(/Mostrando 5 de 5 achados/),
    ).toBeTruthy();
  });
});

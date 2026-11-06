import { describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { QueryClientProvider } from "@tanstack/react-query";
import { App } from "../src/app/App";
import { createQueryClient } from "../src/app/context";
import { s50Document, s50Overview } from "./s50-fixtures";

function mount() {
  const client = createQueryClient();
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={["/s50"]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return client;
}
function mockS50(redacted = false) {
  vi.stubGlobal(
    "fetch",
    vi.fn((url: string) =>
      Promise.resolve(
        new Response(
          JSON.stringify(
            url.includes("s50/document")
              ? s50Document(redacted)
              : s50Overview("PROSPECTIVE_BATCH", redacted),
          ),
        ),
      ),
    ),
  );
}
describe("S50-A read-only results", () => {
  it("navigates to the overview and renders allowed detail, evidence, RAG and A09", async () => {
    mockS50();
    mount();
    expect(
      await screen.findByRole("heading", { name: "Resultados persistidos" }),
    ).toBeTruthy();
    expect(await screen.findByText("author-fixture-1")).toBeTruthy();
    await userEvent.click(
      screen.getByRole("button", { name: "Abrir author-fixture-1" }),
    );
    expect(await screen.findByText("A05 · Classificação")).toBeTruthy();
    expect(screen.getByText("Resistance was not detected")).toBeTruthy();
    expect(screen.getByText(/Negação: NEGATED/)).toBeTruthy();
    expect(screen.getByText(/chunk-authored-1/)).toBeTruthy();
    expect(
      screen.getByText(/incluídos 1 · enviados 0 · citados 0/),
    ).toBeTruthy();
    expect(screen.getByText("alert_authorized=false")).toBeTruthy();
    expect(screen.getByText("NOT_PERFORMED")).toBeTruthy();
  });
  it("keeps keyboard focus and activates a document without pointer input", async () => {
    mockS50();
    mount();
    const source = await screen.findByRole("combobox", {
      name: "Origem S50-A",
    });
    source.focus();
    expect(document.activeElement).toBe(source);
    const open = await screen.findByRole("button", {
      name: "Abrir author-fixture-1",
    });
    open.focus();
    await userEvent.keyboard("{Enter}");
    expect(await screen.findByText("A05 · Classificação")).toBeTruthy();
    expect(document.activeElement).toBe(open);
  });
  it("shows redaction and never renders protected result content", async () => {
    mockS50(true);
    mount();
    await screen.findByText("Redigido");
    await userEvent.click(
      screen.getByRole("button", { name: "Abrir author-fixture-1" }),
    );
    expect(
      await screen.findByText("Conteúdo redigido pelos direitos de exibição."),
    ).toBeTruthy();
    expect(screen.queryByText("Resistance was not detected")).toBeNull();
    expect(
      screen.getAllByText("Resultado indisponível ou não executado."),
    ).toHaveLength(3);
  });
  it("keeps abstention, invalid response and skipped stages distinct", async () => {
    const doc = s50Document();
    doc.document.processing.agents.classification.result = {
      decision: "abstained",
      label: null,
      reason_code: "INSUFFICIENT_EVIDENCE",
    };
    doc.document.processing.agents.extraction = {
      status: "INVALID_RESPONSE",
      error: "INVALID_RESPONSE",
      result: null,
    };
    doc.document.processing.agents.summarization = {
      status: "SKIPPED",
      error: null,
      result: null,
    };
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string) =>
        Promise.resolve(
          new Response(
            JSON.stringify(url.includes("s50/document") ? doc : s50Overview()),
          ),
        ),
      ),
    );
    mount();
    await screen.findByText("author-fixture-1");
    await userEvent.click(
      screen.getByRole("button", { name: "Abrir author-fixture-1" }),
    );
    expect(await screen.findByText("abstained")).toBeTruthy();
    expect(screen.getAllByText("INVALID_RESPONSE").length).toBeGreaterThan(0);
    expect(screen.getByText("SKIPPED")).toBeTruthy();
  });
  it("cancels the old source and removes its cached data", async () => {
    let finish: (value: Response) => void = () => undefined;
    let oldSignal: AbortSignal | undefined;
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string, options: RequestInit) => {
        if (url.includes("PROSPECTIVE_BATCH")) {
          oldSignal = options.signal ?? undefined;
          return new Promise<Response>((resolve) => {
            finish = resolve;
          });
        }
        return Promise.resolve(
          new Response(JSON.stringify(s50Overview("FUNCTIONAL_BATCH"))),
        );
      }),
    );
    const client = mount();
    await userEvent.selectOptions(
      screen.getByRole("combobox", { name: "Origem S50-A" }),
      "FUNCTIONAL_BATCH",
    );
    expect(await screen.findByText("author-fixture-1")).toBeTruthy();
    expect(oldSignal?.aborted).toBe(true);
    expect(
      client.getQueryData(["s50", "PROSPECTIVE_BATCH", "overview"]),
    ).toBeUndefined();
    finish(new Response(JSON.stringify(s50Overview())));
  });
  it("replaces all S50 content with a sanitized backend failure", async () => {
    const fetcher = vi
      .fn()
      .mockResolvedValueOnce(new Response(JSON.stringify(s50Overview())))
      .mockResolvedValue(new Response("private path", { status: 409 }));
    vi.stubGlobal("fetch", fetcher);
    mount();
    await screen.findByText("author-fixture-1");
    await userEvent.click(
      screen.getByRole("button", { name: "Abrir author-fixture-1" }),
    );
    expect(await screen.findByRole("alert")).toBeTruthy();
    expect(screen.queryByText("private path")).toBeNull();
    await waitFor(() =>
      expect(screen.queryByText("author-fixture-1")).toBeNull(),
    );
  });
  it("preserves the historical S35/S37 source selector outside S50-A", async () => {
    mockS50();
    mount();
    expect(
      screen.queryByRole("combobox", { name: "Origem dos resultados" }),
    ).toBeNull();
    await userEvent.click(screen.getByRole("link", { name: "Visão geral" }));
    expect(
      screen.getByRole("combobox", { name: "Origem dos resultados" }),
    ).toBeTruthy();
  });
});

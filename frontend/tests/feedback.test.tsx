import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { S50Feedback } from "../src/features/S50Feedback";
import { feedbackAllowed } from "../dev/feedback";
import { allowedRequest } from "../dev/security";
import { s50Document } from "./s50-fixtures";

const request = {
  method: "POST",
  url: "/feedback/events",
  headers: {
    host: "127.0.0.1:5173",
    origin: "http://127.0.0.1:5173",
    "content-type": "application/json",
    "x-aries-feedback": "1",
    authorization: "Bearer test",
  },
};
describe("S50-B isolated browser boundary", () => {
  it("allows only explicit feedback and preserves readonly API", () => {
    expect(feedbackAllowed(request, 5173)).toBe(true);
    expect(allowedRequest(request, 5173)).toBe(false);
  });
  it.each([
    { url: "/api/s50/document" },
    { url: "/feedback/events/other" },
    { url: "/feedback/events?x=1" },
    { method: "DELETE" },
    { headers: { ...request.headers, origin: "https://external.invalid" } },
    { headers: { ...request.headers, host: "evil.invalid" } },
    { headers: { ...request.headers, "sec-fetch-site": "cross-site" } },
    { headers: { ...request.headers, "x-aries-feedback": undefined } },
    { headers: { ...request.headers, origin: undefined } },
    { headers: { ...request.headers, cookie: "ambient=credential" } },
  ])("rejects %j", (change) => {
    expect(feedbackAllowed({ ...request, ...change }, 5173)).toBe(false);
  });
});

describe("S50-B feedback UI (synthetic transport)", () => {
  it("hides review for redacted rows", () => {
    render(<S50Feedback value={s50Document(true)} />);
    expect(screen.queryByText("Autenticar para revisão")).toBeNull();
  });
  it("authenticates, records and displays backend actor and history", async () => {
    const view = s50Document();
    const event: Record<string, unknown> = {
      event_sha256: "d".repeat(64),
      operator: "TEST_ONLY_OPERATOR",
      created_at: "2026-11-06T12:00:00Z",
      decision: "INCONCLUSIVE",
      rationale: "Synthetic decision",
      provenance: "TEST_ONLY",
      alert_authorized: false,
    };
    let recorded = false;
    const mock = vi.fn(async (_url: string, options: RequestInit) => {
      if (options.method === "POST") {
        const body = JSON.parse(options.body as string);
        expect(body.reviewer_id).toBeUndefined();
        expect(body.operator).toBeUndefined();
        expect(options.credentials).toBe("omit");
        recorded = true;
        // O servidor real devolve o request_id da requisição; a resposta só é
        // aceita como confirmação quando corresponde à tentativa enviada.
        event.request_id = body.request_id;
        return new Response(JSON.stringify(event));
      }
      return new Response(
        JSON.stringify({
          operator: "TEST_ONLY_OPERATOR",
          ticket: {},
          signature: "sig",
          history: recorded ? [event] : [],
          decisions: ["INCONCLUSIVE"],
          alert_authorized: false,
          view,
        }),
      );
    });
    vi.stubGlobal("fetch", mock);
    render(<S50Feedback value={view} />);
    await userEvent.type(
      screen.getByLabelText("Token local do operador"),
      "test-token",
    );
    await userEvent.click(
      screen.getByRole("button", { name: "Autenticar para revisão" }),
    );
    await screen.findByText("Operador autenticado: TEST_ONLY_OPERATOR");
    await userEvent.type(
      screen.getByLabelText(/Justificativa/),
      "Synthetic decision",
    );
    await userEvent.click(
      screen.getByRole("button", { name: "Registrar feedback" }),
    );
    // UX-04: o código técnico HUMAN_FEEDBACK_RECORDED virou confirmação
    // legível; a intenção (registro confirmado + histórico relido + caminho
    // corretivo) é preservada.
    expect(await screen.findByText("Registro confirmado")).toBeTruthy();
    expect(await screen.findByText(/Histórico atualizado/)).toBeTruthy();
    expect(screen.getAllByText("Synthetic decision").length).toBeGreaterThan(0);
    await userEvent.click(
      screen.getByRole("button", { name: "Registrar correção" }),
    );
    expect(
      await screen.findByRole("button", {
        name: "Registrar revisão corretiva",
      }),
    ).toBeTruthy();
  });
  it("rejects an authenticated context with a different observed document", async () => {
    const view = s50Document();
    const changed = s50Document();
    changed.document.identity.document_version = "changed";
    vi.stubGlobal(
      "fetch",
      vi.fn(
        async () =>
          new Response(
            JSON.stringify({
              operator: "TEST_ONLY_OPERATOR",
              ticket: {},
              signature: "sig",
              history: [],
              decisions: ["INCONCLUSIVE"],
              alert_authorized: false,
              view: changed,
            }),
          ),
      ),
    );
    render(<S50Feedback value={view} />);
    await userEvent.type(
      screen.getByLabelText("Token local do operador"),
      "test-token",
    );
    await userEvent.click(
      screen.getByRole("button", { name: "Autenticar para revisão" }),
    );
    expect((await screen.findByRole("alert")).textContent).toContain(
      "Documento mudou",
    );
    expect(screen.queryByText("Registrar feedback")).toBeNull();
  });
});

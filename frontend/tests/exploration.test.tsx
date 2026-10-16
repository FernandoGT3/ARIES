import { describe, expect, it, vi } from "vitest";
import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { QueryClientProvider } from "@tanstack/react-query";
import { App } from "../src/app/App";
import { createQueryClient } from "../src/app/context";
import { api } from "../src/services/api";
import {
  evidenceSchema,
  overviewSchema,
  type EvidenceResponse,
} from "../src/services/contracts";
import {
  loadDocuments,
  loadEvidence,
  references,
  checkEvidence,
} from "../src/services/exploration";
import {
  initialFilters,
  matchesItem,
} from "../src/components/InvestigationFilters";
import { EvidenceView } from "../src/components/EvidenceView";
import { document, item, overview } from "./fixtures";

function evidence(): EvidenceResponse {
  return {
    presentation_version: "functional-demo-integration-v1",
    bundle_kind: "PROSPECTIVE_S37",
    query_identity: item().query_identity,
    document_id: item().document_id,
    document_version: "test-v1",
    prepared_id: "prepared-fixture",
    stage: "classification",
    coordinate_system: "PREPARED_UNICODE_CODEPOINTS_HALF_OPEN",
    evidence: { field: "prepared_text", start: 0, end: 5 },
    text: "Texto",
  };
}
function withQueue() {
  const result = overview();
  result.queue = {
    schema_version: "test-queue",
    human_review_performed: false,
    alert_authorized: false,
    review_items: [
      {
        query_identity: item().query_identity,
        document_id: item().document_id,
        document_version: "test-v1",
        prepared_id: "prepared-fixture",
        result_id: "queue-result",
        result_sha256: "queue-hash",
        review_priority: 1,
        alert_authorized: false,
        decision: { review_priority: 1, reason_code: "TEST_REVIEW_REASON" },
      },
    ],
  };
  return result;
}
function mount(path: string) {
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
function transport(data = withQueue(), detail = document()) {
  const fn = vi.fn((url: string) => {
    const u = new URL(url, "http://127.0.0.1");
    const body = u.pathname.endsWith("overview")
      ? data
      : u.pathname.endsWith("document")
        ? detail
        : { ...evidence(), stage: u.searchParams.get("stage") };
    return Promise.resolve(new Response(JSON.stringify(body)));
  });
  vi.stubGlobal("fetch", fn);
  return fn;
}
async function openLiterals() {
  await userEvent.click(
    await screen.findByRole("button", { name: "Carregar referências" }),
  );
  await userEvent.click(
    await screen.findByRole("button", { name: /Carregar até 8 trechos/ }),
  );
  await screen.findByRole("button", { name: "Inspecionar trecho 1" });
}
describe("S40 contracts and bounded queries", () => {
  it("keeps queue order and rejects broken version/score/identity", () => {
    const data = withQueue();
    expect(overviewSchema.parse(data).queue?.review_items[0]?.result_id).toBe(
      "queue-result",
    );
    for (const patch of [
      { document_version: "wrong" },
      { review_priority: 0 },
      { query_identity: "wrong" },
    ]) {
      const altered = structuredClone(data);
      Object.assign(altered.queue!.review_items[0]!, patch);
      expect(overviewSchema.safeParse(altered).success).toBe(false);
    }
  });
  it("rejects historical identity alias and authorized alert", () => {
    expect(
      overviewSchema.safeParse(overview([item()], "HISTORICAL_S35")).success,
    ).toBe(false);
    const data = withQueue();
    expect(
      overviewSchema.safeParse({
        ...data,
        queue: { ...data.queue, alert_authorized: true },
      }).success,
    ).toBe(false);
  });
  it("validates Unicode codepoints and containing context without UTF16 slicing", () => {
    const data = {
      ...evidence(),
      text: "🧬é",
      evidence: { field: "prepared_text" as const, start: 2, end: 5 },
      context: {
        before: "Ω ",
        selected: "🧬é",
        after: "!",
        span: { field: "prepared_text" as const, start: 0, end: 6 },
      },
    };
    expect(evidenceSchema.parse(data).text).toBe("🧬é");
    expect(
      evidenceSchema.safeParse({
        ...data,
        evidence: { ...data.evidence, end: 6 },
      }).success,
    ).toBe(false);
    expect(
      evidenceSchema.safeParse({
        ...data,
        context: { ...data.context, selected: "e" },
      }).success,
    ).toBe(false);
    expect(
      evidenceSchema.safeParse({ ...data, source_document_version: "wrong" })
        .success,
    ).toBe(false);
  });
  it("rejects span or document from another result", () => {
    const ref = references(document())[0]!;
    expect(checkEvidence(ref, evidence()).text).toBe("Texto");
    expect(() =>
      checkEvidence(ref, { ...evidence(), document_version: "other" }),
    ).toThrow();
    expect(() =>
      checkEvidence(ref, {
        ...evidence(),
        evidence: { field: "normalized_title", start: 0, end: 5 },
      }),
    ).toThrow();
  });
  it("enforces batch limits before issuing HTTP", async () => {
    const fetcher = transport();
    await expect(
      loadDocuments(
        "PROSPECTIVE_S37",
        Array(4).fill(item()),
        new AbortController().signal,
      ),
    ).rejects.toMatchObject({ code: "LIMIT" });
    await expect(
      loadEvidence(
        "PROSPECTIVE_S37",
        Array(9).fill(references(document())[0]),
        new AbortController().signal,
      ),
    ).rejects.toMatchObject({ code: "LIMIT" });
    expect(fetcher).not.toHaveBeenCalled();
  });
  it("loads serially, stops on cancellation and does not retry", async () => {
    const controller = new AbortController();
    const fn = vi.spyOn(api, "document").mockImplementation(async () => {
      controller.abort();
      return document();
    });
    await expect(
      loadDocuments("PROSPECTIVE_S37", [item(), item()], controller.signal),
    ).rejects.toThrow();
    expect(fn).toHaveBeenCalledTimes(1);
  });
  it("never has more than one in-flight request per batch", async () => {
    let active = 0,
      maximum = 0;
    vi.spyOn(api, "document").mockImplementation(async () => {
      active++;
      maximum = Math.max(active, maximum);
      await Promise.resolve();
      active--;
      return document();
    });
    expect(
      await loadDocuments(
        "PROSPECTIVE_S37",
        [item(), item(), item()],
        new AbortController().signal,
      ),
    ).toHaveLength(6);
    expect(maximum).toBe(1);
    let count = 0;
    vi.spyOn(api, "evidence").mockImplementation(async () => {
      count++;
      throw new Error("rejected");
    });
    await expect(
      loadEvidence(
        "PROSPECTIVE_S37",
        references(document()),
        new AbortController().signal,
      ),
    ).rejects.toThrow();
    expect(count).toBe(1);
  });
  it("combines document, source, label, score, review and text filters without conflating null/zero", () => {
    expect(
      matchesItem(item(), {
        ...initialFilters,
        search: "AUTORAL",
        source: item().source.source_name,
        label: "relevant",
        score: "1",
        review: "true",
        document: item().query_identity,
      }),
    ).toBe(true);
    expect(
      matchesItem(item({ score: 0 }), { ...initialFilters, score: "0" }),
    ).toBe(true);
    expect(
      matchesItem(item({ score: null }), { ...initialFilters, score: "0" }),
    ).toBe(false);
    expect(
      matchesItem(item({ label: null, classification_decision: "abstained" }), {
        ...initialFilters,
        label: "abstained",
      }),
    ).toBe(true);
  });
});
describe("S40 investigation UI", () => {
  it("loads only on explicit actions, inspects literals and navigates to document", async () => {
    const fn = transport();
    mount("/evidence");
    await screen.findByRole("button", { name: "Carregar referências" });
    expect(fn.mock.calls).toHaveLength(1);
    await openLiterals();
    expect(
      fn.mock.calls.filter(([url]) => url.includes("/evidence?")),
    ).toHaveLength(2);
    await userEvent.click(
      screen.getByRole("button", { name: "Inspecionar trecho 1" }),
    );
    expect(
      screen.getByRole("region", { name: "Evidência literal" }).textContent,
    ).toContain("[0, 5)");
    await userEvent.click(
      screen.getByRole("link", { name: "Abrir documento e etapas" }),
    );
    expect(await screen.findByText("Cinco etapas e referências")).toBeTruthy();
  });
  it("combines stage and category, searches only loaded literals, handles empty results", async () => {
    transport();
    mount("/evidence");
    await openLiterals();
    await userEvent.type(
      screen.getByRole("searchbox", {
        name: "Buscar nos trechos desta página",
      }),
      "missing",
    );
    expect(screen.getByText("Nenhum trecho para esta busca")).toBeTruthy();
    await userEvent.selectOptions(
      screen.getByLabelText("Etapa da evidência"),
      "classification",
    );
    await userEvent.selectOptions(
      screen.getByLabelText("Categoria da evidência"),
      "summarization",
    );
    expect(
      screen.getByText("Nenhuma evidência disponível neste recorte"),
    ).toBeTruthy();
  });
  it("shows an empty evidence set without inventing citations", async () => {
    const data = document();
    data.analysis.stages.classification.result!.evidence = [];
    data.analysis.stages.summarization.result!.evidence = [];
    const fn = transport(withQueue(), data);
    mount("/evidence");
    await userEvent.click(
      await screen.findByRole("button", { name: "Carregar referências" }),
    );
    expect(
      await screen.findByText("Nenhuma evidência disponível neste recorte"),
    ).toBeTruthy();
    expect(fn.mock.calls.some(([url]) => url.includes("/evidence?"))).toBe(
      false,
    );
  });
  it("erases source cache and literals after rights/integrity rejection", async () => {
    const fn = transport();
    const client = mount("/evidence");
    await openLiterals();
    await userEvent.click(
      screen.getByRole("button", { name: "Inspecionar trecho 1" }),
    );
    fn.mockImplementation(async () => new Response("private", { status: 409 }));
    await userEvent.click(
      screen.getByRole("button", { name: "Revalidar esta página" }),
    );
    await screen.findByRole("alert");
    expect(
      screen.queryByRole("region", { name: "Evidência literal" }),
    ).toBeNull();
    expect(
      client
        .getQueryCache()
        .getAll()
        .every((q) => q.state.data === undefined),
    ).toBe(true);
  });
  it("cancels and hides an in-flight batch after source change", async () => {
    let signal: AbortSignal | undefined;
    transport();
    mount("/evidence");
    await screen.findByRole("button", { name: "Carregar referências" });
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string, options: RequestInit) => {
        if (url.includes("/document?")) {
          signal = options.signal!;
          return new Promise(() => undefined);
        }
        return Promise.resolve(
          new Response(JSON.stringify(overview([], "HISTORICAL_S35"))),
        );
      }),
    );
    await userEvent.click(
      screen.getByRole("button", { name: "Carregar referências" }),
    );
    await userEvent.selectOptions(
      screen.getByLabelText("Origem dos resultados"),
      "HISTORICAL_S35",
    );
    await screen.findByText("Nenhum documento disponível");
    expect(signal?.aborted).toBe(true);
  });
  it("invalidates an in-flight sibling so a late success cannot restore revoked data", async () => {
    const client = createQueryClient();
    let resolve: (v: string) => void = () => undefined;
    const pending = client
      .fetchQuery({
        queryKey: ["PROSPECTIVE_S37", "late"],
        queryFn: () =>
          new Promise<string>((r) => {
            resolve = r;
          }),
      })
      .catch(() => undefined);
    await expect(
      client.fetchQuery({
        queryKey: ["PROSPECTIVE_S37", "failed"],
        queryFn: () => Promise.reject(new Error("denied")),
      }),
    ).rejects.toThrow();
    resolve("private");
    await pending;
    expect(client.getQueryData(["PROSPECTIVE_S37", "late"])).toBeUndefined();
  });
  it("displays the queue reason and links while retaining contract order", async () => {
    const data = withQueue();
    const other = item({
      query_identity: "b",
      selection_key: "b",
      document_id: "fixture-002",
      prepared_id: "prepared-b",
    });
    data.items.push(other);
    data.summary.documents = 2;
    data.queue!.review_items.unshift({
      ...data.queue!.review_items[0]!,
      query_identity: "b",
      document_id: other.document_id,
      prepared_id: "prepared-b",
    });
    transport(data);
    mount("/triage");
    await screen.findByText("2 de 2 candidatos à revisão futura");
    const headings = screen
      .getAllByRole("heading", { level: 2 })
      .map((e) => e.textContent);
    expect(headings).toEqual([
      "fixture-002 · test-v1",
      "fixture-001 · test-v1",
    ]);
    expect(screen.getAllByText("TEST_REVIEW_REASON")).toHaveLength(2);
    expect(screen.getAllByText("alert_authorized=false")).toHaveLength(2);
    await userEvent.selectOptions(
      screen.getByLabelText("Prioridade experimental"),
      "0",
    );
    expect(
      screen.getByText("Nenhum candidato para estes filtros"),
    ).toBeTruthy();
  });
  it("distinguishes absent queue and empty queue", async () => {
    const data = withQueue();
    data.queue!.review_items = [];
    transport(data);
    mount("/triage");
    expect(await screen.findByText("Nenhum candidato na fila")).toBeTruthy();
  });
  it.each(["NO_SUITABLE_SENTENCE", "TEXT_UNAVAILABLE", "UNSUPPORTED_LANGUAGE"])(
    "preserves valid summary state %s and abstention",
    async (status) => {
      const data = document();
      data.analysis.stages.summarization.result!.status = status;
      data.analysis.stages.summarization.result!.summary = null;
      data.analysis.stages.classification.result!.decision = "abstained";
      data.analysis.stages.classification.result!.label = null;
      data.analysis.stages.prioritization.result!.decision.review_priority = 0;
      transport(withQueue(), data);
      mount(`/documents/${item().query_identity}`);
      expect(await screen.findByText("Abstenção")).toBeTruthy();
      expect(
        screen.getByText(`Nenhum resumo disponível. ${status}`),
      ).toBeTruthy();
      expect(
        screen.getByText("NO_SUPPORTED_EXTRACTION", { selector: "dd" }),
      ).toBeTruthy();
      expect(
        screen.getByText("Nenhum evento textual candidato neste resultado."),
      ).toBeTruthy();
    },
  );
  it("shows failed preparation and skipped stages, with no fabricated priority", async () => {
    const data = document();
    data.analysis.prepared_id = null;
    Object.values(data.analysis.stages).forEach((s) => {
      s.result = null;
      s.status = "SKIPPED";
    });
    data.analysis.stages.preparation.status = "FAILED";
    data.analysis.stages.preparation.error_code = "TEST_PREPARATION_FAILURE";
    transport(withQueue(), data);
    mount(`/documents/${item().query_identity}`);
    expect(
      await screen.findByText("Estado de revisão indisponível"),
    ).toBeTruthy();
    expect(screen.getByText("Falhou")).toBeTruthy();
    expect(screen.getAllByText("Não executada")).toHaveLength(4);
    expect(
      screen.getByText("Nenhuma evidência disponível neste resultado."),
    ).toBeTruthy();
  });
  it("renders unavailable run metadata, preserving zero and consolidation duration semantics", async () => {
    const data = withQueue();
    data.mode = "EXISTING_RESULTS_CONSOLIDATION";
    data.duration_seconds = 0;
    transport(data);
    mount("/runs");
    expect(await screen.findByText("Duração da consolidação (s)")).toBeTruthy();
    expect(screen.getByText("Indisponível no overview S38")).toBeTruthy();
    expect(
      screen.getByText("Duração da consolidação (s)").nextElementSibling
        ?.textContent,
    ).toBe("0");
  });
  it("renders XSS literally and uses received context, not JS offsets", () => {
    const data = {
      ...evidence(),
      text: "<img onerror=alert(1)>",
      context: {
        before: "🧬",
        selected: "<img onerror=alert(1)>",
        after: " fim",
        span: { field: "prepared_text" as const, start: 0, end: 25 },
      },
    };
    render(
      <MemoryRouter>
        <EvidenceView data={data} />
      </MemoryRouter>,
    );
    expect(screen.queryByRole("img")).toBeNull();
    expect(globalThis.document.querySelector("mark")?.textContent).toBe(
      data.text,
    );
  });
  it("keeps native keyboard navigation and focus when entering runs", async () => {
    transport();
    mount("/settings");
    screen.getByRole("link", { name: "Execuções" }).focus();
    await userEvent.keyboard("{Enter}");
    await screen.findByText("Bundle consultado");
    expect(globalThis.document.activeElement?.tagName).toBe("MAIN");
    await act(async () => {
      await userEvent.tab();
    });
  });
  it("shows blocked bundle without a replacement or retry loop", async () => {
    const fn = vi.fn(
      async () => new Response("private diagnostics", { status: 409 }),
    );
    vi.stubGlobal("fetch", fn);
    mount("/triage");
    await screen.findByRole("alert");
    expect(fn).toHaveBeenCalledTimes(1);
    expect(screen.queryByText("private diagnostics")).toBeNull();
  });
});

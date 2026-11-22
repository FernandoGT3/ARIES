import type { z } from "zod";
import {
  a09DocumentSchema,
  a09OverviewSchema,
  a09QueueSchema,
  type A09Condition,
  type A09Overview,
} from "./a09-contracts";
import {
  briefingOverviewSchema,
  briefingPeriodSchema,
  briefingPilotSchema,
  pilotDocumentSchema,
  type PilotDocument,
  type BriefingPeriod,
} from "./briefing-contracts";
import {
  documentSchema,
  evidenceSchema,
  overviewSchema,
  type EvidenceStage,
  type Kind,
} from "./contracts";
import {
  s50DocumentSchema,
  s50OverviewSchema,
  type S50Source,
} from "./s50-contracts";
import {
  s51C1v2DocumentSchema,
  s51C1v2OverviewSchema,
  s51ComparisonSchema,
  s51C1v3DocumentSchema,
  s51C1v3OverviewSchema,
  s51DocumentSchema,
  s51OverviewSchema,
  type S51AnyDocument,
  type S51AnyOverview,
  type S51Condition,
} from "./s51-contracts";

export class QueryError extends Error {
  constructor(
    public readonly code: string,
    message: string,
  ) {
    super(message);
    this.name = "QueryError";
  }
}
export function apiBase(value: string = "/api"): string {
  if (value !== "/api")
    throw new QueryError(
      "CONFIGURATION",
      "A API deve usar o caminho same-origin /api. Configure o destino no proxy local.",
    );
  return value;
}
const messages: Record<number, string> = {
  403: "Consulta recusada pela restrição de origem local.",
  404: "Resultado não encontrado nesta origem.",
  409: "Consulta bloqueada pelo contrato de origem: direitos, integridade ou software.",
  503: "Origem indisponível. Verifique o bundle configurado no servidor.",
};
export async function request<T>(
  path: string,
  params: Record<string, string>,
  schema: z.ZodType<T>,
  signal?: AbortSignal,
  timeoutMs = 30000,
): Promise<T> {
  const controller = new AbortController();
  const cancel = () => controller.abort();
  signal?.addEventListener("abort", cancel, { once: true });
  if (signal?.aborted) cancel();
  let timedOut = false;
  const timer = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);
  try {
    const response = await fetch(
      `${apiBase(import.meta.env.VITE_API_BASE)}/${path}?${new URLSearchParams(params)}`,
      {
        signal: controller.signal,
        cache: "no-store",
        credentials: "omit",
        redirect: "error",
        headers: { Accept: "application/json" },
      },
    );
    if (!response.ok)
      throw new QueryError(
        `HTTP_${response.status}`,
        messages[response.status] ?? "O servidor não concluiu a consulta.",
      );
    const decoded: unknown = await response.json();
    if (signal?.aborted)
      throw new QueryError("CANCELLED", "Consulta cancelada.");
    const parsed = schema.safeParse(decoded);
    if (!parsed.success)
      throw new QueryError(
        "INVALID_RESPONSE",
        "Resposta estruturalmente inválida. Nenhum resultado será exibido.",
      );
    const envelope = parsed.data as {
      bundle_kind?: string;
      source_kind?: string;
      condition?: string;
      query_identity?: string | null;
      stage?: string;
    };
    if (
      envelope.bundle_kind !== params.kind ||
      (params.source && envelope.source_kind !== params.source) ||
      (params.condition && envelope.condition !== params.condition) ||
      (params.id && envelope.query_identity !== params.id) ||
      (params.stage && envelope.stage !== params.stage)
    )
      throw new QueryError(
        "IDENTITY_MISMATCH",
        "A resposta não corresponde à consulta solicitada.",
      );
    return parsed.data;
  } catch (error) {
    if (error instanceof QueryError) throw error;
    if (timedOut)
      throw new QueryError(
        "TIMEOUT",
        "A consulta excedeu o tempo limite. Tente atualizar explicitamente.",
      );
    if (signal?.aborted)
      throw new QueryError("CANCELLED", "Consulta cancelada.");
    if (error instanceof SyntaxError)
      throw new QueryError(
        "INVALID_RESPONSE",
        "O servidor retornou JSON inválido.",
      );
    throw new QueryError(
      "CONNECTION",
      "Não foi possível conectar à origem local.",
    );
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener("abort", cancel);
  }
}
export const api = {
  overview: (kind: Kind, signal?: AbortSignal) =>
    request("overview", { kind }, overviewSchema, signal),
  document: (kind: Kind, id: string, signal?: AbortSignal) =>
    request("document", { kind, id }, documentSchema, signal),
  evidence: (
    kind: Kind,
    id: string,
    stage: EvidenceStage,
    index: number,
    signal?: AbortSignal,
  ) =>
    request(
      "evidence",
      { kind, id, stage, index: String(index) },
      evidenceSchema,
      signal,
    ),
};
export const s50Api = {
  overview: (source: S50Source, signal?: AbortSignal) =>
    request("s50/overview", { source }, s50OverviewSchema, signal),
  document: (source: S50Source, id: string, signal?: AbortSignal) =>
    request("s50/document", { source, id }, s50DocumentSchema, signal),
};
/**
 * Identidade de execução que vincula detalhe e panorama: plano C0 ou manifesto
 * C1-v2, sempre junto do corpus.
 */
export function s51Binding(value: S51AnyOverview | S51AnyDocument) {
  return {
    corpus_sha256: value.corpus_sha256,
    execution_sha256:
      value.condition === "C0" ? value.plan_sha256 : value.manifest_sha256,
  };
}
export type S51Binding = ReturnType<typeof s51Binding>;

/** Identidade da saída A09-P2 consultada: manifesto derivado e corpus E23. */
export type A09Binding = Pick<A09Overview, "manifest_sha256" | "corpus_sha256">;
function a09Bound<T extends A09Binding>(value: T, expected: A09Binding): T {
  if (
    value.manifest_sha256 !== expected.manifest_sha256 ||
    value.corpus_sha256 !== expected.corpus_sha256
  )
    throw new QueryError(
      "IDENTITY_MISMATCH",
      "A resposta não corresponde à saída A09 consultada.",
    );
  return value;
}
/**
 * Fila consultiva A09-P3: somente leitura da saída A09-P2. Fila e detalhe
 * precisam nomear o mesmo manifesto e corpus do panorama; outro é descartado.
 */
export const a09Api = {
  overview: (signal?: AbortSignal) =>
    request("a09/overview", {}, a09OverviewSchema, signal),
  queue: async (
    condition: A09Condition,
    expected: A09Binding,
    signal?: AbortSignal,
  ) =>
    a09Bound(
      await request("a09/queue", { condition }, a09QueueSchema, signal),
      expected,
    ),
  document: async (
    condition: A09Condition,
    id: string,
    expected: A09Binding,
    signal?: AbortSignal,
  ) =>
    a09Bound(
      await request(
        "a09/document",
        { condition, id },
        a09DocumentSchema,
        signal,
      ),
      expected,
    ),
};

export const s51Api = {
  overview: (
    condition: S51Condition,
    signal?: AbortSignal,
  ): Promise<S51AnyOverview> =>
    condition === "C0"
      ? request("s51/overview", { condition }, s51OverviewSchema, signal)
      : request("s51/overview", { condition }, s51C1v2OverviewSchema, signal),
  /**
   * Detalhe vinculado ao corpus e à execução do panorama consultado: uma
   * resposta de outro corpus, plano ou manifesto é descartada, nunca combinada.
   */
  document: async (
    condition: S51Condition,
    id: string,
    expected: S51Binding,
    signal?: AbortSignal,
  ): Promise<S51AnyDocument> => {
    const value: S51AnyDocument =
      condition === "C0"
        ? await request(
            "s51/document",
            { condition, id },
            s51DocumentSchema,
            signal,
          )
        : await request(
            "s51/document",
            { condition, id },
            s51C1v2DocumentSchema,
            signal,
          );
    const binding = s51Binding(value);
    if (
      binding.corpus_sha256 !== expected.corpus_sha256 ||
      binding.execution_sha256 !== expected.execution_sha256
    )
      throw new QueryError(
        "IDENTITY_MISMATCH",
        "A resposta não corresponde ao corpus e à execução consultados.",
      );
    return value;
  },
  /** C1-v3 r1 encerrada: panorama do fechamento e detalhe por documento. */
  c1v3Overview: (signal?: AbortSignal) =>
    request(
      "s51/overview",
      { condition: "C1-v3" },
      s51C1v3OverviewSchema,
      signal,
    ),
  c1v3Document: async (
    id: string,
    expected: { corpus_sha256: string; closure_sha256: string },
    signal?: AbortSignal,
  ) => {
    const value = await request(
      "s51/document",
      { condition: "C1-v3", id },
      s51C1v3DocumentSchema,
      signal,
    );
    if (
      value.corpus_sha256 !== expected.corpus_sha256 ||
      value.closure_sha256 !== expected.closure_sha256
    )
      throw new QueryError(
        "IDENTITY_MISMATCH",
        "A resposta não corresponde ao corpus e ao fechamento consultados.",
      );
    return value;
  },
  /** Comparação descritiva C0 × C1-v2; a resposta precisa nomear o mesmo par. */
  comparison: async (signal?: AbortSignal) => {
    const value = await request(
      "s51/comparison",
      { baseline: "C0", condition: "C1-v2" },
      s51ComparisonSchema,
      signal,
    );
    if (value.baseline !== "C0")
      throw new QueryError(
        "IDENTITY_MISMATCH",
        "A resposta não corresponde à comparação solicitada.",
      );
    return value;
  },
};

/**
 * Briefing ARIES (E2): visão geral e períodos do mesmo registro selado. Um
 * período de outro registro ou de outra data é descartado, nunca combinado.
 */
export const briefingApi = {
  overview: (signal?: AbortSignal) =>
    request("briefing/overview", {}, briefingOverviewSchema, signal),
  period: async (
    period: string,
    expected: string,
    signal?: AbortSignal,
  ): Promise<BriefingPeriod> => {
    const value = await request(
      "briefing/period",
      { period },
      briefingPeriodSchema,
      signal,
    );
    if (value.briefing_sha256 !== expected || value.period.period_id !== period)
      throw new QueryError(
        "IDENTITY_MISMATCH",
        "A resposta não corresponde ao Briefing e ao período consultados.",
      );
    return value;
  },
  /** Piloto E3-B (E3-D): lista revalidada no servidor a cada consulta. */
  pilot: async (expected: string, signal?: AbortSignal) => {
    const value = await request(
      "briefing/pilot",
      {},
      briefingPilotSchema,
      signal,
    );
    if (value.briefing_sha256 !== expected)
      throw new QueryError(
        "IDENTITY_MISMATCH",
        "A resposta não corresponde ao Briefing consultado.",
      );
    return value;
  },
  /** Detalhe de um documento do piloto; oculto ou inexistente responde 404. */
  pilotDocument: async (
    id: string,
    expected: string,
    signal?: AbortSignal,
  ): Promise<PilotDocument> => {
    const value = await request(
      "briefing/pilot/document",
      { pilot_id: id },
      pilotDocumentSchema,
      signal,
    );
    if (value.briefing_sha256 !== expected || value.document.pilot_id !== id)
      throw new QueryError(
        "IDENTITY_MISMATCH",
        "A resposta não corresponde ao documento do piloto consultado.",
      );
    return value;
  },
};

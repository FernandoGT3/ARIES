import type { z } from "zod";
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
  s51DocumentSchema,
  s51OverviewSchema,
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
export const s51Api = {
  overview: (condition: S51Condition, signal?: AbortSignal) =>
    request("s51/overview", { condition }, s51OverviewSchema, signal),
  /**
   * Detalhe vinculado ao corpus e à execução do panorama consultado: uma
   * resposta de outro corpus ou plano é descartada, nunca combinada.
   */
  document: async (
    condition: S51Condition,
    id: string,
    expected: { corpus_sha256: string; plan_sha256: string },
    signal?: AbortSignal,
  ) => {
    const value = await request(
      "s51/document",
      { condition, id },
      s51DocumentSchema,
      signal,
    );
    if (
      value.corpus_sha256 !== expected.corpus_sha256 ||
      value.plan_sha256 !== expected.plan_sha256
    )
      throw new QueryError(
        "IDENTITY_MISMATCH",
        "A resposta não corresponde ao corpus e à execução consultados.",
      );
    return value;
  },
};

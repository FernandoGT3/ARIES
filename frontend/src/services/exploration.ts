import { api, QueryError } from "./api";
import type {
  DocumentResponse,
  EvidenceResponse,
  EvidenceStage,
  Item,
  Kind,
} from "./contracts";

export const DOCUMENT_PAGE_SIZE = 3;
export const EVIDENCE_PAGE_SIZE = 8;
export type EvidenceReference = {
  identity: string;
  document: DocumentResponse["analysis"];
  stage: EvidenceStage;
  index: number;
  category: string;
  resultHash?: string;
  span: EvidenceResponse["evidence"];
};

export function references(data: DocumentResponse): EvidenceReference[] {
  const a = data.analysis;
  const c = a.stages.classification.result;
  const e = a.stages.extraction.result;
  const s = a.stages.summarization.result;
  return [
    ...(c?.evidence.map((span, index) => ({
      stage: "classification" as const,
      index,
      span,
      category: "classification",
      resultHash: c.result_sha256,
    })) ?? []),
    ...(e?.mentions.map((m, index) => ({
      stage: "mentions" as const,
      index,
      span: m.evidence,
      category: m.category,
      resultHash: e.result_sha256,
    })) ?? []),
    ...(e?.events.map((event, index) => ({
      stage: "events" as const,
      index,
      span: event.evidence,
      category: event.event_type,
      resultHash: e.result_sha256,
    })) ?? []),
    ...(s?.evidence.map((v, index) => ({
      stage: "summarization" as const,
      index,
      span: v.span,
      category: "summarization",
      resultHash: s.result_sha256,
    })) ?? []),
  ].map((row) => ({ ...row, identity: data.query_identity, document: a }));
}

export function checkEvidence(
  ref: EvidenceReference,
  result: EvidenceResponse,
) {
  if (
    result.document_id !== ref.document.document_id ||
    result.document_version !== ref.document.document_version ||
    result.prepared_id !== ref.document.prepared_id ||
    result.stage !== ref.stage ||
    result.evidence.field !== ref.span.field ||
    result.evidence.start !== ref.span.start ||
    result.evidence.end !== ref.span.end
  )
    throw new QueryError(
      "IDENTITY_MISMATCH",
      "A evidência não corresponde à referência consultada.",
    );
  return result;
}

// Uma chamada por vez, sem pré-carregamento/retries. Abort interrompe o lote.
export async function loadDocuments(
  kind: Kind,
  items: Item[],
  signal: AbortSignal,
) {
  if (items.length > DOCUMENT_PAGE_SIZE)
    throw new QueryError("LIMIT", "Lote de documentos excedido.");
  const rows: EvidenceReference[] = [];
  for (const item of items) {
    signal.throwIfAborted();
    const data = await api.document(kind, item.query_identity, signal);
    if (
      data.analysis.document_id !== item.document_id ||
      data.analysis.document_version !== item.document_version ||
      data.analysis.prepared_id !== item.prepared_id
    )
      throw new QueryError(
        "IDENTITY_MISMATCH",
        "O documento não corresponde ao overview.",
      );
    rows.push(...references(data));
  }
  signal.throwIfAborted();
  return rows;
}
export async function loadEvidence(
  kind: Kind,
  refs: EvidenceReference[],
  signal: AbortSignal,
) {
  if (refs.length > EVIDENCE_PAGE_SIZE)
    throw new QueryError("LIMIT", "Lote de evidências excedido.");
  const rows: { ref: EvidenceReference; evidence: EvidenceResponse }[] = [];
  for (const ref of refs) {
    signal.throwIfAborted();
    const result = await api.evidence(
      kind,
      ref.identity,
      ref.stage,
      ref.index,
      signal,
    );
    rows.push({ ref, evidence: checkEvidence(ref, result) });
  }
  signal.throwIfAborted();
  return rows;
}

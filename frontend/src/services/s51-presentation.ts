import type { S51Category, S51Item } from "./s51-contracts";
import {
  describeClassification,
  type ClassificationKind,
  type Semantic,
} from "./s50-presentation";

/** Traduções S51; o código original segue disponível nos detalhes técnicos. */
export const categoryNames: Record<S51Category, string> = {
  NEWS: "Notícia",
  SCIENTIFIC_ARTICLE: "Artigo científico",
  OFFICIAL_COMMUNICATION: "Comunicado oficial",
};
export const categoryOrder: S51Category[] = [
  "NEWS",
  "SCIENTIFIC_ARTICLE",
  "OFFICIAL_COMMUNICATION",
];

const displayReasons: Record<string, string> = {
  RIGHTS_REVOKED: "Direito de exibição revogado no registro selado.",
  RIGHTS_EXPIRED: "Validade do direito de exibição expirada.",
  PURPOSE_INCOMPATIBLE: "Finalidade registrada não cobre esta consulta.",
  DISPLAY_NOT_GRANTED: "Exibição interna não concedida ou desconhecida.",
  GOVERNANCE_INCOMPATIBLE: "Estado de governança incompatível com exibição.",
};
export const describeDisplayReason = (code: string | null) =>
  code === null
    ? null
    : (displayReasons[code] ?? "Motivo de redação não traduzido.");

const skipReasons: Record<string, string> = {
  A05_DID_NOT_FORWARD_RELEVANT:
    "Não executada porque A05 não encaminhou o documento como relevante.",
  UPSTREAM_OPERATIONAL_ERROR:
    "Não executada porque uma etapa anterior teve erro operacional.",
  UPSTREAM_NOT_REACHED: "Não alcançada nesta execução.",
};
export const describeStageReason = (code: string | null) =>
  code === null ? null : (skipReasons[code] ?? "Motivo não traduzido.");

export function classificationOf(item: S51Item): Semantic & {
  kind: ClassificationKind;
} {
  return describeClassification({
    status: item.stages.A05.status,
    decision: item.stages.A05.decision ?? null,
    label: item.stages.A05.label ?? null,
  });
}

export interface S51Filters {
  query: string;
  category: S51Category | "";
  classification: ClassificationKind | "";
  display: "" | "DISPLAYABLE" | "REDACTED";
}
export const emptyS51Filters: S51Filters = {
  query: "",
  category: "",
  classification: "",
  display: "",
};
export function matchesS51(item: S51Item, filters: S51Filters): boolean {
  const query = filters.query.trim().toLocaleLowerCase("pt-BR");
  if (
    query &&
    ![item.candidate_id, item.document_id, item.title ?? ""].some((value) =>
      value.toLocaleLowerCase("pt-BR").includes(query),
    )
  )
    return false;
  if (filters.category && item.category !== filters.category) return false;
  if (filters.display && item.display_state !== filters.display) return false;
  if (
    filters.classification &&
    (item.display_state === "REDACTED"
      ? "unavailable"
      : classificationOf(item).kind) !== filters.classification
  )
    return false;
  return true;
}

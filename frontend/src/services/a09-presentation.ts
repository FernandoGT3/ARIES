import type {
  A09Area,
  A09Indication,
  A09Item,
  A09Reference,
  A09Routing,
  A09SupportStatus,
} from "./a09-contracts";
import { a09ScoreMeaning, type Semantic } from "./s50-presentation";

/**
 * Vocabulário da fila consultiva A09-P3. Encaminhamentos organizam o trabalho
 * de revisão; não são gravidade, risco epidemiológico nem alerta. Falhas
 * técnicas usam tom neutro, nunca o de erro grave.
 */
export const areaOrder: readonly A09Area[] = [
  "REVIEW",
  "TECHNICAL",
  "NOT_INDICATED",
];
export const areaInfo: Record<
  A09Area,
  { title: string; description: string; empty: string }
> = {
  REVIEW: {
    title: "Revisão indicada",
    description:
      "A política consultiva indica apreciação humana. Os motivos são diferentes e não compartilham uma escala de gravidade.",
    empty: "Nenhuma avaliação desta condição tem revisão indicada.",
  },
  TECHNICAL: {
    title: "Pendências técnicas",
    description:
      "Falhas, rejeições ou etapas sem conclusão consultiva suficiente. Não significam prioridade baixa nem resultado negativo.",
    empty: "Nenhuma pendência técnica nesta condição.",
  },
  NOT_INDICATED: {
    title: "Sem revisão indicada",
    description:
      "A política não indica revisão. Isso não comprova ausência de resistência antimicrobiana nem de eventos.",
    empty:
      "Todas as avaliações desta condição têm indicação de revisão ou pendência.",
  },
};

const routing: Record<A09Routing, Omit<Semantic, "code" | "known">> = {
  S34_COMPATIBLE: {
    label: "Prioridade S34 preservada",
    short: "S34",
    description:
      "Prioridade ordinal da política conservadora S34, calculada sobre extração por regras e preservada sem recálculo.",
    tone: "info",
  },
  NEEDS_HUMAN_REVIEW: {
    label: "Apreciação humana sem score",
    short: "Apreciação",
    description:
      "Extração estruturalmente válida de um método sem política numérica validada; encaminhada sem score.",
    tone: "info",
  },
  ABSTAINED: {
    label: "Classificação abstida",
    short: "Abstenção",
    description:
      "A classificação de relevância absteve-se; a pertinência depende de apreciação humana.",
    tone: "info",
  },
  NOT_RELEVANT: {
    label: "Classificado como irrelevante",
    short: "Irrelevante",
    description:
      "A classificação considerou o documento irrelevante; isso não comprova ausência de AMR.",
    tone: "neutral",
  },
  INCOMPLETE: {
    label: "Incompleto ou sem evidência reconhecida",
    short: "Incompleto",
    description:
      "Etapa ausente, extração válida porém vazia ou avaliação S34 não fornecida; não é resultado negativo.",
    tone: "neutral",
  },
  PROCESSING_ERROR: {
    label: "Pendência técnica de processamento",
    short: "Pendência técnica",
    description:
      "Rejeição contratual, erro operacional ou bloqueio antes do envio; falha técnica, não conclusão sobre o documento.",
    tone: "neutral",
  },
  NOT_OBSERVED: {
    label: "Não observado",
    short: "Não observado",
    description: "Nenhum resultado de classificação foi observado.",
    tone: "neutral",
  },
};
export const describeRouting = (code: A09Routing): Semantic => ({
  ...routing[code],
  code,
  known: true,
});
export const routingOrder = Object.keys(routing) as A09Routing[];

/** Motivo curto e compreensível; a descrição completa vem da política. */
export const reasonLabels: Record<string, string> = {
  S34_REVIEW_PRIORITY_PRESERVED:
    "Prioridade S34 preservada da avaliação canônica",
  EXTRACTION_POLICY_NOT_VALIDATED:
    "Extração generativa sem política numérica validada",
  CLASSIFICATION_ABSTAINED: "A classificação (A05) absteve-se",
  CLASSIFIED_IRRELEVANT: "A classificação (A05) considerou irrelevante",
  GENERATIVE_EXTRACTION_EMPTY: "Extração (A06) válida, sem menções nem eventos",
  S34_ASSESSMENT_NOT_PROVIDED: "Avaliação S34 não fornecida",
  STAGE_NOT_EXECUTED: "Etapa necessária não executada",
  STAGE_NOT_OBSERVED: "Etapa necessária não observada",
  CONTRACT_REJECTED: "Resposta rejeitada pelo contrato da etapa",
  OPERATIONAL_ERROR: "Erro operacional na etapa",
  BLOCKED_BEFORE_SEND: "Etapa bloqueada antes do envio",
  NOT_OBSERVED: "Classificação não observada",
};
export const reasonLabel = (
  item: Pick<A09Item, "reason_code" | "reason_stage">,
) =>
  `${reasonLabels[item.reason_code] ?? "Motivo não reconhecido"}${
    item.reason_stage ? ` · ${stageLabels[item.reason_stage]}` : ""
  }`;

export const stageLabels: Record<"A05" | "A06" | "A08", string> = {
  A05: "A05 · classificação",
  A06: "A06 · extração",
  A08: "A08 · sumarização",
};

export const indicationText: Record<A09Indication, string> = {
  REQUIRED: "Revisão indicada",
  NOT_INDICATED: "Revisão não indicada",
  NOT_DETERMINED: "Revisão não determinada",
};
export const performedText: Record<A09Item["review_performed"], string> = {
  NOT_OBSERVED: "Nenhuma revisão registrada",
  RECORDED: "Revisão registrada por referência externa",
};

export const supportText: Record<A09SupportStatus, string> = {
  AVAILABLE: "Evidências disponíveis",
  PARTIALLY_AVAILABLE: "Evidências parcialmente disponíveis",
  NOT_AVAILABLE: "Evidência literal indisponível",
  REDACTED: "Evidências protegidas pelos direitos de exibição",
  NOT_APPLICABLE: "Sem referências de evidência",
};
export const referenceText: Record<A09Reference["status"], string> = {
  AVAILABLE: "Trecho disponível no documento",
  NOT_AVAILABLE: "Trecho literal não disponível; nada foi reconstruído",
  AMBIGUOUS: "Mais de um trecho possível; navegação não oferecida",
  INCOMPATIBLE: "Trecho de outro resultado; navegação não oferecida",
  REDACTED: "Trecho protegido pelos direitos de exibição",
};
export const categoryText: Record<string, string> = {
  microorganism: "Microrganismo",
  antimicrobial: "Antimicrobiano",
  resistance: "Resistência",
  one_health: "Saúde Única",
  location: "Local",
  date: "Data",
  outbreak: "Surto mencionado · candidato textual",
  resistance_detection: "Detecção de resistência · candidato textual",
  surveillance: "Vigilância · candidato textual",
};

/** Semântica do score: ordinal S34 só quando elegível; nunca risco. */
export function describeScore(score: 0 | 1 | 2 | null): string {
  if (score === null)
    return "Sem score: a política numérica S34 não se aplica a esta avaliação. Ausência de score não equivale a prioridade 0.";
  return `Prioridade S34 ${score} (${a09ScoreMeaning[score]}). Ordinal consultivo e lexical; não é probabilidade nem risco epidemiológico.`;
}

export interface A09Filters {
  routing: A09Routing | "";
  indication: A09Indication | "";
  support: A09SupportStatus | "";
}
export const emptyA09Filters: A09Filters = {
  routing: "",
  indication: "",
  support: "",
};
export const matchesA09 = (item: A09Item, filters: A09Filters) =>
  (filters.routing === "" || item.routing === filters.routing) &&
  (filters.indication === "" ||
    item.review_indication === filters.indication) &&
  (filters.support === "" || item.support_status === filters.support);

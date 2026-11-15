import type {
  S51A05Label,
  S51Agreement,
  S51Category,
  S51Condition,
  S51Item,
  S51Outcome,
  S51StageName,
} from "./s51-contracts";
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

/** Identidade de cada condição apresentada; nunca rotula correção científica. */
export const conditionInfo: Record<
  S51Condition,
  { name: string; short: string; method: string; description: string }
> = {
  C0: {
    name: "C0 · Baseline determinística",
    short: "C0",
    method: "Regras léxicas, sem modelo generativo",
    description:
      "A05, A06 e A08 por regras locais e determinísticas (RULE_BASELINE).",
  },
  "C1-v2": {
    name: "C1-v2 · gpt-oss-20b",
    short: "C1-v2",
    method: "gpt-oss-20b em VM privada, temperatura 0",
    description:
      "A05 pelo protocolo S37-v2 direto; A06 e A08 pelo S49. Uma sessão supervisionada por documento.",
  },
};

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

const stageReasons: Record<string, string> = {
  A05_DID_NOT_FORWARD_RELEVANT:
    "Não executada porque A05 não encaminhou o documento como relevante.",
  UPSTREAM_OPERATIONAL_ERROR:
    "Não executada porque uma etapa anterior teve erro operacional.",
  UPSTREAM_INVALID_RESPONSE:
    "Não executada porque a resposta da etapa anterior foi rejeitada.",
  UPSTREAM_PREFLIGHT_FAILED:
    "Não executada porque uma etapa anterior foi bloqueada antes do envio.",
  UPSTREAM_NOT_REACHED: "Não alcançada nesta execução.",
  INVALID_JSON_RESPONSE: "A resposta do modelo não era JSON válido.",
  INVALID_LITERAL_EVIDENCE:
    "A evidência citada não corresponde literalmente ao texto.",
  SUMMARY_REQUIRES_COMPLETE_LITERAL_UNIT:
    "O resumo exige frases literais completas.",
  RELATION_WITHOUT_LOCAL_EVIDENCE:
    "Relação extraída sem evidência local no texto.",
  MISSING_OR_UNKNOWN_KEYS: "A resposta tinha campos ausentes ou desconhecidos.",
  CONTRACT_ERROR:
    "Falha de contrato antes de qualquer resposta do modelo (sem observação).",
  UNMAPPED_REASON: "Motivo selado sem tradução nesta interface.",
};
export const describeStageReason = (code: string | null) =>
  code === null ? null : (stageReasons[code] ?? "Motivo não traduzido.");

type Entry = Omit<Semantic, "code" | "known">;
const outcomes: Record<S51Outcome, Entry> = {
  VALID: {
    label: "Estruturalmente válido",
    short: "Válido",
    description:
      "A saída passou no validador do contrato. Validade estrutural não implica correção nem completude.",
    tone: "info",
  },
  VALID_EMPTY: {
    label: "Válido, sem menções",
    short: "Válido vazio",
    description:
      "Extração estruturalmente válida com zero menções e zero eventos. Vazio não comprova ausência no texto.",
    tone: "neutral",
  },
  ABSTAINED: {
    label: "Abstenção",
    description: "A etapa não decidiu. Abstenção não é irrelevância.",
    tone: "attention",
  },
  REJECTED: {
    label: "Rejeitado pelo validador",
    short: "Rejeitado",
    description:
      "O modelo respondeu, mas a resposta violou o contrato e foi descartada. Não é resultado negativo.",
    tone: "error",
  },
  OPERATIONAL_ERROR: {
    label: "Erro operacional",
    description:
      "A tentativa falhou sem observação do modelo. Não é resultado científico negativo.",
    tone: "error",
  },
  BLOCKED_BEFORE_SEND: {
    label: "Bloqueado antes do envio",
    short: "Bloqueado",
    description: "O controle prévio impediu o envio ao modelo.",
    tone: "error",
  },
  SKIPPED_NOT_FORWARDED: {
    label: "Não executado: não encaminhado",
    short: "Não encaminhado",
    description: "A05 não encaminhou o documento como relevante.",
    tone: "neutral",
  },
  SKIPPED_UPSTREAM_FAILURE: {
    label: "Não executado: falha anterior",
    short: "Falha anterior",
    description:
      "Uma etapa anterior foi rejeitada ou falhou; esta etapa não foi tentada.",
    tone: "neutral",
  },
  SKIPPED: {
    label: "Não executado",
    description: "A etapa não foi executada.",
    tone: "neutral",
  },
};
export const describeOutcome = (code: S51Outcome): Semantic => ({
  ...outcomes[code],
  code,
  known: true,
});

/**
 * Desfecho de uma etapa no panorama. C1-v2 envia o desfecho selado; para C0 ele
 * é derivado do estado e das contagens já projetadas (contrato v1 inalterado).
 */
export function itemOutcome(item: S51Item, name: S51StageName): S51Outcome {
  const stage = item.stages[name] as {
    status: string;
    outcome?: S51Outcome;
    mentions?: number;
    events?: number;
  };
  if (stage.outcome) return stage.outcome;
  if (stage.status === "SUCCEEDED") {
    if (name === "A05" && item.stages.A05.decision === "abstained")
      return "ABSTAINED";
    return name === "A06" && stage.mentions === 0 && stage.events === 0
      ? "VALID_EMPTY"
      : "VALID";
  }
  if (stage.status === "ABSTAINED") return "ABSTAINED";
  if (stage.status === "OPERATIONAL_ERROR") return "OPERATIONAL_ERROR";
  return item.stages.A05.status === "OPERATIONAL_ERROR"
    ? "SKIPPED_UPSTREAM_FAILURE"
    : "SKIPPED_NOT_FORWARDED";
}

/** Desfecho de uma etapa no detalhe; C0 deriva do estado e do resultado. */
export function detailOutcome(
  name: S51StageName,
  stage: {
    status: string;
    reason: string | null;
    outcome?: S51Outcome;
    result: object | null;
  },
): S51Outcome {
  if (stage.outcome) return stage.outcome;
  const result = stage.result as {
    decision?: string;
    mentions?: unknown[];
    events?: unknown[];
  } | null;
  if (stage.status === "SUCCEEDED") {
    if (name === "A05" && result?.decision === "abstained") return "ABSTAINED";
    return name === "A06" &&
      result?.mentions?.length === 0 &&
      result.events?.length === 0
      ? "VALID_EMPTY"
      : "VALID";
  }
  if (stage.status === "ABSTAINED") return "ABSTAINED";
  if (stage.status === "OPERATIONAL_ERROR") return "OPERATIONAL_ERROR";
  if (stage.reason === "A05_DID_NOT_FORWARD_RELEVANT")
    return "SKIPPED_NOT_FORWARDED";
  if (stage.reason?.startsWith("UPSTREAM_")) return "SKIPPED_UPSTREAM_FAILURE";
  return "SKIPPED";
}

export function classificationOf(item: S51Item): Semantic & {
  kind: ClassificationKind;
} {
  return describeClassification({
    status: item.stages.A05.status,
    decision: item.stages.A05.decision ?? null,
    label: item.stages.A05.label ?? null,
  });
}

const labels: Record<S51A05Label, Entry> = {
  relevant: {
    label: "Relevante",
    description: "Saída A05 da condição; não é verdade.",
    tone: "positive",
  },
  irrelevant: {
    label: "Irrelevante",
    description: "Saída A05 da condição; não é verdade.",
    tone: "neutral",
  },
  abstained: {
    label: "Abstenção",
    description: "A condição não decidiu.",
    tone: "attention",
  },
  error: {
    label: "Sem observação",
    description: "Erro operacional: não há saída do modelo.",
    tone: "error",
  },
};
export const describeA05Label = (code: S51A05Label): Semantic => ({
  ...labels[code],
  code,
  known: true,
});

const agreements: Record<S51Agreement, Entry> = {
  AGREE: {
    label: "Concordam",
    description: "As duas condições decidiram o mesmo rótulo.",
    tone: "info",
  },
  DISAGREE: {
    label: "Divergem",
    description: "As duas condições decidiram rótulos diferentes.",
    tone: "attention",
  },
  C0_ABSTAINED: {
    label: "C0 se absteve",
    description: "Só a C1-v2 decidiu; não há par decidido.",
    tone: "neutral",
  },
  C1_NO_OBSERVATION: {
    label: "C1-v2 sem observação",
    description: "Erro operacional na C1-v2; não há par decidido.",
    tone: "neutral",
  },
};
export const describeAgreement = (code: S51Agreement): Semantic => ({
  ...agreements[code],
  code,
  known: true,
});

export interface S51Filters {
  query: string;
  category: S51Category | "";
  classification: ClassificationKind | "";
  outcome: S51Outcome | "";
  display: "" | "DISPLAYABLE" | "REDACTED";
}
export const emptyS51Filters: S51Filters = {
  query: "",
  category: "",
  classification: "",
  outcome: "",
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
    filters.outcome &&
    !(["A06", "A08"] as const).some(
      (name) => itemOutcome(item, name) === filters.outcome,
    )
  )
    return false;
  if (
    filters.classification &&
    (item.display_state === "REDACTED"
      ? "unavailable"
      : classificationOf(item).kind) !== filters.classification
  )
    return false;
  return true;
}

const seconds = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 1 });
/** Duração legível, com o valor em segundos preservado. */
export function formatDuration(value: number) {
  if (value < 120) return `${seconds.format(value)} s`;
  const minutes = Math.round(value / 60);
  return `${minutes.toLocaleString("pt-BR")} min (${seconds.format(value)} s)`;
}

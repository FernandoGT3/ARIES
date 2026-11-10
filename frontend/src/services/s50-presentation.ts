/**
 * UX-01 — camada de apresentação semântica do S50.
 *
 * Funções puras que traduzem códigos já devolvidos pela projeção S50-A em
 * rótulos para o pesquisador. Nunca recalculam A09, nunca inferem campos
 * ausentes e sempre devolvem o código original para auditoria. Ausência é
 * distinta de zero, de negativo e de falha.
 */
import type { S50Document, S50Overview } from "./s50-contracts";

export type Tone = "positive" | "neutral" | "attention" | "error" | "info";

export interface Semantic {
  /** Rótulo exibido ao pesquisador. */
  label: string;
  /** Variante compacta para tabelas, quando o cabeçalho já dá o contexto. */
  short?: string;
  /** Explicação conservadora do que o rótulo significa e do que não significa. */
  description: string;
  tone: Tone;
  /** Código original recebido; null quando o campo não foi retornado. */
  code: string | null;
  /** false quando o código existe, mas não possui tradução conhecida. */
  known: boolean;
}

type Entry = Omit<Semantic, "code" | "known">;

function lookup(
  table: Record<string, Entry>,
  code: unknown,
  missing: Entry,
  unknownLabel: string,
): Semantic {
  if (typeof code !== "string" || code.length === 0)
    return { ...missing, code: null, known: true };
  const entry = Object.hasOwn(table, code) ? table[code] : undefined;
  if (entry) return { ...entry, code, known: true };
  return {
    label: unknownLabel,
    description:
      "Código sem tradução nesta interface; consulte o valor original nos detalhes técnicos.",
    tone: "neutral",
    code,
    known: false,
  };
}

// ---------------------------------------------------------------------------
// Proveniência, avaliação e acesso do lote

const provenance: Record<string, Entry> = {
  SIMULATED: {
    label: "Execução simulada",
    description:
      "Os agentes foram executados com transporte SIMULATED. Não houve inferência real de modelo de linguagem nesta origem.",
    tone: "info",
  },
  "TEST_ONLY/SIMULATED": {
    label: "Dados de teste · execução simulada",
    description:
      "Conjunto de finalidade TEST_ONLY processado com transporte SIMULATED. Não representa documentos reais avaliados nem inferência real.",
    tone: "info",
  },
  TEST_ONLY: {
    label: "Dados de teste",
    description:
      "Conjunto de finalidade TEST_ONLY. Serve à verificação de engenharia, não a resultados científicos.",
    tone: "info",
  },
  NOT_EXECUTED: {
    label: "Não executado",
    description:
      "O documento não chegou à execução dos agentes (por exemplo, exclusão ou falha anterior).",
    tone: "neutral",
  },
  LIVE: {
    label: "Inferência real (LIVE)",
    description:
      "A origem registra execução com inferência real. Isso não equivale a avaliação ou validação científica.",
    tone: "info",
  },
};
export const describeProvenance = (code: unknown) =>
  lookup(
    provenance,
    code,
    {
      label: "Proveniência não informada",
      description: "O resultado não declara proveniência.",
      tone: "neutral",
    },
    "Proveniência não reconhecida",
  );

const evaluation: Record<string, Entry> = {
  NOT_PERFORMED: {
    label: "Avaliação científica não realizada",
    description:
      "Nenhuma comparação com referência humana ou gold foi executada. Validade contratual não é validação científica.",
    tone: "attention",
  },
};
export const describeScientificEvaluation = (code: unknown) =>
  lookup(
    evaluation,
    code,
    {
      label: "Avaliação científica não informada",
      description: "A origem não declara o estado da avaliação científica.",
      tone: "neutral",
    },
    "Estado de avaliação não reconhecido",
  );

const access: Record<string, Entry> = {
  PRIVATE_INTERNAL_ONLY: {
    label: "Uso interno privado",
    description:
      "Projeção restrita ao ambiente local; não deve ser redistribuída.",
    tone: "neutral",
  },
};
export const describeProjectionAccess = (code: unknown) =>
  lookup(
    access,
    code,
    {
      label: "Acesso não informado",
      description: "A origem não declara a política de acesso da projeção.",
      tone: "neutral",
    },
    "Política de acesso não reconhecida",
  );

// ---------------------------------------------------------------------------
// Processamento do documento e etapas dos agentes

const processing: Record<string, Entry> = {
  COMPLETE: {
    label: "Processamento concluído",
    short: "Concluído",
    description:
      "Todas as etapas previstas para a rota do documento terminaram. Não significa que o conteúdo seja relevante.",
    tone: "positive",
  },
  GRAPH_COMPLETED: {
    label: "Processamento concluído",
    short: "Concluído",
    description: "O grafo de agentes terminou para este documento.",
    tone: "positive",
  },
  PARTIAL: {
    label: "Processamento parcial",
    short: "Parcial",
    description:
      "Os agentes terminaram, mas uma etapa complementar (normalização) falhou.",
    tone: "attention",
  },
  FAILED: {
    label: "Falha no processamento",
    short: "Falhou",
    description:
      "Ao menos uma etapa falhou. Falha operacional não é resultado científico negativo.",
    tone: "error",
  },
  GRAPH_INCOMPLETE: {
    label: "Processamento incompleto",
    short: "Incompleto",
    description: "O grafo de agentes não chegou ao fim para este documento.",
    tone: "error",
  },
  EXCLUDED: {
    label: "Excluído do lote",
    short: "Excluído",
    description:
      "Documento excluído pela decisão de admissão; os agentes não foram executados.",
    tone: "neutral",
  },
  INGESTION_FAILED: {
    label: "Falha na ingestão",
    description:
      "O documento não foi ingerido; nenhuma análise ocorreu. Não indica ausência de conteúdo relevante.",
    tone: "error",
  },
  PREPARATION_FAILED: {
    label: "Falha na preparação",
    description:
      "O texto não foi preparado; nenhuma análise ocorreu. Não indica ausência de conteúdo relevante.",
    tone: "error",
  },
  PREPARED: {
    label: "Preparado, sem execução",
    short: "Sem execução",
    description: "O documento foi preparado, mas os agentes não executaram.",
    tone: "neutral",
  },
};
export const describeProcessingStatus = (code: unknown) =>
  lookup(
    processing,
    code,
    {
      label: "Estado não informado",
      description: "O resultado não declara o estado do processamento.",
      tone: "neutral",
    },
    "Estado não reconhecido",
  );

const agentStatus: Record<string, Entry> = {
  SUCCEEDED: {
    label: "Concluída",
    description:
      "A etapa produziu um resultado que passou na validação contratual.",
    tone: "positive",
  },
  ABSTAINED: {
    label: "Abstenção",
    description:
      "O agente declarou não ter evidência suficiente para decidir. Abstenção não equivale a irrelevante.",
    tone: "attention",
  },
  SKIPPED: {
    label: "Não executada",
    description:
      "A etapa não foi executada nesta rota (por exemplo, documento classificado como irrelevante ou etapa anterior interrompida). Não é falha operacional.",
    tone: "neutral",
  },
  NOT_EXECUTED: {
    label: "Não executada",
    description: "A etapa não foi executada nesta configuração.",
    tone: "neutral",
  },
  BLOCKED: {
    label: "Bloqueada",
    description:
      "A etapa foi bloqueada por política ou ausência de executor autorizado.",
    tone: "neutral",
  },
  INVALID_RESPONSE: {
    label: "Resposta inválida",
    description:
      "O agente respondeu, mas a resposta foi rejeitada pelo validador. Não é um resultado negativo.",
    tone: "error",
  },
  OPERATIONAL_ERROR: {
    label: "Erro operacional",
    description:
      "A execução falhou antes de produzir resposta válida. Não é um resultado científico negativo.",
    tone: "error",
  },
  FAILED: {
    label: "Falhou",
    description:
      "A etapa falhou. Falha não equivale a resultado científico negativo.",
    tone: "error",
  },
};
export const describeAgentStatus = (code: unknown) =>
  lookup(
    agentStatus,
    code,
    {
      label: "Estado não informado",
      description: "A etapa não declara estado.",
      tone: "neutral",
    },
    "Estado não reconhecido",
  );

const errors: Record<string, string> = {
  RESPONSE_REJECTED: "Resposta rejeitada pelo validador de contrato.",
  INVALID_RESPONSE: "Resposta rejeitada pelo validador de contrato.",
  EXECUTOR_TIMEOUT: "Tempo limite do executor excedido.",
  EXECUTOR_FAILED: "O executor falhou antes de produzir resposta.",
  NO_AUTHORIZED_EXECUTOR: "Nenhum executor autorizado para esta etapa.",
  UPSTREAM_STAGE_FAILED: "Uma etapa anterior falhou.",
  CONTEXT_FAILED: "A recuperação de contexto falhou.",
  INGESTION_FAILED: "A ingestão do documento falhou.",
  PREPARATION_FAILED: "A preparação do texto falhou.",
  PREPARATION_IDENTITY_MISMATCH:
    "A identidade do texto preparado não corresponde ao manifesto.",
};
/** Erro sanitizado; null quando a origem não registrou erro. */
export function describeError(code: unknown): Semantic | null {
  if (typeof code !== "string" || code.length === 0) return null;
  const translated = Object.hasOwn(errors, code) ? errors[code] : undefined;
  return {
    label: translated ?? "Erro sem tradução nesta interface.",
    description: "Código de erro sanitizado registrado pela origem.",
    tone: "error",
    code,
    known: translated !== undefined,
  };
}

// ---------------------------------------------------------------------------
// Classificação

export type ClassificationKind =
  "relevant" | "irrelevant" | "abstained" | "unavailable";

export const classificationOptions: {
  value: ClassificationKind;
  label: string;
}[] = [
  { value: "relevant", label: "Relevante" },
  { value: "irrelevant", label: "Irrelevante" },
  { value: "abstained", label: "Abstenção" },
  { value: "unavailable", label: "Indisponível" },
];

export function describeClassification(value: {
  status?: string | null;
  decision?: string | null;
  label?: string | null;
}): Semantic & { kind: ClassificationKind } {
  const code =
    [value.decision, value.label]
      .filter((part): part is string => typeof part === "string")
      .join(" / ") || null;
  if (value.decision === "abstained" || value.status === "ABSTAINED")
    return {
      kind: "abstained",
      label: "Abstenção",
      description:
        "O classificador não decidiu por falta de evidência. Abstenção não é irrelevância.",
      tone: "attention",
      code: code ?? value.status ?? null,
      known: true,
    };
  if (value.label === "relevant")
    return {
      kind: "relevant",
      label: "Relevante",
      description:
        "Classificado como relevante para AMR. Classificação automática experimental; não confirma ocorrência.",
      tone: "positive",
      code,
      known: true,
    };
  if (value.label === "irrelevant")
    return {
      kind: "irrelevant",
      label: "Irrelevante",
      description:
        "Classificado como não relevante para AMR. Classificação automática experimental, não verificada por humanos.",
      tone: "neutral",
      code,
      known: true,
    };
  const stage =
    typeof value.status === "string"
      ? describeAgentStatus(value.status).label.toLowerCase()
      : null;
  return {
    kind: "unavailable",
    label: "Indisponível",
    description: stage
      ? `Nenhum rótulo de classificação disponível (etapa: ${stage}).`
      : "Nenhum rótulo de classificação foi retornado.",
    tone: "neutral",
    code: code ?? value.status ?? null,
    known: code === null,
  };
}

// ---------------------------------------------------------------------------
// A09 consultivo — traduções reutilizadas pelo painel A09Consultative

export const a09Labels: Record<string, string> = {
  S34_COMPATIBLE: "Política conservadora compatível",
  NEEDS_HUMAN_REVIEW: "Política experimental não validada",
  ABSTAINED: "Classificação abstida",
  NOT_RELEVANT: "Documento classificado como irrelevante",
  INCOMPLETE: "Etapas necessárias incompletas",
  PROCESSING_ERROR: "Falha de processamento",
  NOT_OBSERVED: "Priorização não observada",
  NO_SUPPORTED_RESISTANCE_MENTION:
    "Nenhuma menção de resistência suportada pela gramática limitada",
  RESISTANCE_MENTION_ONLY:
    "Menção de resistência sem evento afirmativo elegível",
  SUPPORTED_AFFIRMATIVE_AMR_EVENT:
    "Evento candidato afirmativo relacionado à resistência",
  EXTRACTION_POLICY_NOT_VALIDATED:
    "A extração experimental não possui política de pontuação validada",
  NEGATED_EVENT: "Evento candidato negado; excluído do score 2, não confirmado",
  UNCERTAIN_EVENT:
    "Evento candidato incerto; excluído do score 2, não confirmado",
  NO_DIRECT_AMR_RELATION: "Evento sem relação direta elegível com resistência",
  AFFIRMATION_NOT_SUPPORTED_BY_GRAMMAR:
    "Afirmação não sustentada pela gramática limitada",
  AFFIRMATIVE_AMR_EVENT:
    "Evento candidato afirmativo elegível; ocorrência não confirmada",
  EXPERIMENTAL_REVIEW_PRIORITY_NOT_HEALTH_RISK:
    "Prioridade experimental de revisão; não estima risco sanitário",
  LEXICAL_ABSENCE_NOT_AMR_ABSENCE:
    "Ausência lexical não comprova ausência de resistência",
  LEXICAL_MENTIONS_NOT_NORMALIZED: "Menções lexicais ainda não normalizadas",
  LIMITED_ENGLISH_GRAMMAR_AND_CROSS_SENTENCE_CONTEXT:
    "Gramática inglesa limitada e contexto entre sentenças restrito",
  REPEATED_MENTIONS_NOT_INDEPENDENT_EVIDENCE:
    "Menções repetidas não são evidências independentes",
  CANDIDATE_EVENTS_NOT_CONFIRMED:
    "Eventos candidatos sem confirmação independente",
  HUMAN_VALIDATION_NOT_PERFORMED: "Validação humana não realizada",
};
export const a09ScoreMeaning = [
  "sem sinal suportado pela gramática limitada",
  "menção de resistência",
  "evento candidato afirmativo",
] as const;

type A09 = S50Document["document"]["processing"]["a09"];
type A09Explanation = S50Document["document"]["processing"]["a09_explanation"];
export type ReviewStatus = "REQUIRED" | "NOT_INDICATED" | "NOT_OBSERVED";

/** Necessidade de revisão: explicação, depois campo booleano, senão não observada. */
export function a09ReviewStatus(
  value: Pick<A09, "requires_human_review">,
  explanation?: A09Explanation,
): ReviewStatus {
  return (
    explanation?.review_status ??
    (value.requires_human_review === true
      ? "REQUIRED"
      : value.requires_human_review === false
        ? "NOT_INDICATED"
        : "NOT_OBSERVED")
  );
}
export const reviewText: Record<ReviewStatus, string> = {
  REQUIRED: "Revisão humana indicada",
  NOT_INDICATED: "Revisão humana não indicada pela política",
  NOT_OBSERVED: "Necessidade de revisão não observada",
};

/** Prioridade consultiva: nunca converte null em 0 nem score em risco. */
export function describePriority(
  value: Pick<A09, "score" | "state">,
): Semantic {
  if (value.score === null)
    return {
      label: "Prioridade não calculada",
      description: `Sem score válido: ${
        a09Labels[value.state ?? "NOT_OBSERVED"] ?? "estado não reconhecido"
      }. Ausência de score não equivale a prioridade 0.`,
      tone: "neutral",
      code: value.state ?? null,
      known: value.state === undefined || Object.hasOwn(a09Labels, value.state),
    };
  return {
    label: `Prioridade ${value.score}`,
    description: `Ordinal consultivo: ${a09ScoreMeaning[value.score]}. Não é probabilidade nem risco epidemiológico.`,
    tone: value.score === 0 ? "neutral" : "attention",
    code: `score=${value.score}`,
    known: true,
  };
}

// ---------------------------------------------------------------------------
// Evidências, RAG e valores opcionais

const evidenceKinds: Record<string, string> = {
  literal_span: "Trecho literal da classificação",
  mention: "Menção textual",
  event_candidate: "Evento candidato · não confirmado",
  summary_source: "Trecho-fonte do resumo",
};
export const describeEvidenceKind = (kind: string) =>
  evidenceKinds[kind] ?? "Evidência de tipo não traduzido";

const mentionCategories: Record<string, string> = {
  microorganism: "Microrganismo",
  antimicrobial: "Antimicrobiano",
  resistance: "Resistência",
  one_health: "Saúde Única",
  location: "Local",
  date: "Data",
};
/** Categoria lexical da menção; não implica normalização ontológica. */
export const describeCategory = (code: string) =>
  mentionCategories[code] ?? null;

const spanFields: Record<string, string> = {
  normalized_title: "título normalizado",
  prepared_text: "texto preparado",
};
export const describeSpanField = (field: string) => spanFields[field] ?? field;

export const stageNames: Record<string, string> = {
  classification: "Classificação · A05",
  extraction: "Extração · A06",
  summarization: "Sumarização · A08",
};

const negation: Record<string, string> = {
  explicit: "negação explícita no texto",
  not_detected: "negação não detectada",
};
const uncertainty: Record<string, string> = {
  explicit: "incerteza explícita no texto",
  not_detected: "incerteza não detectada",
};
/** Negação/incerteza; "não detectada" não significa afirmação confirmada. */
export function describeQualifier(
  kind: "negation" | "uncertainty",
  code: string | undefined,
): Semantic | null {
  if (code === undefined) return null;
  const table = kind === "negation" ? negation : uncertainty;
  const translated = Object.hasOwn(table, code) ? table[code] : undefined;
  return {
    label: translated ?? "valor não traduzido",
    description:
      kind === "negation"
        ? "Qualificador de negação registrado pela extração."
        : "Qualificador de incerteza registrado pela extração.",
    tone: code === "explicit" ? "attention" : "neutral",
    code,
    known: translated !== undefined,
  };
}

const retrieval: Record<string, Entry> = {
  SUCCEEDED: {
    label: "Recuperação concluída",
    description:
      "A etapa de recuperação terminou; pode ter retornado zero trechos. Conclusão não indica relevância do contexto.",
    tone: "positive",
  },
  FAILED: {
    label: "Recuperação falhou",
    description:
      "A recuperação de contexto falhou para este documento. Falha não é resultado negativo.",
    tone: "error",
  },
  SKIPPED: {
    label: "Recuperação não executada",
    description: "A etapa de recuperação não foi executada nesta rota.",
    tone: "neutral",
  },
};
export const describeRetrieval = (code: unknown) =>
  lookup(
    retrieval,
    code,
    {
      label: "Recuperação não informada",
      description: "A projeção não declara o estado da recuperação.",
      tone: "neutral",
    },
    "Estado de recuperação não reconhecido",
  );

/** Contagem de lista opcional: undefined quando o campo não foi retornado. */
export function listCount(value: unknown): number | undefined {
  return Array.isArray(value) ? value.length : undefined;
}
export function formatCount(
  value: number | undefined,
  singular: string,
  plural: string,
): string {
  if (value === undefined) return "não informado";
  return `${value.toLocaleString("pt-BR")} ${value === 1 ? singular : plural}`;
}
/** Número de uma lista opcional, ou "não informado" quando ausente. */
export const countOrUnknown = (value: unknown) =>
  Array.isArray(value) ? value.length.toLocaleString("pt-BR") : "não informado";
/** Booleano opcional; ausência é exibida como não informada, nunca como "não". */
export function formatObserved(
  value: boolean | undefined,
  yes: string,
  no: string,
): string {
  return value === true ? yes : value === false ? no : "não informado";
}

const identityLabels: [string, string][] = [
  ["source_id", "Fonte"],
  ["published_at_raw", "Publicação declarada"],
  ["collected_at", "Coleta original"],
  ["event_date", "Data do evento"],
  ["language", "Idioma"],
  ["origin", "Origem"],
  ["content_scope", "Escopo do conteúdo"],
];
/** Somente campos de identidade realmente retornados, exibidos literalmente. */
export function identityFields(
  identity: Record<string, unknown>,
): { key: string; label: string; value: string }[] {
  return identityLabels.flatMap(([key, label]) => {
    const value = identity[key];
    return typeof value === "string" && value.length > 0
      ? [{ key, label, value }]
      : [];
  });
}

// ---------------------------------------------------------------------------
// Panorama do lote e filtros locais

export type S50Item = S50Overview["items"][number];

export interface BatchSummary {
  classification: Record<ClassificationKind, number>;
  review: Record<ReviewStatus, number>;
  priority: { 0: number; 1: number; 2: number; null: number };
}

/** Contagens derivadas apenas dos itens efetivamente carregados. */
export function summarizeItems(items: readonly S50Item[]): BatchSummary {
  const summary: BatchSummary = {
    classification: {
      relevant: 0,
      irrelevant: 0,
      abstained: 0,
      unavailable: 0,
    },
    review: { REQUIRED: 0, NOT_INDICATED: 0, NOT_OBSERVED: 0 },
    priority: { 0: 0, 1: 0, 2: 0, null: 0 },
  };
  for (const item of items) {
    summary.classification[describeClassification(item.classification).kind]++;
    summary.review[a09ReviewStatus(item.a09)]++;
    summary.priority[item.a09.score ?? "null"]++;
  }
  return summary;
}

export interface ItemFilters {
  query: string;
  classification: ClassificationKind | "";
  status: string;
}
export const emptyFilters: ItemFilters = {
  query: "",
  classification: "",
  status: "",
};
/** Filtro local ao lote carregado; busca somente identificador e versão. */
export function matchesFilters(item: S50Item, filters: ItemFilters): boolean {
  const query = filters.query.trim().toLocaleLowerCase("pt-BR");
  if (
    query &&
    !`${item.document_id} ${item.document_version}`
      .toLocaleLowerCase("pt-BR")
      .includes(query)
  )
    return false;
  if (
    filters.classification &&
    describeClassification(item.classification).kind !== filters.classification
  )
    return false;
  if (filters.status && statusKey(item.status) !== filters.status) return false;
  return true;
}
/** Chave de filtro do estado; estado ausente forma um grupo próprio. */
export const MISSING_STATUS = "__NOT_INFORMED__";
export const statusKey = (status: string | null | undefined) =>
  typeof status === "string" && status.length > 0 ? status : MISSING_STATUS;

// ---------------------------------------------------------------------------
// UX-02 — eventos candidatos e vínculos de evidência

const eventTypes: Record<string, string> = {
  outbreak: "Surto relatado no texto",
  resistance_detection: "Detecção de resistência relatada no texto",
  surveillance: "Vigilância relatada no texto",
};
/** Tipo de evento da gramática A06; null quando o código não é conhecido. */
export const describeEventType = (code: string | null) =>
  code ? (eventTypes[code] ?? null) : null;

const eventStates: Record<string, string> = {
  TEXTUAL_CANDIDATE_NOT_CONFIRMED: "Candidato textual não confirmado",
};
export const describeEventState = (code: string | null) =>
  code ? (eventStates[code] ?? null) : null;

const linkTexts: Record<string, string> = {
  linked: "Evidência vinculada",
  no_identity: "Sem identificador para vincular evidência",
  duplicate_identity: "Identificador repetido; vínculo não estabelecido",
  missing: "Evidência vinculada não disponível",
  ambiguous: "Mais de uma evidência com este identificador; vínculo ambíguo",
};
export const describeLink = (status: string) =>
  linkTexts[status] ?? "Vínculo não determinado";

// ---------------------------------------------------------------------------
// UX-03 — observações RAG por agente

const accessCodes: Record<string, string> = {
  NOT_OBSERVED: "Acesso ao texto não observado nesta projeção",
};
/** `accessed`: vocabulário observado na projeção dos lotes S50. */
export function describeAccess(code: string | undefined): Semantic {
  if (code === undefined)
    return {
      label: "Acesso não informado",
      description: "A observação não declara acesso ao texto do contexto.",
      tone: "neutral",
      code: null,
      known: true,
    };
  const label = Object.hasOwn(accessCodes, code)
    ? accessCodes[code]
    : undefined;
  return {
    label: label ?? "Estado de acesso não reconhecido",
    description:
      "Acesso registrado pela origem; não indica compreensão nem uso do conteúdo.",
    tone: "neutral",
    code,
    known: label !== undefined,
  };
}

/** Consumo no nível do agente: verdadeiro, falso ou não informado. */
export function describeConsumption(value: boolean | undefined): Semantic {
  if (value === true)
    return {
      label: "Consumo registrado",
      description:
        "A origem registrou consumo do contexto por este agente. Não comprova influência na resposta nem identifica quais trechos influíram.",
      tone: "info",
      code: "retrieval_consumed=true",
      known: true,
    };
  if (value === false)
    return {
      label: "Consumo não registrado",
      description:
        "A origem registrou que o contexto não foi consumido por este agente.",
      tone: "neutral",
      code: "retrieval_consumed=false",
      known: true,
    };
  return {
    label: "Consumo não informado",
    description: "O campo de consumo não foi retornado para este agente.",
    tone: "neutral",
    code: null,
    known: true,
  };
}

export function describeContractValidation(
  value: boolean | undefined,
): Semantic {
  if (value === undefined)
    return {
      label: "Validação não informada",
      description: "O estado de validação contratual não foi retornado.",
      tone: "neutral",
      code: null,
      known: true,
    };
  return {
    label: value ? "Contrato validado" : "Contrato não validado",
    description: value
      ? "A observação passou na validação contratual. Não é validação científica."
      : "A observação não passou na validação contratual (por exemplo, etapa sem sucesso).",
    tone: value ? "positive" : "attention",
    code: `contract_validated=${value}`,
    known: true,
  };
}

const ragLinkTexts: Record<string, string> = {
  linked: "Associada a um trecho recuperado",
  no_identity: "Sem identidade tipada para associação",
  missing: "Nenhum trecho recuperado com esta identidade",
  ambiguous:
    "Identidade repetida entre trechos recuperados; associação ambígua",
  incompatible: "Identidade incompatível com o trecho recuperado",
};
export const describeRagLink = (status: string) =>
  ragLinkTexts[status] ?? "Associação não determinada";

const scoreFormat = new Intl.NumberFormat("pt-BR", {
  maximumFractionDigits: 4,
});
/** Score de similaridade técnica, sem categorias nem limiares. */
export const formatScore = (value: number) => scoreFormat.format(value);

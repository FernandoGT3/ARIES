/**
 * UX-02A — modelagem apresentacional de achados A06 e evidências S50.
 *
 * Funções puras sobre campos já projetados por S50-A. Vínculos usam somente
 * identidades explícitas (`mention_id`, `event_id`, `evidence_id`); nunca
 * texto, posição, categoria ou `rule_id`. Identificadores derivados da
 * projeção valem apenas dentro desta consulta, não entre lotes ou versões.
 */
import type { S50Document } from "./s50-contracts";

type Doc = S50Document["document"];
export type Evidence = Doc["evidence"][number];
type A09Explanation = Doc["processing"]["a09_explanation"];

/** Estado de uma lista opcional dentro de um resultado genérico de agente. */
export type ListState =
  | "available" // lista presente com ao menos um registro válido
  | "empty" // lista presente e vazia
  | "absent" // campo não retornado
  | "invalid"; // campo presente, mas não é lista

export type FindingKind = "mention" | "event";

export type Link =
  | { status: "linked"; evidenceId: string }
  | { status: "no_identity" } // achado sem identificador próprio
  | { status: "duplicate_identity" } // mesmo identificador em mais de um achado
  | { status: "missing" } // nenhuma evidência com esse identificador
  | { status: "ambiguous"; evidenceIds: string[] }; // mais de uma evidência

export interface Finding {
  /** Chave estável dentro do documento consultado (tipo + posição original). */
  key: string;
  kind: FindingKind;
  /** Posição na lista original do agente; preserva a ordem documental. */
  index: number;
  id: string | null;
  text: string | null;
  category: string | null;
  eventType: string | null;
  state: string | null;
  negation: string | null;
  uncertainty: string | null;
  ruleId: string | null;
  link: Link;
}

export interface FindingList {
  state: ListState;
  findings: Finding[];
  /** Registros presentes, mas incompatíveis (não objeto ou campos mal tipados). */
  rejected: number;
}

const FIELDS = [
  "mention_id",
  "event_id",
  "rule_id",
  "category",
  "event_type",
  "text",
  "negation",
  "uncertainty",
  "state",
] as const;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

/**
 * Lê um registro de achado. Retorna null quando o objeto é incompatível:
 * campo conhecido com tipo diferente de string, ou nenhum campo reconhecido.
 */
function readRecord(
  value: unknown,
): Partial<Record<(typeof FIELDS)[number], string>> | null {
  if (!isRecord(value)) return null;
  const out: Partial<Record<(typeof FIELDS)[number], string>> = {};
  for (const field of FIELDS) {
    const raw = value[field];
    if (raw === undefined || raw === null) continue;
    if (typeof raw !== "string") return null;
    if (raw.length > 0) out[field] = raw;
  }
  return Object.keys(out).length > 0 ? out : null;
}

function readList(
  raw: unknown,
  kind: FindingKind,
): { state: ListState; records: Omit<Finding, "link">[]; rejected: number } {
  if (raw === undefined || raw === null)
    return { state: "absent", records: [], rejected: 0 };
  if (!Array.isArray(raw))
    return { state: "invalid", records: [], rejected: 0 };
  const records: Omit<Finding, "link">[] = [];
  let rejected = 0;
  raw.forEach((value, index) => {
    const record = readRecord(value);
    if (!record) {
      rejected++;
      return;
    }
    records.push({
      key: `${kind}-${index}`,
      kind,
      index,
      id: (kind === "mention" ? record.mention_id : record.event_id) ?? null,
      text: record.text ?? null,
      category: record.category ?? null,
      eventType: record.event_type ?? null,
      state: record.state ?? null,
      negation: record.negation ?? null,
      uncertainty: record.uncertainty ?? null,
      ruleId: record.rule_id ?? null,
    });
  });
  const state: ListState =
    raw.length === 0 ? "empty" : records.length > 0 ? "available" : "invalid";
  return { state, records, rejected };
}

const evidenceKind: Record<FindingKind, string> = {
  mention: "mention",
  event: "event_candidate",
};
/** Identidade explícita que uma evidência A06 declara para o tipo de achado. */
function evidenceIdentity(entry: Evidence, kind: FindingKind) {
  if (entry.stage !== "extraction" || entry.kind !== evidenceKind[kind])
    return undefined;
  return kind === "mention" ? entry.mention_id : entry.event_id;
}

function link(
  record: Omit<Finding, "link">,
  siblings: Omit<Finding, "link">[],
  evidence: readonly Evidence[],
  duplicateEvidenceIds: ReadonlySet<string>,
): Link {
  if (!record.id) return { status: "no_identity" };
  if (siblings.filter((other) => other.id === record.id).length > 1)
    return { status: "duplicate_identity" };
  const matches = evidence.filter(
    (entry) => evidenceIdentity(entry, record.kind) === record.id,
  );
  if (matches.length === 0) return { status: "missing" };
  if (matches.length > 1)
    return {
      status: "ambiguous",
      evidenceIds: matches.map((entry) => entry.evidence_id),
    };
  const evidenceId = matches[0]!.evidence_id;
  // Um evidence_id repetido na projeção não identifica uma única evidência.
  if (duplicateEvidenceIds.has(evidenceId))
    return { status: "ambiguous", evidenceIds: [evidenceId] };
  return { status: "linked", evidenceId };
}

export interface Investigation {
  /** Resultado A06 indisponível por redação de direitos. */
  redacted: boolean;
  /** Resultado A06 nulo sem redação (etapa não executada, falha etc.). */
  extractionAvailable: boolean;
  mentions: FindingList;
  events: FindingList;
  evidence: readonly Evidence[];
  /** evidence_id → chaves dos achados vinculados explicitamente a ela. */
  findingsByEvidence: ReadonlyMap<string, string[]>;
  /** evidence_id repetidos na projeção (não deveriam ocorrer). */
  duplicateEvidenceIds: ReadonlySet<string>;
}

export function buildInvestigation(doc: Doc): Investigation {
  const result = doc.processing.agents.extraction.result;
  const redacted = doc.validity.content_redacted;
  const evidence = doc.evidence;
  const seen = new Set<string>();
  const duplicateEvidenceIds = new Set<string>();
  for (const entry of evidence) {
    if (seen.has(entry.evidence_id))
      duplicateEvidenceIds.add(entry.evidence_id);
    seen.add(entry.evidence_id);
  }
  const build = (kind: FindingKind): FindingList => {
    if (!result) return { state: "absent", findings: [], rejected: 0 };
    const { state, records, rejected } = readList(
      kind === "mention" ? result.mentions : result.events,
      kind,
    );
    return {
      state,
      rejected,
      findings: records.map((record) => ({
        ...record,
        link: link(record, records, evidence, duplicateEvidenceIds),
      })),
    };
  };
  const mentions = build("mention");
  const events = build("event");
  const findingsByEvidence = new Map<string, string[]>();
  for (const finding of [...mentions.findings, ...events.findings])
    if (finding.link.status === "linked")
      findingsByEvidence.set(finding.link.evidenceId, [
        ...(findingsByEvidence.get(finding.link.evidenceId) ?? []),
        finding.key,
      ]);
  return {
    redacted,
    extractionAvailable: result !== null,
    mentions,
    events,
    evidence,
    findingsByEvidence,
    duplicateEvidenceIds,
  };
}

/** Evidência selecionável apenas se seu identificador for único na projeção. */
export function findEvidence(
  investigation: Investigation,
  evidenceId: string,
): Evidence | null {
  if (investigation.duplicateEvidenceIds.has(evidenceId)) return null;
  return (
    investigation.evidence.find((entry) => entry.evidence_id === evidenceId) ??
    null
  );
}

// ---------------------------------------------------------------------------
// Referências A09

export type ReferenceStatus =
  | "available" // evidence_id presente, único e com identidade coerente
  | "missing" // a explicação não traz evidence_id para a referência
  | "incompatible" // evidence_id ausente do documento ou de outro achado
  | "ambiguous"; // referência repetida com destinos distintos, ou id duplicado

export interface ResolvedReference {
  kind: "mention" | "event";
  id: string;
  status: ReferenceStatus;
  evidenceId: string | null;
}

export type SupportStatus =
  | "redacted" // referências redigidas pelos direitos de exibição
  | "not_observed" // explicação ausente
  | "none" // nenhuma referência localizada
  | "partial" // apenas parte das referências localizadas
  | "complete"; // origem declara AVAILABLE e todas foram confirmadas aqui

export interface A09Support {
  status: SupportStatus;
  references: ResolvedReference[];
  resolved: number;
}

/**
 * Confirma localmente cada referência A09 contra as evidências do documento.
 * `reference_status=NOT_AVAILABLE` não implica ausência de toda referência.
 */
export function resolveA09(
  explanation: A09Explanation | undefined,
  investigation: Investigation,
): A09Support {
  if (!explanation)
    return { status: "not_observed", references: [], resolved: 0 };
  if (explanation.reference_status === "REDACTED")
    return { status: "redacted", references: [], resolved: 0 };
  const references = explanation.references.map((ref): ResolvedReference => {
    const base = { kind: ref.kind, id: ref.id, evidenceId: null };
    const targets = new Set(
      explanation.references
        .filter((other) => other.kind === ref.kind && other.id === ref.id)
        .map((other) => other.evidence_id ?? ""),
    );
    if (targets.size > 1) return { ...base, status: "ambiguous" };
    if (!ref.evidence_id) return { ...base, status: "missing" };
    if (investigation.duplicateEvidenceIds.has(ref.evidence_id))
      return { ...base, status: "ambiguous" };
    const entry = findEvidence(investigation, ref.evidence_id);
    if (!entry || evidenceIdentity(entry, ref.kind) !== ref.id)
      return { ...base, status: "incompatible" };
    return { ...base, status: "available", evidenceId: ref.evidence_id };
  });
  const resolved = references.filter(
    (ref) => ref.status === "available",
  ).length;
  const status: SupportStatus =
    resolved === 0
      ? "none"
      : explanation.reference_status === "AVAILABLE" &&
          resolved === references.length
        ? "complete"
        : "partial";
  return { status, references, resolved };
}

/** evidence_id confirmados como referência A09. */
export function a09EvidenceIds(support: A09Support): ReadonlySet<string> {
  return new Set(
    support.references.flatMap((ref) =>
      ref.status === "available" && ref.evidenceId ? [ref.evidenceId] : [],
    ),
  );
}

// ---------------------------------------------------------------------------
// Filtros locais dos achados

export interface FindingFilters {
  kind: FindingKind | "all";
  category: string;
  linkedOnly: boolean;
  qualifiedOnly: boolean;
}
export const emptyFindingFilters: FindingFilters = {
  kind: "all",
  category: "",
  linkedOnly: false,
  qualifiedOnly: false,
};
/** Negação ou incerteza explícitas registradas pela extração. */
export const isQualified = (finding: Finding) =>
  finding.negation === "explicit" || finding.uncertainty === "explicit";

export function filterFindings(
  findings: readonly Finding[],
  filters: FindingFilters,
): Finding[] {
  return findings.filter(
    (finding) =>
      (filters.kind === "all" || finding.kind === filters.kind) &&
      (!filters.category || finding.category === filters.category) &&
      (!filters.linkedOnly || finding.link.status === "linked") &&
      (!filters.qualifiedOnly || isQualified(finding)),
  );
}

/** Categorias efetivamente presentes, na ordem de primeira ocorrência. */
export function presentCategories(findings: readonly Finding[]): string[] {
  return [
    ...new Set(
      findings.flatMap((finding) =>
        finding.category ? [finding.category] : [],
      ),
    ),
  ];
}

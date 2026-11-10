/**
 * UX-03A — modelagem apresentacional dos metadados RAG projetados por S50-A.
 *
 * Regra de identidade adotada (código, não inferência): os contratos de
 * contexto `s48-context-v1` (`extensions/s48/retrieval.py`) e MultiQuery
 * (`extensions/multi_query/retrieval.py`) declaram, para cada trecho incluído,
 * `id = hit.chunk_id` e `sha256 = fingerprint(hit)`; as referências de
 * `included`, `sent` e `cited` são projeções `{id, sha256}` desses trechos.
 * Portanto uma referência objeto correlaciona com um hit somente quando seu
 * `chunk_id` (ou `id`, pela regra acima) coincide com o `chunk_id` de
 * exatamente um hit. `sha256`, `content_sha256`, `prepared_id`, rank, score e
 * strings sem tipo nunca criam vínculo. Nada aqui busca texto de trechos.
 */
import type { S50Document } from "./s50-contracts";

type Rag = S50Document["document"]["rag"];
type RawHit = Rag["hits"][number];
type RawAgent = Rag["agents"][string];
type RawRef = NonNullable<RawAgent["included"]>[number];

export type RagAgent = "classification" | "extraction" | "summarization";
export const ragAgents: { name: RagAgent; code: string; label: string }[] = [
  { name: "classification", code: "A05", label: "Classificação" },
  { name: "extraction", code: "A06", label: "Extração" },
  { name: "summarization", code: "A08", label: "Sumarização" },
];
export type Observation = "included" | "sent" | "cited";
export const observations: { name: Observation; label: string }[] = [
  { name: "included", label: "Incluída no contexto" },
  { name: "sent", label: "Enviada ao endpoint" },
  { name: "cited", label: "Citada na resposta" },
];

export type HitStatus = "unique" | "no_identity" | "duplicate";
export interface RagHit {
  key: string;
  index: number;
  chunkId: string | null;
  preparedId: string | null;
  contentSha256: string | null;
  rank: number | null;
  score: number | null;
  status: HitStatus;
  raw: RawHit;
}

export type RefIdentity =
  | { kind: "chunk"; value: string; via: "chunk_id" | "id" }
  | { kind: "none" } // string sem tipo ou objeto sem chunk_id/id
  | { kind: "conflict" }; // chunk_id e id divergentes no mesmo objeto

export type RefLink =
  | { status: "linked"; hitKey: string }
  | { status: "no_identity" }
  | { status: "missing" } // nenhum hit com esta identidade
  | { status: "ambiguous"; hitKeys: string[] } // identidade repetida nos hits
  | { status: "incompatible"; reason: string };

export interface RagRef {
  key: string;
  agent: RagAgent;
  observation: Observation;
  index: number;
  form: "string" | "object";
  identity: RefIdentity;
  /** Campos realmente presentes, sem conversão. */
  fields: Partial<Record<RefField, string | number>>;
  /** Mesma identidade repetida na mesma lista (não removida). */
  duplicate: boolean;
  link: RefLink;
  raw: RawRef;
}
const REF_FIELDS = [
  "id",
  "sha256",
  "chunk_id",
  "prepared_id",
  "content_sha256",
  "rank",
  "score",
] as const;
type RefField = (typeof REF_FIELDS)[number];

export type ListState = "present" | "empty" | "absent";
export interface AgentTrace {
  agent: RagAgent;
  /** Agente presente em `rag.agents` (há observação registrada). */
  observed: boolean;
  lists: Record<Observation, { state: ListState; refs: RagRef[] }>;
  /** Consumo registrado no nível do agente; undefined = não informado. */
  consumed: boolean | undefined;
  contractValidated: boolean | undefined;
  accessed: string | undefined;
  citationProvenance: string | undefined;
}

export interface RagInvestigation {
  retrievalStatus: string | undefined;
  retrievalSha256: string | undefined;
  hits: RagHit[];
  agents: AgentTrace[];
  /** hitKey → referências vinculadas explicitamente a ele. */
  refsByHit: ReadonlyMap<string, RagRef[]>;
  /** Referências sem vínculo inequívoco com um hit. */
  unmatched: RagRef[];
}

const text = (value: unknown) =>
  typeof value === "string" && value.length > 0 ? value : null;
const num = (value: unknown) =>
  typeof value === "number" && Number.isFinite(value) ? value : null;

function readHits(raw: readonly RawHit[]): RagHit[] {
  const counts = new Map<string, number>();
  for (const hit of raw) {
    const id = text(hit.chunk_id);
    if (id) counts.set(id, (counts.get(id) ?? 0) + 1);
  }
  return raw.map((hit, index) => {
    const chunkId = text(hit.chunk_id);
    return {
      key: `hit-${index}`,
      index,
      chunkId,
      preparedId: text(hit.prepared_id),
      contentSha256: text(hit.content_sha256),
      rank: num(hit.rank),
      score: num(hit.score),
      status: !chunkId
        ? "no_identity"
        : (counts.get(chunkId) ?? 0) > 1
          ? "duplicate"
          : "unique",
      raw: hit,
    };
  });
}

function identityOf(raw: RawRef): RefIdentity {
  if (typeof raw === "string") return { kind: "none" };
  const chunkId = text(raw.chunk_id);
  const id = text(raw.id);
  if (chunkId && id && chunkId !== id) return { kind: "conflict" };
  if (chunkId) return { kind: "chunk", value: chunkId, via: "chunk_id" };
  if (id) return { kind: "chunk", value: id, via: "id" };
  return { kind: "none" };
}

function fieldsOf(raw: RawRef): RagRef["fields"] {
  if (typeof raw === "string") return {};
  const out: RagRef["fields"] = {};
  for (const field of REF_FIELDS) {
    const value = raw[field];
    if (typeof value === "string" || typeof value === "number")
      out[field] = value;
  }
  return out;
}

function linkOf(
  identity: RefIdentity,
  fields: RagRef["fields"],
  hits: readonly RagHit[],
): RefLink {
  if (identity.kind === "none") return { status: "no_identity" };
  if (identity.kind === "conflict")
    return {
      status: "incompatible",
      reason: "chunk_id e id divergentes na mesma referência",
    };
  const matches = hits.filter((hit) => hit.chunkId === identity.value);
  if (matches.length === 0) return { status: "missing" };
  if (matches.length > 1)
    return { status: "ambiguous", hitKeys: matches.map((hit) => hit.key) };
  const hit = matches[0]!;
  // Campos tipados presentes nos dois lados precisam concordar.
  if (
    fields.content_sha256 !== undefined &&
    hit.contentSha256 !== null &&
    fields.content_sha256 !== hit.contentSha256
  )
    return { status: "incompatible", reason: "content_sha256 divergente" };
  if (
    fields.prepared_id !== undefined &&
    hit.preparedId !== null &&
    fields.prepared_id !== hit.preparedId
  )
    return { status: "incompatible", reason: "prepared_id divergente" };
  return { status: "linked", hitKey: hit.key };
}

export function buildRagInvestigation(rag: Rag): RagInvestigation {
  const hits = readHits(rag.hits);
  const all: RagRef[] = [];
  const agents = ragAgents.map(({ name }): AgentTrace => {
    const raw = Object.hasOwn(rag.agents, name) ? rag.agents[name] : undefined;
    const lists = {} as AgentTrace["lists"];
    for (const { name: observation } of observations) {
      const values = raw?.[observation];
      if (values === undefined) {
        lists[observation] = { state: "absent", refs: [] };
        continue;
      }
      const seen = new Map<string, number>();
      const refs = values.map((value, index): RagRef => {
        const identity = identityOf(value);
        const fields = fieldsOf(value);
        const identityKey = identity.kind === "chunk" ? identity.value : null;
        if (identityKey)
          seen.set(identityKey, (seen.get(identityKey) ?? 0) + 1);
        return {
          key: `${name}-${observation}-${index}`,
          agent: name,
          observation,
          index,
          form: typeof value === "string" ? "string" : "object",
          identity,
          fields,
          duplicate: false,
          link: linkOf(identity, fields, hits),
          raw: value,
        };
      });
      for (const ref of refs)
        if (ref.identity.kind === "chunk")
          ref.duplicate = (seen.get(ref.identity.value) ?? 0) > 1;
      lists[observation] = {
        state: refs.length ? "present" : "empty",
        refs,
      };
      all.push(...refs);
    }
    return {
      agent: name,
      observed: raw !== undefined,
      lists,
      consumed:
        typeof raw?.retrieval_consumed === "boolean"
          ? raw.retrieval_consumed
          : undefined,
      contractValidated:
        typeof raw?.contract_validated === "boolean"
          ? raw.contract_validated
          : undefined,
      accessed: text(raw?.accessed) ?? undefined,
      citationProvenance: text(raw?.citation_provenance) ?? undefined,
    };
  });
  // Mesma identidade com sha256 distintos não descreve o mesmo trecho incluído.
  const shaByChunk = new Map<string, Set<string>>();
  for (const ref of all)
    if (ref.identity.kind === "chunk" && typeof ref.fields.sha256 === "string")
      shaByChunk.set(
        ref.identity.value,
        (shaByChunk.get(ref.identity.value) ?? new Set()).add(
          ref.fields.sha256,
        ),
      );
  for (const ref of all)
    if (
      ref.link.status === "linked" &&
      ref.identity.kind === "chunk" &&
      (shaByChunk.get(ref.identity.value)?.size ?? 0) > 1
    )
      ref.link = {
        status: "incompatible",
        reason: "sha256 divergente entre referências do mesmo trecho",
      };
  const refsByHit = new Map<string, RagRef[]>();
  const unmatched: RagRef[] = [];
  for (const ref of all) {
    if (ref.link.status === "linked")
      refsByHit.set(ref.link.hitKey, [
        ...(refsByHit.get(ref.link.hitKey) ?? []),
        ref,
      ]);
    else unmatched.push(ref);
  }
  return {
    retrievalStatus: text(rag.retrieval_status) ?? undefined,
    retrievalSha256: text(rag.retrieval_sha256) ?? undefined,
    hits,
    agents,
    refsByHit,
    unmatched,
  };
}

/** Observações vinculadas de um hit, por agente (nunca inclui consumo). */
export function hitObservations(
  investigation: RagInvestigation,
  hitKey: string,
): Map<RagAgent, Set<Observation>> {
  const result = new Map<RagAgent, Set<Observation>>();
  for (const ref of investigation.refsByHit.get(hitKey) ?? [])
    result.set(
      ref.agent,
      (result.get(ref.agent) ?? new Set()).add(ref.observation),
    );
  return result;
}

// ---------------------------------------------------------------------------
// Itens do explorador e filtros locais

export type RagItem =
  | { kind: "hit"; key: string; hit: RagHit }
  | { kind: "ref"; key: string; ref: RagRef };

export interface RagFilters {
  agent: RagAgent | "all";
  observation: Observation | "all";
  correlation: "all" | "linked" | "unlinked";
}
export const emptyRagFilters: RagFilters = {
  agent: "all",
  observation: "all",
  correlation: "all",
};

/** Hits na ordem recebida, seguidos das referências sem vínculo. */
export function ragItems(investigation: RagInvestigation): RagItem[] {
  return [
    ...investigation.hits.map((hit): RagItem => ({
      kind: "hit",
      key: hit.key,
      hit,
    })),
    ...investigation.unmatched.map((ref): RagItem => ({
      kind: "ref",
      key: ref.key,
      ref,
    })),
  ];
}

export function filterRagItems(
  investigation: RagInvestigation,
  items: readonly RagItem[],
  filters: RagFilters,
): RagItem[] {
  const matches = (ref: RagRef) =>
    (filters.agent === "all" || ref.agent === filters.agent) &&
    (filters.observation === "all" || ref.observation === filters.observation);
  const scoped = filters.agent !== "all" || filters.observation !== "all";
  return items.filter((item) => {
    if (item.kind === "ref")
      return filters.correlation !== "linked" && matches(item.ref);
    const refs = investigation.refsByHit.get(item.key) ?? [];
    if (filters.correlation === "linked" && refs.length === 0) return false;
    if (filters.correlation === "unlinked" && refs.length > 0) return false;
    return !scoped || refs.some(matches);
  });
}

/** Identificador longo encurtado só para listas; o valor integral fica no inspetor. */
export function shortId(value: string): string {
  return value.length > 22 ? `${value.slice(0, 10)}…${value.slice(-6)}` : value;
}

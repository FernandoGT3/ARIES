/**
 * UX-04A — apresentação e ciclo de vida da revisão consultiva S50-B.
 *
 * Funções puras sobre o contrato existente (`demo/s50_b/core.py`):
 * - idempotência por (operador, request_id); `request_sha256` cobre
 *   request_id, decision, rationale, evidence_ids, supersedes e binding, mas
 *   não o ticket. Reenviar a mesma tentativa com ticket renovado mantém a
 *   mesma requisição lógica;
 * - correção por `supersedes` = evento mais recente do mesmo alvo;
 * - erros sanitizados `{"error": "S50B_*"}` com HTTP 403/409.
 * Nenhum estado aqui existe no backend; nada substitui sua validação.
 */
import { z } from "zod";
import { s50DocumentSchema } from "./s50-contracts";

const sha = z.string().regex(/^[0-9a-f]{64}$/);

/** Evento retornado; campos adicionais do servidor são opcionais aqui. */
export const feedbackEventSchema = z.object({
  event_sha256: sha,
  operator: z.string(),
  created_at: z.string(),
  decision: z.string(),
  rationale: z.string(),
  provenance: z.enum(["TEST_ONLY", "HUMAN_FEEDBACK"]),
  alert_authorized: z.literal(false),
  request_id: z.string().optional(),
  supersedes: sha.nullable().optional(),
  evidence_ids: z.array(sha).optional(),
  sequence: z.number().int().optional(),
});
export type FeedbackEvent = z.infer<typeof feedbackEventSchema>;

export const feedbackContextSchema = z.object({
  operator: z.string(),
  ticket: z.record(z.string(), z.unknown()),
  signature: z.string(),
  history: z.array(feedbackEventSchema),
  decisions: z.array(z.string()),
  alert_authorized: z.literal(false),
  view: s50DocumentSchema,
});
export type FeedbackContext = z.infer<typeof feedbackContextSchema>;

// ---------------------------------------------------------------------------
// Decisões

export interface DecisionOption {
  code: string;
  label: string;
  description: string;
  known: boolean;
}
const decisionTexts: Record<string, [string, string]> = {
  PERTINENT: [
    "Pertinente",
    "Na avaliação do operador, o resultado é pertinente ao monitoramento.",
  ],
  NOT_PERTINENT: [
    "Não pertinente",
    "Na avaliação do operador, o resultado não é pertinente.",
  ],
  INCONCLUSIVE: [
    "Inconclusivo",
    "As evidências disponíveis não permitem decidir.",
  ],
  INVESTIGATE: [
    "Investigação adicional",
    "Solicita apuração complementar; não confirma nada.",
  ],
  CONTEST: [
    "Contestação",
    "Contesta a interpretação apresentada pelos agentes.",
  ],
};
export function describeDecision(code: string): DecisionOption {
  const text = Object.hasOwn(decisionTexts, code)
    ? decisionTexts[code]
    : undefined;
  return text
    ? { code, label: text[0], description: text[1], known: true }
    : {
        code,
        label: "Decisão não traduzida",
        description:
          "Código autorizado pelo serviço sem tradução nesta interface.",
        known: false,
      };
}
/** Somente as decisões autorizadas pelo contexto, sem repetição, na ordem recebida. */
export function decisionOptions(
  authorized: readonly string[],
): DecisionOption[] {
  return [...new Set(authorized)].map(describeDecision);
}
/** Mantém a escolha se ainda autorizada; com uma única opção, ela é a escolha. */
export function reconcileDecision(
  current: string | null,
  authorized: readonly string[],
): string | null {
  if (current !== null && authorized.includes(current)) return current;
  return authorized.length === 1 ? authorized[0]! : null;
}

// ---------------------------------------------------------------------------
// Validação local (auxilia; o servidor continua decidindo)

export const RATIONALE_LIMIT = 2000;
/** Python `len`: pontos de código, não unidades UTF-16. */
export const codePoints = (text: string) => [...text].length;
const control = /\p{C}/u;

export interface DraftIssues {
  decision?: string;
  rationale?: string;
  evidence?: string;
}
export function validateDraft(
  draft: { decision: string | null; rationale: string; evidence: string[] },
  authorized: readonly string[],
  allowedEvidence: readonly string[],
): DraftIssues {
  const issues: DraftIssues = {};
  if (authorized.length === 0)
    issues.decision =
      "O serviço não autorizou nenhuma decisão para este contexto.";
  else if (draft.decision === null) issues.decision = "Escolha uma decisão.";
  else if (!authorized.includes(draft.decision))
    issues.decision = "A decisão escolhida não está autorizada neste contexto.";
  if (!draft.rationale.trim())
    issues.rationale = "Escreva uma justificativa (espaços não contam).";
  else if (codePoints(draft.rationale) > RATIONALE_LIMIT)
    issues.rationale = `A justificativa excede ${RATIONALE_LIMIT} caracteres.`;
  else if (control.test(draft.rationale))
    issues.rationale =
      "Remova quebras de linha, tabulações ou caracteres de controle; o serviço não os aceita.";
  if (draft.evidence.some((id) => !allowedEvidence.includes(id)))
    issues.evidence = "Há evidência selecionada fora da vista permitida.";
  return issues;
}
export const hasIssues = (issues: DraftIssues) =>
  Object.values(issues).some(Boolean);

// ---------------------------------------------------------------------------
// Tentativa congelada e respostas do servidor

/** Conteúdo lógico de uma submissão; não muda enquanto o resultado é incerto. */
export interface Attempt {
  /** Forma canônica do binding do ticket usado no primeiro envio. */
  binding: string;
  requestId: string;
  decision: string;
  rationale: string;
  evidenceIds: string[];
  supersedes: string | null;
}
/** Corpo exato do contrato: nenhum campo adicional, identidade fica no servidor. */
export function requestBody(
  context: FeedbackContext,
  attempt: Attempt,
): string {
  return JSON.stringify({
    ticket: context.ticket,
    signature: context.signature,
    request_id: attempt.requestId,
    decision: attempt.decision,
    rationale: attempt.rationale,
    evidence_ids: attempt.evidenceIds,
    supersedes: attempt.supersedes,
  });
}
/** Serialização canônica (chaves ordenadas) para comparar estruturas recebidas. */
export function canonical(value: unknown): string {
  if (Array.isArray(value)) return `[${value.map(canonical).join(",")}]`;
  if (value && typeof value === "object")
    return `{${Object.entries(value)
      .sort(([a], [b]) => a.localeCompare(b))
      .map(([k, v]) => `${JSON.stringify(k)}:${canonical(v)}`)
      .join(",")}}`;
  return JSON.stringify(value) ?? "undefined";
}
/** Binding assinado no ticket; entra no request_sha256 do servidor. */
export const bindingKey = (context: FeedbackContext) =>
  canonical(context.ticket.binding);

/** Predecessor de uma nova submissão: o evento mais recente do histórico. */
export const predecessor = (context: FeedbackContext) =>
  context.history.at(-1)?.event_sha256 ?? null;

/** Expiração declarada no ticket, quando presente (segundos UNIX). */
export function ticketExpiry(context: FeedbackContext): number | null {
  const value = context.ticket.expires;
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

const CODE = /^S50B_[A-Z0-9_]{1,80}$/;
/** Código sanitizado do corpo de erro; qualquer outro conteúdo é descartado. */
export function errorCode(body: unknown): string | null {
  if (typeof body !== "object" || body === null || !("error" in body))
    return null;
  const value = (body as { error: unknown }).error;
  return typeof value === "string" && CODE.test(value) ? value : null;
}

export interface Notice {
  tone: "error" | "attention" | "info" | "positive";
  title: string;
  message: string;
  code: string | null;
}
const codeTexts: Record<string, [string, string]> = {
  S50B_UNAUTHENTICATED: [
    "Token não aceito",
    "O serviço local não reconheceu o token informado.",
  ],
  S50B_DISABLED_OR_ORIGIN: [
    "Feedback indisponível neste ambiente",
    "O proxy de feedback está desabilitado ou recusou a origem do pedido.",
  ],
  S50B_DISABLED: [
    "Feedback desabilitado",
    "O serviço foi iniciado sem configuração de autenticação.",
  ],
  S50B_ORIGIN: [
    "Origem recusada",
    "O serviço recusou a origem do pedido; abra o portal pelo endereço local configurado.",
  ],
  S50B_TICKET: [
    "Ticket expirado ou inválido",
    "O ticket desta sessão expirou ou não é mais aceito (por exemplo, após reinício do serviço).",
  ],
  S50B_STALE: [
    "Documento mudou",
    "O resultado de origem mudou desde a abertura do contexto.",
  ],
  S50B_REVISION_CONFLICT: [
    "Histórico mudou",
    "Outro registro foi gravado para este resultado depois da abertura do contexto.",
  ],
  S50B_IDEMPOTENCY: [
    "Identificador já utilizado",
    "Já existe um registro com este identificador de requisição e conteúdo diferente.",
  ],
  S50B_RATIONALE: [
    "Justificativa recusada",
    "O serviço recusou a justificativa (vazia, longa demais ou com caracteres de controle).",
  ],
  S50B_EVIDENCE: [
    "Evidências recusadas",
    "Alguma evidência selecionada não pertence à vista permitida.",
  ],
  S50B_DISPLAY_DENIED: [
    "Revisão não permitida",
    "Os direitos de exibição deste resultado não permitem revisão.",
  ],
  S50B_HISTORY_RIGHTS_CHANGED: [
    "Direitos do histórico mudaram",
    "Registros anteriores referem evidências que deixaram de ser exibíveis.",
  ],
};
/** Mensagem a partir do código sanitizado; desconhecido vira texto genérico. */
export function describeRejection(code: string | null): Notice {
  const text =
    code && Object.hasOwn(codeTexts, code) ? codeTexts[code] : undefined;
  return {
    tone: "error",
    title: text?.[0] ?? "Pedido recusado pelo serviço",
    message:
      text?.[1] ??
      "O serviço recusou o pedido sem um motivo específico (autenticação, direitos, versão ou armazenamento).",
    code,
  };
}

export type PostOutcome =
  | { kind: "confirmed"; event: FeedbackEvent }
  | { kind: "rejected"; code: string | null }
  | { kind: "uncertain"; reason: string; code?: string | null };

/**
 * Códigos que o servidor (`demo/s50_b/server.py`, `core.py`) e o proxy Vite
 * levantam como `ContractError` antes do COMMIT: a requisição não foi gravada.
 * `S50B_VALIDATION_OR_STORAGE_FAILED` (OSError/sqlite3.Error genéricos, que
 * incluem falhas no próprio COMMIT) e códigos desconhecidos ficam de fora.
 */
const DEFINITIVE = new Set([
  "S50B_DISABLED_OR_ORIGIN",
  "S50B_ORIGIN",
  "S50B_UNAUTHENTICATED",
  "S50B_DISABLED",
  "S50B_AUTH_CONFIG",
  "S50B_ROUTE",
  "S50B_BODY",
  "S50B_SOURCE_INVALID",
  "S50B_REQUEST_SCHEMA",
  "S50B_TICKET",
  "S50B_STALE",
  "S50B_SOURCE",
  "S50B_SOURCE_BINDING",
  "S50B_DISPLAY_DENIED",
  "S50B_IDEMPOTENCY",
  "S50B_REVISION_CONFLICT",
  "S50B_EVENT_SCHEMA",
  "S50B_CHAIN",
  "S50B_HASH",
  "S50B_RATIONALE",
  "S50B_TIME",
  "S50B_BINDING",
  "S50B_EVIDENCE",
  "S50B_REQUEST_HASH",
  "S50B_INDEX",
  "S50B_REVISION_CHAIN",
  "S50B_DATABASE_SCHEMA",
  "S50B_PATH",
  "S50B_OWNER",
  "S50B_MODE",
  "S50B_DUPLICATE_FIELD",
]);

/** Evento corresponde à tentativa: operador, request_id e conteúdo lógico. */
export function matchesAttempt(
  event: FeedbackEvent,
  attempt: Attempt,
  operator: string,
): boolean {
  return (
    event.operator === operator &&
    event.request_id === attempt.requestId &&
    event.decision === attempt.decision &&
    event.rationale === attempt.rationale &&
    (event.evidence_ids === undefined ||
      canonical(event.evidence_ids) === canonical(attempt.evidenceIds)) &&
    (event.supersedes === undefined || event.supersedes === attempt.supersedes)
  );
}

/**
 * Classifica a resposta de um POST. Recusa definitiva só para 403/409 com
 * código pré-gravação conhecido. Falha de rede, outro status, código genérico
 * ou desconhecido, ou 200 que não corresponde à tentativa são incertos.
 */
export function classifyPost(
  response: { ok: boolean; status: number; body: unknown } | null,
  attempt: Attempt,
  operator: string,
): PostOutcome {
  if (response === null)
    return { kind: "uncertain", reason: "Sem resposta do serviço." };
  if (response.ok) {
    const parsed = feedbackEventSchema.safeParse(response.body);
    if (parsed.success && matchesAttempt(parsed.data, attempt, operator))
      return { kind: "confirmed", event: parsed.data };
    return {
      kind: "uncertain",
      reason: "A resposta de sucesso não corresponde à submissão enviada.",
    };
  }
  const code = errorCode(response.body);
  if ((response.status === 403 || response.status === 409) && code)
    return DEFINITIVE.has(code)
      ? { kind: "rejected", code }
      : {
          kind: "uncertain",
          code,
          reason:
            "O serviço respondeu com um código que não comprova se o registro foi gravado.",
        };
  return {
    kind: "uncertain",
    reason: `Resposta inesperada do serviço (HTTP ${response.status}).`,
  };
}

/** Procura no histórico o evento desta tentativa (mesmo operador e request_id). */
export function findAttempt(
  context: FeedbackContext,
  attempt: Attempt,
): FeedbackEvent | null {
  return (
    context.history.find(
      (event) =>
        event.operator === context.operator &&
        event.request_id === attempt.requestId,
    ) ?? null
  );
}

// ---------------------------------------------------------------------------
// Ciclo de vida da revisão (estado do frontend)

export type Phase =
  | "signed_out" // aguardando autenticação
  | "authenticating"
  | "ready" // contexto autenticado e validado; preenchendo
  | "submitting"
  | "confirmed" // registro confirmado pelo servidor
  | "uncertain" // POST enviado sem confirmação; tentativa congelada
  | "verifying"; // consultando histórico para resolver a incerteza

export interface Draft {
  decision: string | null;
  rationale: string;
  evidence: string[];
}
export interface ReviewState {
  phase: Phase;
  context: FeedbackContext | null;
  draft: Draft;
  /** Tentativa congelada (submitting/uncertain/verifying). */
  attempt: Attempt | null;
  /** Evento confirmado da última tentativa. */
  confirmed: FeedbackEvent | null;
  /** Confirmado, mas a releitura falhou ou ainda não contém o registro. */
  historyStale: boolean;
  /** O histórico em contexto contém o registro confirmado (correção liberada). */
  historySynced: boolean;
  /** Na incerteza: histórico relido e tentativa não encontrada. */
  verifiedAbsent: boolean;
  /** A tentativa congelada já ficou sem confirmação ao menos uma vez. */
  wasUncertain: boolean;
  notice: Notice | null;
  /** request_id da próxima tentativa nova. */
  nextRequestId: string;
}
const emptyDraft: Draft = { decision: null, rationale: "", evidence: [] };
export const initialReview = (requestId: string): ReviewState => ({
  phase: "signed_out",
  context: null,
  draft: emptyDraft,
  attempt: null,
  confirmed: null,
  historyStale: false,
  historySynced: false,
  verifiedAbsent: false,
  wasUncertain: false,
  notice: null,
  nextRequestId: requestId,
});

/**
 * Reenvio manual permitido: tentativa incerta, ticket atual com o mesmo
 * binding (request_sha256 idêntico) e nenhum evento com este request_id e
 * conteúdo divergente no histórico em contexto.
 */
export function canResend(state: ReviewState): boolean {
  const { phase, attempt, context } = state;
  return (
    phase === "uncertain" &&
    attempt !== null &&
    context !== null &&
    bindingKey(context) === attempt.binding &&
    findAttempt(context, attempt) === null
  );
}

export type ReviewAction =
  | { type: "AUTH_START" }
  | { type: "AUTH_OK"; context: FeedbackContext }
  | { type: "AUTH_FAIL"; notice: Notice }
  | { type: "SIGN_OUT"; requestId: string }
  | { type: "DRAFT"; draft: Partial<Draft> }
  | { type: "SUBMIT_START"; attempt: Attempt }
  | { type: "SUBMIT_DONE"; outcome: PostOutcome; requestId: string }
  | { type: "HISTORY_OK"; context: FeedbackContext }
  | { type: "HISTORY_FAIL"; notice: Notice }
  | { type: "VERIFY_START" }
  | { type: "VERIFY_DONE"; context: FeedbackContext }
  | { type: "VERIFY_FAIL"; notice: Notice }
  | { type: "NEW_REVIEW"; requestId: string };

/** Transições permitidas; ações fora de fase são ignoradas (respostas tardias). */
export function reviewReducer(
  state: ReviewState,
  action: ReviewAction,
): ReviewState {
  switch (action.type) {
    case "AUTH_START":
      return state.phase === "signed_out"
        ? { ...state, phase: "authenticating", notice: null }
        : state;
    case "AUTH_OK":
      if (state.phase !== "authenticating") return state;
      return {
        ...state,
        phase: "ready",
        context: action.context,
        draft: {
          ...state.draft,
          decision: reconcileDecision(
            state.draft.decision,
            action.context.decisions,
          ),
        },
      };
    case "AUTH_FAIL":
      return state.phase === "authenticating"
        ? { ...state, phase: "signed_out", notice: action.notice }
        : state;
    case "SIGN_OUT":
      return initialReview(action.requestId);
    case "DRAFT":
      return state.phase === "ready"
        ? { ...state, draft: { ...state.draft, ...action.draft }, notice: null }
        : state;
    case "SUBMIT_START":
      if (state.phase === "uncertain") {
        if (!canResend(state) || action.attempt !== state.attempt) return state;
      } else if (state.phase !== "ready") return state;
      return {
        ...state,
        phase: "submitting",
        attempt: action.attempt,
        notice: null,
      };
    case "SUBMIT_DONE": {
      if (state.phase !== "submitting" || !state.attempt) return state;
      const outcome = action.outcome;
      if (outcome.kind === "confirmed")
        return {
          ...state,
          phase: "confirmed",
          confirmed: outcome.event,
          attempt: null,
          verifiedAbsent: false,
          wasUncertain: false,
          historyStale: false,
          historySynced: false,
          draft: emptyDraft,
          nextRequestId: action.requestId,
          notice: null,
        };
      if (outcome.kind === "uncertain")
        return {
          ...state,
          phase: "uncertain",
          verifiedAbsent: false,
          wasUncertain: true,
          notice: {
            tone: "attention",
            title: "Submissão sem confirmação",
            message: `${outcome.reason} O registro pode ter sido gravado. Verifique o histórico antes de qualquer reenvio.`,
            code: outcome.code ?? null,
          },
        };
      if (!state.wasUncertain || settlesAbsence(outcome.code))
        return rejectToDraft(state, outcome.code, action.requestId);
      const rejection = describeRejection(outcome.code);
      return {
        ...state,
        phase: "uncertain",
        verifiedAbsent: false,
        notice: {
          ...rejection,
          message:
            outcome.code === "S50B_IDEMPOTENCY"
              ? `${rejection.message} Uma tentativa anterior provavelmente foi gravada com outro vínculo; consulte o histórico.`
              : `${rejection.message} O resultado da submissão anterior continua desconhecido; verifique o histórico.`,
        },
      };
    }
    case "HISTORY_OK":
      if (state.phase === "confirmed") {
        const present = action.context.history.some(
          (event) => event.event_sha256 === state.confirmed?.event_sha256,
        );
        return present
          ? {
              ...state,
              context: action.context,
              historyStale: false,
              historySynced: true,
              notice: null,
            }
          : {
              ...state,
              context: action.context,
              historyStale: true,
              historySynced: false,
              notice: {
                tone: "attention",
                title: "Histórico não atualizado",
                message:
                  "O histórico relido ainda não contém o registro confirmado. Atualize novamente antes de registrar uma correção.",
                code: null,
              },
            };
      }
      return state.phase === "ready"
        ? {
            ...state,
            context: action.context,
            notice: null,
            draft: {
              ...state.draft,
              decision: reconcileDecision(
                state.draft.decision,
                action.context.decisions,
              ),
            },
          }
        : state;
    case "HISTORY_FAIL":
      return state.phase === "confirmed"
        ? {
            ...state,
            historyStale: true,
            historySynced: false,
            notice: action.notice,
          }
        : state.phase === "ready"
          ? { ...state, notice: action.notice }
          : state;
    case "VERIFY_START":
      return state.phase === "uncertain"
        ? { ...state, phase: "verifying" }
        : state;
    case "VERIFY_DONE": {
      if (state.phase !== "verifying" || !state.attempt) return state;
      const found = findAttempt(action.context, state.attempt);
      if (
        found &&
        matchesAttempt(found, state.attempt, action.context.operator)
      )
        return {
          ...state,
          phase: "confirmed",
          context: action.context,
          confirmed: found,
          attempt: null,
          historyStale: false,
          historySynced: true,
          verifiedAbsent: false,
          wasUncertain: false,
          draft: emptyDraft,
          notice: null,
        };
      const uncertain = {
        ...state,
        phase: "uncertain" as const,
        context: action.context,
        verifiedAbsent: false,
      };
      if (found)
        return {
          ...uncertain,
          notice: {
            tone: "error",
            title: "Registro divergente com o mesmo identificador",
            message:
              "O histórico tem um registro com este identificador de requisição e conteúdo diferente. O reenvio foi bloqueado; revise o histórico.",
            code: null,
          },
        };
      if (bindingKey(action.context) !== state.attempt.binding)
        return {
          ...uncertain,
          notice: {
            tone: "attention",
            title: "Vínculo do resultado mudou",
            message:
              "O ticket renovado descreve outra versão do resultado de origem. Reenviar criaria uma requisição diferente com o mesmo identificador, por isso o reenvio foi bloqueado. A tentativa não aparece no histórico atual; encerre e registre uma nova avaliação se necessário.",
            code: null,
          },
        };
      return {
        ...uncertain,
        verifiedAbsent: true,
        notice: {
          tone: "info",
          title: "Registro não encontrado no histórico",
          message:
            "A tentativa não aparece no histórico consultado agora. Você pode reenviar exatamente a mesma submissão, com o mesmo identificador; se ela tiver sido gravada nesse meio-tempo, o serviço devolverá o registro existente.",
          code: null,
        },
      };
    }
    case "VERIFY_FAIL":
      return state.phase === "verifying"
        ? { ...state, phase: "uncertain", notice: action.notice }
        : state;
    case "NEW_REVIEW":
      return state.phase === "confirmed" && state.historySynced
        ? {
            ...state,
            phase: "ready",
            confirmed: null,
            historyStale: false,
            historySynced: false,
            draft: {
              ...emptyDraft,
              decision: reconcileDecision(null, state.context?.decisions ?? []),
            },
            nextRequestId: action.requestId,
          }
        : state;
  }
}
/**
 * Códigos levantados pelo servidor depois da busca por (operador, request_id)
 * em `Store.append`: nenhum evento com este request_id existia naquele momento.
 */
const AFTER_IDEMPOTENCY_LOOKUP = new Set([
  "S50B_REVISION_CONFLICT",
  "S50B_RATIONALE",
  "S50B_EVIDENCE",
  "S50B_EVENT_SCHEMA",
]);
const settlesAbsence = (code: string | null) =>
  code !== null && AFTER_IDEMPOTENCY_LOOKUP.has(code);
function rejectToDraft(
  state: ReviewState,
  code: string | null,
  requestId: string,
): ReviewState {
  const attempt = state.attempt!;
  return {
    ...state,
    phase: "ready",
    attempt: null,
    verifiedAbsent: false,
    wasUncertain: false,
    // Recusa definitiva: nada gravado; o conteúdo volta para edição.
    draft: {
      decision: attempt.decision,
      rationale: attempt.rationale,
      evidence: attempt.evidenceIds,
    },
    nextRequestId: requestId,
    notice: describeRejection(code),
  };
}

// ---------------------------------------------------------------------------
// Histórico

export interface HistoryEntry {
  event: FeedbackEvent;
  /** Posição 1..n no histórico deste resultado. */
  index: number;
  /** Índice do evento que esta correção sucede; null = registro inicial. */
  corrects: number | null;
  /** O predecessor declarado não está no histórico retornado. */
  dangling: boolean;
  current: boolean;
}
export function historyEntries(
  history: readonly FeedbackEvent[],
): HistoryEntry[] {
  const position = new Map(
    history.map((event, index) => [event.event_sha256, index + 1]),
  );
  return history.map((event, index) => {
    const parent = event.supersedes ?? null;
    return {
      event,
      index: index + 1,
      corrects:
        parent !== null
          ? (position.get(parent) ?? null)
          : index > 0 && event.supersedes === undefined
            ? index // contrato antigo sem o campo: ordem de registro
            : null,
      dangling: parent !== null && !position.has(parent),
      current: index === history.length - 1,
    };
  });
}

export const describeEventProvenance = (provenance: string) =>
  provenance === "TEST_ONLY"
    ? {
        label: "Registro de teste (TEST_ONLY)",
        description:
          "Gerado em ambiente de teste; não representa participação humana real.",
      }
    : {
        label: "Feedback do operador",
        description:
          "Proveniência operacional HUMAN_FEEDBACK; não é certificação institucional nem adjudicação científica.",
      };

const dateFormat = new Intl.DateTimeFormat("pt-BR", {
  dateStyle: "medium",
  timeStyle: "short",
});
/** Data local legível; o instante original permanece disponível. */
export function formatInstant(iso: string): string {
  const date = new Date(iso);
  return Number.isNaN(date.getTime()) ? iso : dateFormat.format(date);
}

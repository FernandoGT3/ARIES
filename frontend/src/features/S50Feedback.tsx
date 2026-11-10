import { useEffect, useReducer, useRef, useState, type RefObject } from "react";
import {
  CircleCheck,
  KeyRound,
  LogOut,
  RefreshCw,
  ShieldAlert,
  TriangleAlert,
} from "lucide-react";
import { Panel } from "../components/ui";
import type { S50Document } from "../services/s50-contracts";
import {
  bindingKey,
  canResend,
  canonical,
  classifyPost,
  describeDecision,
  describeRejection,
  errorCode,
  feedbackContextSchema,
  formatInstant,
  hasIssues,
  initialReview,
  predecessor,
  requestBody,
  reviewReducer,
  ticketExpiry,
  validateDraft,
  type Attempt,
  type FeedbackContext,
  type Notice,
} from "../services/s50-feedback";
import { S50FeedbackForm } from "./S50FeedbackForm";
import { S50FeedbackHistory } from "./S50FeedbackHistory";

const newRequestId = () => crypto.randomUUID();

class ContextError extends Error {
  constructor(readonly notice: Notice) {
    super(notice.title);
  }
}
const unreachable: Notice = {
  tone: "error",
  title: "Serviço de feedback inacessível",
  message:
    "Não foi possível contatar o serviço local. Ele pode estar desligado ou o proxy de feedback não foi configurado.",
  code: null,
};
const changedView: Notice = {
  tone: "error",
  title: "Documento mudou",
  message:
    "Documento mudou desde que foi aberto. Reabra a consulta antes de revisar.",
  code: null,
};

function NoticeBox({
  notice,
  headingRef,
}: {
  notice: Notice;
  headingRef?: RefObject<HTMLHeadingElement | null>;
}) {
  const Icon =
    notice.tone === "positive"
      ? CircleCheck
      : notice.tone === "error"
        ? ShieldAlert
        : TriangleAlert;
  return (
    <div
      className={`feedback-notice tone-${notice.tone}`}
      role={notice.tone === "error" ? "alert" : "status"}
    >
      <Icon size={18} aria-hidden="true" />
      <div>
        <h4 ref={headingRef} tabIndex={-1}>
          {notice.title}
        </h4>
        <p>{notice.message}</p>
        {notice.code && (
          <p className="metadata">
            Código do serviço: <code>{notice.code}</code>
          </p>
        )}
      </div>
    </div>
  );
}

/** UX-04 — revisão consultiva S50-B: autenticação local, registro e histórico. */
export function S50Feedback({ value }: { value: S50Document }) {
  const [state, dispatch] = useReducer(reviewReducer, undefined, () =>
    initialReview(newRequestId()),
  );
  const [tokenInput, setTokenInput] = useState("");
  const [showIssues, setShowIssues] = useState(false);
  const [confirmSignOut, setConfirmSignOut] = useState(false);
  // Credencial só em memória (ref); nunca em estado renderizado ou storage.
  const token = useRef("");
  // Geração: respostas de uma sessão encerrada ou de outro documento são ignoradas.
  const generation = useRef(0);
  const reads = useRef<AbortController | null>(null);
  const inFlight = useRef(false);
  const formHeading = useRef<HTMLHeadingElement>(null);
  const statusHeading = useRef<HTMLHeadingElement>(null);
  const [focusTick, setFocusTick] = useState<{
    target: "form" | "status";
    n: number;
  }>({ target: "form", n: 0 });

  useEffect(
    () => () => {
      generation.current++;
      reads.current?.abort();
      token.current = "";
    },
    [],
  );
  useEffect(() => {
    if (focusTick.n === 0) return;
    (focusTick.target === "form"
      ? formHeading
      : statusHeading
    ).current?.focus();
  }, [focusTick]);
  const focus = (target: "form" | "status") =>
    setFocusTick((tick) => ({ target, n: tick.n + 1 }));

  function headers(extra?: Record<string, string>) {
    return {
      Authorization: `Bearer ${token.current}`,
      "X-ARIES-Feedback": "1",
      ...extra,
    };
  }
  /** GET do contexto; valida contrato e compara a vista com a exibida. */
  async function loadContext(): Promise<FeedbackContext> {
    reads.current?.abort();
    const controller = new AbortController();
    reads.current = controller;
    let response: Response;
    try {
      response = await fetch(
        `/feedback/context?source=${value.source_kind}&id=${value.query_identity}`,
        {
          method: "GET",
          credentials: "omit",
          cache: "no-store",
          headers: headers(),
          signal: controller.signal,
        },
      );
    } catch {
      throw new ContextError(unreachable);
    }
    const body: unknown = await response.json().catch(() => null);
    if (!response.ok) {
      const code = errorCode(body);
      throw new ContextError(code ? describeRejection(code) : unreachable);
    }
    const parsed = feedbackContextSchema.safeParse(body);
    if (!parsed.success)
      throw new ContextError({
        tone: "error",
        title: "Contexto inválido",
        message:
          "A resposta do serviço não corresponde ao contrato esperado; nada foi registrado.",
        code: null,
      });
    if (canonical(parsed.data.view) !== canonical(value))
      throw new ContextError(changedView);
    return parsed.data;
  }
  const noticeOf = (error: unknown) =>
    error instanceof ContextError ? error.notice : unreachable;

  async function authenticate() {
    if (!tokenInput) return;
    const g = generation.current;
    token.current = tokenInput;
    dispatch({ type: "AUTH_START" });
    try {
      const context = await loadContext();
      if (g !== generation.current) return;
      setTokenInput("");
      dispatch({ type: "AUTH_OK", context });
      focus("form");
    } catch (error) {
      if (g !== generation.current) return;
      token.current = "";
      dispatch({ type: "AUTH_FAIL", notice: noticeOf(error) });
    }
  }

  async function post(attempt: Attempt, context: FeedbackContext) {
    if (inFlight.current) return; // duplo clique antes da nova renderização
    inFlight.current = true;
    const g = generation.current;
    dispatch({ type: "SUBMIT_START", attempt });
    let response: { ok: boolean; status: number; body: unknown } | null;
    try {
      // POST nunca é abortado: cancelar não prova que o servidor não gravou.
      const raw = await fetch("/feedback/events", {
        method: "POST",
        credentials: "omit",
        cache: "no-store",
        headers: headers({ "Content-Type": "application/json" }),
        body: requestBody(context, attempt),
      });
      response = {
        ok: raw.ok,
        status: raw.status,
        body: await raw.json().catch(() => undefined),
      };
    } catch {
      response = null;
    } finally {
      inFlight.current = false;
    }
    if (g !== generation.current) return;
    const outcome = classifyPost(response, attempt, context.operator);
    dispatch({ type: "SUBMIT_DONE", outcome, requestId: newRequestId() });
    focus("status");
    if (outcome.kind === "confirmed") void refreshHistory();
  }

  async function refreshHistory() {
    const g = generation.current;
    try {
      const context = await loadContext();
      if (g === generation.current) dispatch({ type: "HISTORY_OK", context });
    } catch (error) {
      if (g !== generation.current) return;
      const notice = noticeOf(error);
      dispatch({
        type: "HISTORY_FAIL",
        notice: {
          ...notice,
          tone: "attention",
          title: "Histórico não atualizado",
          message: `${notice.title}: ${notice.message}`,
        },
      });
    }
  }

  async function verify() {
    const g = generation.current;
    dispatch({ type: "VERIFY_START" });
    try {
      const context = await loadContext();
      if (g !== generation.current) return;
      dispatch({ type: "VERIFY_DONE", context });
      focus("status");
    } catch (error) {
      if (g !== generation.current) return;
      const notice = noticeOf(error);
      dispatch({
        type: "VERIFY_FAIL",
        notice: {
          ...notice,
          tone: "attention",
          title: "Verificação não concluída",
          message: `${notice.title}: ${notice.message} O resultado da submissão continua desconhecido.`,
        },
      });
    }
  }

  function submit() {
    const context = state.context;
    if (!context) return;
    const allowed = value.document.evidence.map((e) => e.evidence_id);
    const issues = validateDraft(state.draft, context.decisions, allowed);
    setShowIssues(true);
    if (hasIssues(issues)) {
      focus("form");
      return;
    }
    setShowIssues(false);
    void post(
      {
        binding: bindingKey(context),
        requestId: state.nextRequestId,
        decision: state.draft.decision!,
        rationale: state.draft.rationale,
        evidenceIds: [...state.draft.evidence],
        supersedes: predecessor(context),
      },
      context,
    );
  }

  function signOut() {
    generation.current++;
    reads.current?.abort();
    token.current = "";
    setTokenInput("");
    setShowIssues(false);
    setConfirmSignOut(false);
    dispatch({ type: "SIGN_OUT", requestId: newRequestId() });
  }

  if (value.document.validity.content_redacted) return null;

  const context = state.context;
  const attempt = state.attempt;
  const expiry = context ? ticketExpiry(context) : null;
  const expired = expiry !== null && expiry * 1000 <= Date.now();
  const issues = context
    ? validateDraft(
        state.draft,
        context.decisions,
        value.document.evidence.map((e) => e.evidence_id),
      )
    : {};
  const pending =
    state.phase === "uncertain" ||
    state.phase === "verifying" ||
    state.phase === "submitting";

  return (
    <Panel
      title="Revisão consultiva · S50-B"
      description="Registre sua avaliação deste resultado. O feedback fica gravado localmente com autor e data do servidor."
      className="feedback-panel"
    >
      <ul className="feedback-limits" aria-label="Alcance do feedback">
        <li>Não é validação científica</li>
        <li>Não altera classificação nem prioridade A09</li>
        <li>Não autoriza alertas</li>
      </ul>

      {(state.phase === "signed_out" || state.phase === "authenticating") && (
        <form
          className="feedback-auth"
          onSubmit={(event) => {
            event.preventDefault();
            void authenticate();
          }}
        >
          <KeyRound size={20} aria-hidden="true" />
          <div className="field">
            <label htmlFor="s50-feedback-token">Token local do operador</label>
            <p id="s50-feedback-token-help" className="field-help">
              Credencial do ambiente local, fornecida pelo administrador. Fica
              só na memória desta página e é descartada ao encerrar ou trocar de
              documento. Não é login institucional.
            </p>
            <div className="auth-row">
              <input
                id="s50-feedback-token"
                type="password"
                autoComplete="off"
                spellCheck={false}
                aria-describedby="s50-feedback-token-help"
                value={tokenInput}
                disabled={state.phase === "authenticating"}
                onChange={(event) => setTokenInput(event.target.value)}
              />
              <button
                className="button primary"
                disabled={state.phase === "authenticating" || !tokenInput}
              >
                {state.phase === "authenticating"
                  ? "Autenticando…"
                  : "Autenticar para revisão"}
              </button>
            </div>
          </div>
        </form>
      )}

      {context && state.phase !== "signed_out" && (
        <div className="feedback-session">
          <p className="session-operator">
            <span>Operador autenticado: {context.operator}</span>
            {expiry !== null && (
              <small>
                {expired
                  ? "Ticket desta sessão expirado; atualize o contexto."
                  : `Ticket válido até ${formatInstant(new Date(expiry * 1000).toISOString())}.`}
              </small>
            )}
          </p>
          <div className="session-actions">
            {state.phase === "ready" && (
              <button
                type="button"
                className="button ghost"
                onClick={() => void refreshHistory()}
              >
                <RefreshCw size={15} aria-hidden="true" /> Atualizar contexto
              </button>
            )}
            {confirmSignOut ? (
              <span
                className="confirm-inline"
                role="group"
                aria-label="Confirmar encerramento"
              >
                <span>
                  Há uma submissão sem confirmação. Encerrar descarta esta tela
                  e o resultado continuará desconhecido aqui.
                </span>
                <button type="button" className="button" onClick={signOut}>
                  Encerrar mesmo assim
                </button>
                <button
                  type="button"
                  className="button ghost"
                  onClick={() => setConfirmSignOut(false)}
                >
                  Continuar revisando
                </button>
              </span>
            ) : (
              <button
                type="button"
                className="button ghost"
                disabled={state.phase === "submitting"}
                onClick={() =>
                  state.phase === "uncertain" || state.phase === "verifying"
                    ? setConfirmSignOut(true)
                    : signOut()
                }
              >
                <LogOut size={15} aria-hidden="true" /> Encerrar autenticação
              </button>
            )}
          </div>
        </div>
      )}

      {state.notice &&
        state.phase !== "uncertain" &&
        state.phase !== "verifying" && (
          <NoticeBox notice={state.notice} headingRef={statusHeading} />
        )}

      {context && state.phase !== "signed_out" && (
        <>
          <section className="feedback-history" aria-labelledby="s50-history-h">
            <h3 id="s50-history-h" className="feedback-step">
              Histórico deste resultado
            </h3>
            <S50FeedbackHistory
              history={context.history}
              evidence={value.document.evidence}
              highlight={state.confirmed?.event_sha256 ?? null}
            />
          </section>

          {state.phase === "confirmed" && state.confirmed && (
            <div className="feedback-outcome tone-positive" role="status">
              <CircleCheck size={20} aria-hidden="true" />
              <div>
                <h4 ref={statusHeading} tabIndex={-1}>
                  Registro confirmado
                </h4>
                <p>
                  {describeDecision(state.confirmed.decision).label} ·{" "}
                  <time dateTime={state.confirmed.created_at}>
                    {formatInstant(state.confirmed.created_at)}
                  </time>{" "}
                  · operador {state.confirmed.operator}.
                </p>
                {state.historyStale ? (
                  <p className="outcome-warning">
                    O registro foi confirmado pelo serviço, mas o histórico não
                    pôde ser atualizado agora. Não é preciso reenviar.
                  </p>
                ) : !state.historySynced ? (
                  <p className="metadata">Atualizando o histórico…</p>
                ) : (
                  <p className="metadata">
                    Histórico atualizado. Isto é um feedback consultivo do
                    operador, não uma validação científica.
                  </p>
                )}
                <div className="feedback-actions">
                  {state.historyStale && (
                    <button
                      type="button"
                      className="button"
                      onClick={() => void refreshHistory()}
                    >
                      <RefreshCw size={15} aria-hidden="true" /> Atualizar
                      histórico
                    </button>
                  )}
                  <button
                    type="button"
                    className="button ghost"
                    disabled={!state.historySynced}
                    onClick={() => {
                      dispatch({
                        type: "NEW_REVIEW",
                        requestId: newRequestId(),
                      });
                      focus("form");
                    }}
                  >
                    Registrar correção
                  </button>
                </div>
              </div>
            </div>
          )}

          {(state.phase === "uncertain" || state.phase === "verifying") &&
            attempt && (
              <div className="feedback-outcome tone-attention" role="status">
                <TriangleAlert size={20} aria-hidden="true" />
                <div>
                  <h4 ref={statusHeading} tabIndex={-1}>
                    {state.notice?.title ?? "Submissão sem confirmação"}
                  </h4>
                  <p>{state.notice?.message}</p>
                  {state.notice?.code && (
                    <p className="metadata">
                      Código do serviço: <code>{state.notice.code}</code>
                    </p>
                  )}
                  <dl className="attempt-summary">
                    <div>
                      <dt>Decisão</dt>
                      <dd>{describeDecision(attempt.decision).label}</dd>
                    </div>
                    <div>
                      <dt>Evidências</dt>
                      <dd>{attempt.evidenceIds.length}</dd>
                    </div>
                    <div className="fact-wide">
                      <dt>Justificativa (congelada)</dt>
                      <dd>{attempt.rationale}</dd>
                    </div>
                    <div className="fact-wide">
                      <dt>Identificador da requisição</dt>
                      <dd>
                        <code>{attempt.requestId}</code>
                      </dd>
                    </div>
                  </dl>
                  <p className="metadata">
                    Os campos ficam bloqueados para não criar uma requisição
                    diferente com o mesmo identificador. Nenhum reenvio é feito
                    automaticamente.
                  </p>
                  <div className="feedback-actions">
                    <button
                      type="button"
                      className={`button ${state.verifiedAbsent ? "" : "primary"}`}
                      disabled={state.phase === "verifying"}
                      onClick={() => void verify()}
                    >
                      <RefreshCw size={15} aria-hidden="true" />
                      {state.phase === "verifying"
                        ? "Verificando…"
                        : "Verificar no histórico"}
                    </button>
                    <button
                      type="button"
                      className={`button ${state.verifiedAbsent ? "primary" : ""}`}
                      disabled={
                        state.phase === "verifying" ||
                        expired ||
                        !canResend(state)
                      }
                      onClick={() => context && void post(attempt, context)}
                    >
                      Reenviar a mesma submissão
                    </button>
                  </div>
                  {expired && (
                    <p className="metadata">
                      O ticket expirou: verifique no histórico para obter um
                      ticket novo antes de reenviar a mesma submissão.
                    </p>
                  )}
                </div>
              </div>
            )}

          {state.phase === "submitting" && (
            <p className="feedback-progress" role="status">
              Enviando registro… aguarde a confirmação do serviço.
            </p>
          )}

          {(state.phase === "ready" || state.phase === "submitting") && (
            <S50FeedbackForm
              draft={state.draft}
              update={(draft) => dispatch({ type: "DRAFT", draft })}
              decisions={context.decisions}
              evidence={value.document.evidence}
              issues={issues}
              showIssues={showIssues}
              locked={pending}
              correcting={context.history.length > 0}
              submit={submit}
              headingRef={formHeading}
            />
          )}
        </>
      )}
    </Panel>
  );
}

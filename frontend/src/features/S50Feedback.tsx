import { useState } from "react";
import { z } from "zod";
import { Panel } from "../components/ui";
import { s50DocumentSchema, type S50Document } from "../services/s50-contracts";

const eventSchema = z.object({
  event_sha256: z.string().regex(/^[0-9a-f]{64}$/),
  operator: z.string(),
  created_at: z.string(),
  decision: z.string(),
  rationale: z.string(),
  provenance: z.enum(["TEST_ONLY", "HUMAN_FEEDBACK"]),
  alert_authorized: z.literal(false),
});
const contextSchema = z.object({
  operator: z.string(),
  ticket: z.record(z.string(), z.unknown()),
  signature: z.string(),
  history: z.array(eventSchema),
  decisions: z.array(z.string()),
  alert_authorized: z.literal(false),
  view: s50DocumentSchema,
});
type Context = z.infer<typeof contextSchema>;

function stable(value: unknown): string {
  if (Array.isArray(value)) return `[${value.map(stable).join(",")}]`;
  if (value && typeof value === "object")
    return `{${Object.entries(value)
      .sort(([a], [b]) => a.localeCompare(b))
      .map(([k, v]) => `${JSON.stringify(k)}:${stable(v)}`)
      .join(",")}}`;
  return JSON.stringify(value);
}

export function S50Feedback({ value }: { value: S50Document }) {
  const [token, setToken] = useState("");
  const [context, setContext] = useState<Context | null>(null);
  const [decision, setDecision] = useState("INCONCLUSIVE");
  const [rationale, setRationale] = useState("");
  const [evidence, setEvidence] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  // Kept after an uncertain response; a manual resubmission uses the same key.
  const [requestId, setRequestId] = useState(() => crypto.randomUUID());
  const [pending, setPending] = useState<string | null>(null);
  async function call(path: string, body?: string) {
    const response = await fetch(path, {
      method: body ? "POST" : "GET",
      credentials: "omit",
      cache: "no-store",
      headers: {
        Authorization: `Bearer ${token}`,
        "X-ARIES-Feedback": "1",
        ...(body ? { "Content-Type": "application/json" } : {}),
      },
      body,
    });
    if (!response.ok)
      throw new Error(
        "Feedback indisponível: autenticação, direitos ou versão inválidos. Reabra o documento.",
      );
    return response.json() as Promise<unknown>;
  }
  async function load() {
    const raw = await call(
      `/feedback/context?source=${value.source_kind}&id=${value.query_identity}`,
    );
    const fresh = contextSchema.parse(raw);
    if (stable(fresh.view) !== stable(value))
      throw new Error("Documento mudou. Reabra a consulta antes de revisar.");
    setContext(fresh);
  }
  async function authenticate() {
    setBusy(true);
    setError("");
    setContext(null);
    try {
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Falha de validação.");
    } finally {
      setBusy(false);
    }
  }
  async function submit() {
    if (!context) return;
    setBusy(true);
    setError("");
    const body =
      pending ??
      JSON.stringify({
        ticket: context.ticket,
        signature: context.signature,
        request_id: requestId,
        decision,
        rationale,
        evidence_ids: evidence,
        supersedes: context.history.at(-1)?.event_sha256 ?? null,
      });
    setPending(body);
    try {
      eventSchema.parse(await call("/feedback/events", body));
      setPending(null);
      setRequestId(crypto.randomUUID());
      setRationale("");
      await load();
    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Resposta não confirmada; não altere a decisão ao reenviar.",
      );
    } finally {
      setBusy(false);
    }
  }
  if (value.document.validity.content_redacted) return null;
  return (
    <Panel title="S50-B · Feedback humano">
      <p>
        Revisão consultiva separada do A09. Não confirma eventos, ciência ou
        alertas.
      </p>
      {!context ? (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void authenticate();
          }}
        >
          <label>
            Token local do operador{" "}
            <input
              type="password"
              autoComplete="off"
              value={token}
              onChange={(e) => setToken(e.target.value)}
            />
          </label>
          <button disabled={busy || !token}>Autenticar para revisão</button>
        </form>
      ) : (
        <>
          <p>Operador autenticado: {context.operator}</p>
          <button
            disabled={busy}
            onClick={() => {
              setContext(null);
              setToken("");
              setPending(null);
              setRequestId(crypto.randomUUID());
              setRationale("");
              setEvidence([]);
            }}
          >
            Encerrar autenticação
          </button>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void submit();
            }}
          >
            <label>
              Decisão{" "}
              <select
                value={decision}
                disabled={busy || !!pending}
                onChange={(e) => setDecision(e.target.value)}
              >
                {context.decisions.map((d) => (
                  <option key={d}>{d}</option>
                ))}
              </select>
            </label>
            <label>
              Justificativa (sem dados pessoais ou conteúdo protegido)
              <textarea
                required
                maxLength={2000}
                value={rationale}
                disabled={busy || !!pending}
                onChange={(e) => setRationale(e.target.value)}
              />
            </label>
            <fieldset disabled={busy || !!pending}>
              <legend>Evidências permitidas (opcional)</legend>
              {value.document.evidence.map((e) => (
                <label key={e.evidence_id}>
                  <input
                    type="checkbox"
                    checked={evidence.includes(e.evidence_id)}
                    onChange={(change) =>
                      setEvidence(
                        change.target.checked
                          ? [...evidence, e.evidence_id]
                          : evidence.filter((id) => id !== e.evidence_id),
                      )
                    }
                  />
                  {e.evidence_id}
                </label>
              ))}
            </fieldset>
            <button disabled={busy || !rationale.trim()}>
              {pending
                ? "Consultar/reenviar a mesma submissão"
                : context.history.length
                  ? "Registrar revisão corretiva"
                  : "Registrar feedback"}
            </button>
          </form>
          {context.history.length > 0 && (
            <p>
              HUMAN_FEEDBACK_RECORDED — histórico verificado; sem validação
              científica.
            </p>
          )}
          <ol>
            {context.history.map((e) => (
              <li key={e.event_sha256}>
                {e.operator} · {e.created_at} · {e.decision} · {e.provenance}
                <p>{e.rationale}</p>
                <code>{e.event_sha256}</code>
              </li>
            ))}
          </ol>
        </>
      )}
      {error && <p role="alert">{error}</p>}
    </Panel>
  );
}

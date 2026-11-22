import { useEffect, useRef, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Badge,
  ErrorState,
  LoadingState,
  Panel,
  StatusPill,
} from "../components/ui";
import { a09Api, s51Api, s51Binding } from "../services/api";
import type { A09Document } from "../services/a09-contracts";
import {
  categoryText,
  describeRouting,
  describeScore,
  indicationText,
  performedText,
  supportText,
} from "../services/a09-presentation";
import type { BriefingDocument } from "../services/briefing-contracts";
import type {
  S51AnyDocument,
  S51C1v3Document,
  S51Evidence,
} from "../services/s51-contracts";
import {
  c1v3ConditionNames,
  describeC1v3A06,
  describeC1v3A08,
  describeOutcome,
  detailOutcome,
} from "../services/s51-presentation";

/**
 * Análise ARIES de um documento E23 no Briefing (E3-A). Reabre, pelas rotas
 * S51 e A09 já existentes, os resultados selados de cada condição; os
 * direitos de exibição são revalidados pelo servidor a cada consulta. Nada é
 * recalculado, resumido ou classificado no navegador, e nenhum rótulo novo é
 * criado: estados ausentes, rejeitados ou inconclusivos aparecem como tais.
 */
type Bucket =
  "accepted" | "empty" | "rejected" | "incomplete" | "not_run" | "abstained";
const bucketText: Record<
  Bucket,
  { label: string; tone: "teal" | "neutral" | "error" | "warning" }
> = {
  accepted: { label: "Aceito", tone: "teal" },
  empty: { label: "Vazio", tone: "neutral" },
  rejected: { label: "Rejeitado", tone: "error" },
  incomplete: { label: "Incompleto", tone: "warning" },
  not_run: { label: "Não executado", tone: "neutral" },
  abstained: { label: "Abstenção", tone: "warning" },
};
const outcomeBucket: Record<string, Bucket> = {
  VALID: "accepted",
  VALID_EMPTY: "empty",
  REJECTED: "rejected",
  OPERATIONAL_ERROR: "incomplete",
  BLOCKED_BEFORE_SEND: "incomplete",
  ABSTAINED: "abstained",
  SKIPPED_NOT_FORWARDED: "not_run",
  SKIPPED_UPSTREAM_FAILURE: "not_run",
  SKIPPED: "not_run",
};
const qualifier = (value: string | undefined) =>
  value === "explicit"
    ? "registrada"
    : value === "not_detected"
      ? "não detectada"
      : (value ?? "não registrada");

/** Estado de uma consulta em dois passos (panorama para o vínculo, depois detalhe). */
type Query<T> = {
  data: T | undefined;
  error: Error | null;
  retry: () => void;
};

function merge<T>(
  overview: { error: Error | null; refetch: () => unknown },
  detail: { data: T | undefined; error: Error | null; refetch: () => unknown },
): Query<T> {
  return {
    data: detail.data,
    error: overview.error ?? detail.error,
    retry: () => void (overview.error ? overview.refetch() : detail.refetch()),
  };
}

function useS51(
  condition: "C0" | "C1-v2",
  id: string | undefined,
): Query<S51AnyDocument> {
  const overview = useQuery({
    queryKey: ["s51", condition, "overview"],
    queryFn: ({ signal }) => s51Api.overview(condition, signal),
    enabled: id !== undefined,
  });
  const binding = overview.data ? s51Binding(overview.data) : null;
  const detail = useQuery({
    queryKey: [
      "s51",
      condition,
      binding?.corpus_sha256,
      binding?.execution_sha256,
      "document",
      id,
    ],
    queryFn: ({ signal }) => s51Api.document(condition, id!, binding!, signal),
    enabled: id !== undefined && binding !== null,
  });
  return merge(overview, detail);
}

function useC1v3(id: string | undefined): Query<S51C1v3Document> {
  const overview = useQuery({
    queryKey: ["s51", "C1-v3", "overview"],
    queryFn: ({ signal }) => s51Api.c1v3Overview(signal),
    enabled: id !== undefined,
  });
  const binding = overview.data
    ? {
        corpus_sha256: overview.data.corpus_sha256,
        closure_sha256: overview.data.closure_sha256,
      }
    : null;
  const detail = useQuery({
    queryKey: ["s51", "C1-v3", binding?.closure_sha256, "document", id],
    queryFn: ({ signal }) => s51Api.c1v3Document(id!, binding!, signal),
    enabled: id !== undefined && binding !== null,
  });
  return merge(overview, detail);
}

function useA09(
  condition: "C0" | "C1-v2",
  id: string | undefined,
): Query<A09Document> {
  const overview = useQuery({
    queryKey: ["a09", "overview"],
    queryFn: ({ signal }) => a09Api.overview(signal),
    enabled: id !== undefined,
  });
  const binding = overview.data
    ? {
        manifest_sha256: overview.data.manifest_sha256,
        corpus_sha256: overview.data.corpus_sha256,
      }
    : null;
  const detail = useQuery({
    queryKey: ["a09", binding?.manifest_sha256, condition, "document", id],
    queryFn: ({ signal }) => a09Api.document(condition, id!, binding!, signal),
    enabled: id !== undefined && binding !== null,
  });
  return merge(overview, detail);
}

function Loaded<T>({
  query,
  enabled,
  missing,
  children,
}: {
  query: Query<T>;
  enabled: boolean;
  missing: string;
  children: (value: T) => ReactNode;
}) {
  if (!enabled) return <p className="metadata">{missing}</p>;
  if (query.error)
    return <ErrorState error={query.error} retry={query.retry} />;
  if (query.data !== undefined) return <>{children(query.data)}</>;
  return <LoadingState />;
}

export function BriefingAnalysis({
  document,
  close,
  openDocument,
}: {
  document: BriefingDocument;
  close: () => void;
  openDocument: (condition: "C0" | "C1-v2", trigger: string) => void;
}) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => heading.current?.focus(), []);
  const displayable = document.display_state === "DISPLAYABLE";
  // Documento não exibível: nenhuma consulta de conteúdo é feita.
  const id = (value: string | undefined) => (displayable ? value : undefined);
  const c0 = useS51("C0", id(document.conditions.C0?.query_identity));
  const c1 = useS51("C1-v2", id(document.conditions["C1-v2"]?.query_identity));
  const c3 = useC1v3(id(document.conditions["C1-v3"]?.query_identity));
  const a09c0 = useA09("C0", id(document.a09.C0?.record_id));
  const a09c1 = useA09("C1-v2", id(document.a09["C1-v2"]?.record_id));
  return (
    <section
      className="s50-detail briefing-analysis"
      aria-labelledby="briefing-analysis-title"
    >
      <div className="detail-hero">
        <div className="detail-hero-top">
          <div>
            <p className="eyebrow">ANÁLISE ARIES · DOCUMENTO E23</p>
            <h2 id="briefing-analysis-title" ref={heading} tabIndex={-1}>
              {document.title ?? "Documento não exibível agora"}
            </h2>
          </div>
          <button className="button ghost" onClick={close}>
            Fechar análise
          </button>
        </div>
        <p className="metadata">
          Resultados selados reabertos e revalidados agora. Validade estrutural
          não é correção científica; ausência de menção ou evento não comprova
          ausência no texto.
        </p>
        {displayable && document.conditions.C0 && (
          <button
            id="briefing-analysis-open-c0"
            className="text-button"
            onClick={() => openDocument("C0", "briefing-analysis-open-c0")}
          >
            Abrir o detalhe S51 completo (C0)
          </button>
        )}
      </div>
      {!displayable ? (
        <p className="notice redaction-notice">
          O direito de exibição deste documento não está ativo agora; menções,
          trechos e justificativas não são mostrados.
        </p>
      ) : (
        <>
          <Panel
            title="Extração (A06)"
            description="Menções e eventos candidatos com o trecho literal que os sustenta."
          >
            {(["C0", "C1-v2"] as const).map((name) => (
              <div key={name} className="briefing-analysis-condition">
                <h3>{name}</h3>
                <Loaded
                  query={name === "C0" ? c0 : c1}
                  enabled={document.conditions[name] !== undefined}
                  missing="Condição sem resultado para este documento."
                >
                  {(value) => <A06Block value={value} />}
                </Loaded>
              </div>
            ))}
            <div className="briefing-analysis-condition">
              <h3>C1-v3 (variantes)</h3>
              <Loaded
                query={c3}
                enabled={document.conditions["C1-v3"] !== undefined}
                missing="Documento fora das populações da C1-v3."
              >
                {(value) => <C1v3A06 value={value} />}
              </Loaded>
            </div>
          </Panel>
          <Panel
            title="Sumarização (A08)"
            description="Trechos literais por condição. Resposta rejeitada, vazia ou não executada nunca aparece como resumo."
          >
            {(["C0", "C1-v2"] as const).map((name) => (
              <div key={name} className="briefing-analysis-condition">
                <h3>{name}</h3>
                <Loaded
                  query={name === "C0" ? c0 : c1}
                  enabled={document.conditions[name] !== undefined}
                  missing="Condição sem resultado para este documento."
                >
                  {(value) => <A08Block value={value} />}
                </Loaded>
              </div>
            ))}
            <div className="briefing-analysis-condition">
              <h3>C1-v3 (variantes)</h3>
              <Loaded
                query={c3}
                enabled={document.conditions["C1-v3"] !== undefined}
                missing="Documento fora das populações da C1-v3."
              >
                {(value) => <C1v3A08 value={value} />}
              </Loaded>
            </div>
          </Panel>
          <Panel
            title="Priorização consultiva (A09)"
            description="Justificativa do encaminhamento. Não é estimativa calibrada de risco epidemiológico, alerta nem confirmação; indicação de revisão não comprova revisão humana realizada."
          >
            {(["C0", "C1-v2"] as const).map((name) => (
              <div key={name} className="briefing-analysis-condition">
                <h3>{name}</h3>
                <Loaded
                  query={name === "C0" ? a09c0 : a09c1}
                  enabled={document.a09[name] !== undefined}
                  missing="Sem avaliação A09 para esta condição."
                >
                  {(value) => <A09Block value={value} />}
                </Loaded>
              </div>
            ))}
          </Panel>
        </>
      )}
    </section>
  );
}

function evidenceMap(items: S51Evidence[]) {
  return new Map(items.map((item) => [item.evidence_id, item]));
}

function BucketBadge({ bucket }: { bucket: Bucket }) {
  return (
    <Badge tone={bucketText[bucket].tone}>{bucketText[bucket].label}</Badge>
  );
}

function A06Block({ value }: { value: S51AnyDocument }) {
  const doc = value.document;
  const stage = doc.stages.A06;
  const outcome = detailOutcome("A06", stage);
  const result = stage.result;
  const evidence = evidenceMap(doc.evidence);
  return (
    <>
      <div className="pill-row">
        <StatusPill value={describeOutcome(outcome)} compact />
        <BucketBadge bucket={outcomeBucket[outcome] ?? "incomplete"} />
      </div>
      {!result ? (
        <p className="metadata">{describeOutcome(outcome).description}</p>
      ) : (
        <>
          {result.mentions.length === 0 ? (
            <p className="metadata">
              Nenhuma menção registrada. Ausência não comprova inexistência no
              texto.
            </p>
          ) : (
            <ul className="plain-list briefing-mentions">
              {result.mentions.map((mention) => (
                <li key={mention.mention_id}>
                  <strong>
                    {categoryText[mention.category] ?? mention.category}
                  </strong>
                  {mention.normalized && (
                    <span className="metadata"> · {mention.normalized}</span>
                  )}{" "}
                  <q className="briefing-literal">
                    {evidence.get(mention.evidence_id)?.text ??
                      "trecho não disponível"}
                  </q>
                </li>
              ))}
            </ul>
          )}
          {result.events.length === 0 ? (
            <p className="metadata">Nenhum evento candidato registrado.</p>
          ) : (
            <ul className="plain-list briefing-events">
              {result.events.map((event) => (
                <li key={event.event_id}>
                  <strong>
                    {categoryText[event.event_type] ?? event.event_type}
                  </strong>
                  <span className="metadata">
                    {" "}
                    · negação {qualifier(event.negation)} · incerteza{" "}
                    {qualifier(event.uncertainty)} · candidato textual, não
                    confirmado
                  </span>{" "}
                  <q className="briefing-literal">
                    {evidence.get(event.evidence_id)?.text ??
                      "trecho não disponível"}
                  </q>
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </>
  );
}

function A08Block({ value }: { value: S51AnyDocument }) {
  const doc = value.document;
  const stage = doc.stages.A08;
  const outcome = detailOutcome("A08", stage);
  const spans = doc.evidence.filter((item) => item.kind === "summary_span");
  const accepted =
    outcomeBucket[outcome] === "accepted" && stage.result !== null;
  const bucket: Bucket = accepted
    ? spans.length > 0
      ? "accepted"
      : "empty"
    : (outcomeBucket[outcome] ?? "incomplete");
  return (
    <>
      <div className="pill-row">
        <StatusPill value={describeOutcome(outcome)} compact />
        <BucketBadge bucket={bucket} />
      </div>
      {bucket === "accepted" ? (
        <ul className="plain-list briefing-summary">
          {spans.map((span) => (
            <li key={span.evidence_id}>
              <q className="briefing-literal">{span.text}</q>
            </li>
          ))}
        </ul>
      ) : (
        <p className="metadata">
          {bucket === "empty"
            ? "Resposta aceita sem trecho de resumo."
            : describeOutcome(outcome).description}
        </p>
      )}
      {accepted && stage.result && stage.result.limitations.length > 0 && (
        <p className="metadata">
          Limitações registradas: {stage.result.limitations.join("; ")}
        </p>
      )}
    </>
  );
}

function variants(value: S51C1v3Document) {
  return Object.entries(value.document.conditions).filter(
    (entry): entry is [string, NonNullable<(typeof entry)[1]>] =>
      entry[1] !== undefined,
  );
}

function C1v3A06({ value }: { value: S51C1v3Document }) {
  const rows = variants(value).filter(([, cell]) => cell.a06_status);
  if (rows.length === 0)
    return (
      <p className="metadata">
        Sem extração A06 nas variantes deste documento.
      </p>
    );
  return (
    <ul className="plain-list">
      {rows.map(([name, cell]) => (
        <li key={name}>
          <strong>{c1v3ConditionNames[name] ?? name}</strong>{" "}
          <StatusPill
            value={describeC1v3A06(cell.a06_status, cell.upstream_kind)}
            compact
          />
          {cell.A06 && (
            <span className="metadata">
              {" "}
              · {cell.A06.mentions.length} menções, {cell.A06.events.length}{" "}
              eventos candidatos
            </span>
          )}
        </li>
      ))}
    </ul>
  );
}

function C1v3A08({ value }: { value: S51C1v3Document }) {
  const rows = variants(value);
  if (rows.length === 0)
    return (
      <p className="metadata">Sem sumarização nas variantes deste documento.</p>
    );
  return (
    <>
      <p className="metadata">
        Nenhuma variante foi selecionada no encerramento da C1-v3.
      </p>
      <ul className="plain-list">
        {rows.map(([name, cell]) => {
          const spans = cell.evidence.filter(
            (item) => item.kind === "summary_span",
          );
          const accepted =
            cell.a08_status === "ACCEPTED" &&
            cell.A08 !== null &&
            cell.content_verified &&
            spans.length > 0;
          return (
            <li key={name}>
              <strong>{c1v3ConditionNames[name] ?? name}</strong>{" "}
              <StatusPill
                value={describeC1v3A08(cell.a08_status, cell.summary_status)}
                compact
              />
              {accepted &&
                spans.map((span) => (
                  <q key={span.evidence_id} className="briefing-literal">
                    {span.text}
                  </q>
                ))}
            </li>
          );
        })}
      </ul>
    </>
  );
}

function A09Block({ value }: { value: A09Document }) {
  const { assessment } = value;
  return (
    <>
      <div className="pill-row">
        <StatusPill value={describeRouting(assessment.routing)} compact />
        <Badge>{indicationText[assessment.review.indication]}</Badge>
      </div>
      <p>{assessment.reason.description}</p>
      {assessment.reason.stage && (
        <p className="metadata">
          Etapa que fundamenta: {assessment.reason.stage}
        </p>
      )}
      {assessment.reason.criteria.length > 0 && (
        <ul className="plain-list">
          {assessment.reason.criteria.map((criterion) => (
            <li key={criterion.code} className="metadata">
              <code className="inline-code">{criterion.code}</code>{" "}
              {criterion.value}
            </li>
          ))}
        </ul>
      )}
      <p className="metadata">{supportText[assessment.support.status]}</p>
      <p className="metadata">{describeScore(assessment.score)}</p>
      <p className="metadata">{performedText[assessment.review.performed]}</p>
    </>
  );
}

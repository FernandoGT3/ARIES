import { useEffect, useRef } from "react";
import { ArrowLeft, EyeOff, Quote } from "lucide-react";
import { Panel, StatusPill } from "../components/ui";
import type { S50Document } from "../services/s50-contracts";
import {
  countOrUnknown,
  describeAgentStatus,
  describeCategory,
  describeClassification,
  describeError,
  describeEvidenceKind,
  describeProcessingStatus,
  describeProvenance,
  describeQualifier,
  describeRetrieval,
  describeScientificEvaluation,
  describeSpanField,
  formatCount,
  formatObserved,
  identityFields,
  listCount,
  stageNames,
} from "../services/s50-presentation";
import { A09Consultative } from "./A09Consultative";
import { S50Feedback } from "./S50Feedback";

type Doc = S50Document["document"];
type AgentName = keyof Doc["processing"]["agents"];
const agentOrder: { name: AgentName; agent: string; title: string }[] = [
  { name: "classification", agent: "A05", title: "Classificação" },
  { name: "extraction", agent: "A06", title: "Extração" },
  { name: "summarization", agent: "A08", title: "Sumarização" },
];

function text(value: unknown): string | null {
  return typeof value === "string" && value.length > 0 ? value : null;
}
function values(value: unknown): string[] {
  return Array.isArray(value)
    ? value.filter(
        (candidate): candidate is string => typeof candidate === "string",
      )
    : [];
}
function reducedMotion() {
  return window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
}

function StageOutcome({
  name,
  stage,
  redacted,
}: {
  name: AgentName;
  stage: Doc["processing"]["agents"][AgentName];
  redacted: boolean;
}) {
  const result = stage.result;
  if (result === null)
    return (
      <p className="stage-empty">
        {redacted
          ? "Resultado protegido: conteúdo redigido pelos direitos de exibição."
          : stage.status === "SUCCEEDED"
            ? "Resultado não retornado por esta projeção."
            : "Nenhum resultado para esta etapa."}
      </p>
    );
  if (name === "classification") {
    const value = describeClassification({
      decision: text(result.decision),
      label: text(result.label),
      status: stage.status,
    });
    return (
      <dl className="stage-facts">
        <div>
          <dt>Resultado</dt>
          <dd>
            <StatusPill value={value} />
          </dd>
        </div>
        {text(result.reason_code) && (
          <div>
            <dt>Código do motivo</dt>
            <dd>
              <code>{text(result.reason_code)}</code>
            </dd>
          </div>
        )}
      </dl>
    );
  }
  if (name === "extraction")
    return (
      <dl className="stage-facts">
        <div>
          <dt>Menções textuais</dt>
          <dd>
            {formatCount(listCount(result.mentions), "menção", "menções")}
          </dd>
        </div>
        <div>
          <dt>Eventos candidatos</dt>
          <dd>
            {formatCount(listCount(result.events), "evento", "eventos")}
            {listCount(result.events) ? " · não confirmados" : ""}
          </dd>
        </div>
      </dl>
    );
  return (
    <dl className="stage-facts">
      <div>
        <dt>Resumo</dt>
        <dd>{text(result.summary) ? "Disponível acima" : "Não retornado"}</dd>
      </div>
    </dl>
  );
}

function AnalysisPanel({ value }: { value: Doc }) {
  const summary = value.processing.agents.summarization.result;
  const summaryText = text(summary?.summary);
  const summaryLimits = values(summary?.limitations);
  return (
    <Panel
      title="Resultado da análise"
      description="O que cada agente produziu nesta execução persistida."
      className="analysis-panel"
    >
      {summaryText ? (
        <figure className="agent-summary">
          <figcaption>
            <Quote size={15} aria-hidden="true" /> Resumo produzido pelo agente
            A08
          </figcaption>
          <p className="summary-text">{summaryText}</p>
          <p className="metadata">
            Saída automática; não substitui a leitura do documento nem confirma
            os fatos descritos.
            {summaryLimits.length > 0 &&
              ` Limitações declaradas: ${summaryLimits.join(" · ")}.`}
          </p>
        </figure>
      ) : (
        <p className="agent-summary is-empty">
          Nenhum resumo disponível para este documento.
        </p>
      )}
      <ol className="stage-cards">
        {agentOrder.map(({ name, agent, title }) => {
          const stage = value.processing.agents[name];
          const status = describeAgentStatus(stage.status);
          const error = describeError(stage.error);
          return (
            <li key={name} className={`stage-card tone-${status.tone}`}>
              <header>
                <h3>{title}</h3>
                <span className="agent-tag">Agente {agent}</span>
              </header>
              <StatusPill value={status} />
              <p className="metadata">{status.description}</p>
              {error && (
                <p className="stage-error">
                  {error.label} <code>{error.code}</code>
                </p>
              )}
              <StageOutcome
                name={name}
                stage={stage}
                redacted={value.validity.content_redacted}
              />
            </li>
          );
        })}
      </ol>
    </Panel>
  );
}

function EvidencePanel({ value }: { value: Doc }) {
  return (
    <Panel
      title="Evidências permitidas"
      description="Trechos literais já liberados pela projeção de origem, com posição e qualificadores registrados."
    >
      {value.evidence.length === 0 ? (
        <p className="metadata">
          {value.validity.content_redacted
            ? "Evidências redigidas pelos direitos de exibição."
            : "Nenhuma evidência exibível para este documento."}
        </p>
      ) : (
        <ul className="evidence-stack">
          {value.evidence.map((entry) => {
            const negation = describeQualifier("negation", entry.negation);
            const uncertainty = describeQualifier(
              "uncertainty",
              entry.uncertainty,
            );
            const category = entry.category
              ? describeCategory(entry.category)
              : null;
            return (
              <li
                key={entry.evidence_id}
                id={`evidence-${entry.evidence_id}`}
                tabIndex={-1}
              >
                <p className="evidence-heading">
                  <span className="agent-tag">
                    {stageNames[entry.stage] ?? entry.stage}
                  </span>
                  <strong>{describeEvidenceKind(entry.kind)}</strong>
                  {category && <span className="metadata">{category}</span>}
                </p>
                {entry.text && <blockquote>{entry.text}</blockquote>}
                <p className="metadata evidence-meta">
                  {entry.span && (
                    <span>
                      Posição: {describeSpanField(entry.span.field)}, caracteres{" "}
                      {entry.span.start}–{entry.span.end}
                    </span>
                  )}
                  {negation && (
                    <span>
                      Negação: {negation.label} <code>{negation.code}</code>
                    </span>
                  )}
                  {uncertainty && (
                    <span>
                      Incerteza: {uncertainty.label}{" "}
                      <code>{uncertainty.code}</code>
                    </span>
                  )}
                </p>
              </li>
            );
          })}
        </ul>
      )}
    </Panel>
  );
}

function RagDetails({ value }: { value: Doc["rag"] }) {
  const retrieval = describeRetrieval(value.retrieval_status);
  return (
    <details className="disclosure">
      <summary>
        Recuperação contextual (RAG) ·{" "}
        {formatCount(value.hits.length, "referência", "referências")}
      </summary>
      <div className="disclosure-body">
        <p>
          <StatusPill value={retrieval} />{" "}
          <span className="metadata">
            Somente identificadores, hashes, ranks e scores; o texto dos trechos
            recuperados não é exposto. Score de similaridade não é confiança nem
            evidência de veracidade.
          </span>
        </p>
        {value.hits.length > 0 && (
          <ol className="code-list rag-hits">
            {value.hits.map((hit, index) => (
              <li key={`${hit.chunk_id ?? "chunk"}-${index}`}>
                <code>{hit.chunk_id ?? "identidade indisponível"}</code>
                {hit.rank !== undefined && ` · rank ${hit.rank}`}
                {hit.score !== undefined && ` · score ${hit.score}`}
              </li>
            ))}
          </ol>
        )}
        {Object.entries(value.agents).map(([agent, observation]) => (
          <dl className="detail-list rag-agent" key={agent}>
            <div>
              <dt>{stageNames[agent] ?? agent}</dt>
              <dd>
                {`incluídos ${countOrUnknown(observation.included)} · enviados ${countOrUnknown(observation.sent)} · citados ${countOrUnknown(observation.cited)}`}
              </dd>
            </div>
            <div>
              <dt>Consumo do contexto</dt>
              <dd>
                {formatObserved(
                  observation.retrieval_consumed,
                  "consumido",
                  "não consumido",
                )}{" "}
                · proveniência da citação:{" "}
                {observation.citation_provenance
                  ? describeProvenance(observation.citation_provenance).label
                  : "não informada"}
              </dd>
            </div>
          </dl>
        ))}
      </div>
    </details>
  );
}

function TechnicalDetails({ value }: { value: S50Document }) {
  const doc = value.document;
  const rows: [string, string | number | boolean | null | undefined][] = [
    ["query_identity", value.query_identity],
    ["batch_id", value.batch.batch_id],
    ["plan_sha256", value.batch.plan_sha256],
    ["source_schema", value.source_schema],
    [
      "presentation",
      `${value.presentation_version} · ${value.presentation_sha256}`,
    ],
    ["processing.status", doc.processing.status],
    ["processing.error", doc.processing.error],
    ["processing.route", doc.processing.route],
    ["processing.category", doc.processing.category],
    ["processing.decision", doc.processing.decision],
    ...agentOrder.flatMap(({ name }): [string, string | null | undefined][] => [
      [`${name}.status`, doc.processing.agents[name].status],
      [`${name}.error`, doc.processing.agents[name].error],
      [`${name}.result_sha256`, doc.processing.agents[name].result_sha256],
    ]),
    ["rag.retrieval_sha256", doc.rag.retrieval_sha256],
    ["validity.provenance", doc.validity.provenance],
    ["validity.real_generation_calls", doc.validity.real_generation_calls],
    ["validity.scientific_evaluation", doc.validity.scientific_evaluation],
    ["validity.content_redacted", doc.validity.content_redacted],
    ["validity.alert_authorized", doc.validity.alert_authorized],
    ["validity.contract_validated", doc.validity.contract_validated],
  ];
  return (
    <details className="disclosure">
      <summary>Diagnóstico técnico e códigos originais</summary>
      <dl className="code-list disclosure-body">
        {rows.map(([key, raw]) => (
          <div key={key}>
            <dt>{key}</dt>
            <dd>
              {raw === undefined ? (
                <span className="metadata">não retornado</span>
              ) : (
                <code>{String(raw)}</code>
              )}
            </dd>
          </div>
        ))}
      </dl>
    </details>
  );
}

/** Leitura de um documento S50: identidade, análise, situação e diagnóstico. */
export function S50DocumentView({
  value,
  close,
}: {
  value: S50Document;
  close: () => void;
}) {
  const doc = value.document;
  const heading = useRef<HTMLHeadingElement>(null);
  const section = useRef<HTMLElement>(null);
  useEffect(() => {
    // Foco no título do documento aberto, sem região live para todo o detalhe.
    section.current?.scrollIntoView?.({
      block: "start",
      behavior: reducedMotion() ? "auto" : "smooth",
    });
    heading.current?.focus({ preventScroll: true });
  }, [value.query_identity]);
  const documentId =
    text(doc.identity.document_id) ?? "Documento sem identificador";
  const version = text(doc.identity.document_version);
  const classifier = doc.processing.agents.classification;
  const classification = describeClassification({
    decision: text(classifier.result?.decision),
    label: text(classifier.result?.label),
    status: classifier.status,
  });
  const fields = identityFields(doc.identity);
  return (
    <section
      ref={section}
      className="s50-detail"
      aria-labelledby="s50-detail-title"
    >
      <header className="detail-hero">
        <div className="detail-hero-top">
          <button className="button ghost" onClick={close}>
            <ArrowLeft size={16} aria-hidden="true" /> Voltar à lista
          </button>
          <span className="eyebrow">DOCUMENTO ABERTO</span>
        </div>
        <h2 id="s50-detail-title" ref={heading} tabIndex={-1}>
          <span className="identifier">{documentId}</span>
        </h2>
        <p className="metadata">
          {version ? `Versão ${version}` : "Versão não informada"} · Lote{" "}
          <span className="identifier">{value.batch.batch_id}</span>
        </p>
        <div className="pill-row">
          <StatusPill value={classification} />
          <StatusPill value={describeProcessingStatus(doc.processing.status)} />
          <StatusPill value={describeProvenance(doc.validity.provenance)} />
          <StatusPill
            value={describeScientificEvaluation(
              doc.validity.scientific_evaluation,
            )}
          />
        </div>
        {fields.length > 0 ? (
          <dl className="identity-grid">
            {fields.map((field) => (
              <div key={field.key}>
                <dt>{field.label}</dt>
                <dd>{field.value}</dd>
              </div>
            ))}
          </dl>
        ) : (
          <p className="metadata">
            Fonte e datas não retornadas por esta projeção.
          </p>
        )}
        {doc.validity.content_redacted && (
          <p className="notice redaction-notice" role="note">
            <EyeOff size={16} aria-hidden="true" />
            <span>Conteúdo redigido pelos direitos de exibição.</span>
          </p>
        )}
      </header>
      <div className="detail-columns">
        <AnalysisPanel value={doc} />
        <div className="detail-aside">
          <A09Consultative
            value={doc.processing.a09}
            explanation={doc.processing.a09_explanation}
          />
          <Panel title="Leitura responsável">
            <ul className="plain-list">
              {doc.limitations.map((item) => (
                <li key={item}>{item}</li>
              ))}
              <li>
                Chamadas reais a modelo nesta origem:{" "}
                {doc.validity.real_generation_calls.toLocaleString("pt-BR")}.
              </li>
            </ul>
          </Panel>
        </div>
      </div>
      <EvidencePanel value={doc} />
      <div className="disclosure-group">
        <RagDetails value={doc.rag} />
        <TechnicalDetails value={value} />
      </div>
      <S50Feedback
        key={`${value.source_kind}:${value.query_identity}`}
        value={value}
      />
    </section>
  );
}

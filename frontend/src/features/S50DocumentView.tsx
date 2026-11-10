import { useEffect, useMemo, useRef, useState } from "react";
import { ArrowLeft, EyeOff, Quote } from "lucide-react";
import { Panel, StatusPill } from "../components/ui";
import type { S50Document } from "../services/s50-contracts";
import {
  describeAgentStatus,
  describeClassification,
  describeError,
  describeProcessingStatus,
  describeProvenance,
  describeScientificEvaluation,
  formatCount,
  identityFields,
  listCount,
} from "../services/s50-presentation";
import {
  a09EvidenceIds,
  buildInvestigation,
  resolveA09,
} from "../services/s50-investigation";
import { A09Consultative } from "./A09Consultative";
import { S50EvidenceExplorer, type Origin } from "./S50EvidenceExplorer";
import { S50Findings, type Reveal } from "./S50Findings";
import { S50RagSection } from "./S50RagExplorer";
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
        <a className="text-link stage-jump-link" href="#s50-findings">
          Explorar achados
        </a>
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

const sections = [
  ["s50-sec-identity", "Documento"],
  ["s50-sec-analysis", "Análise e A09"],
  ["s50-findings", "Achados"],
  ["s50-sec-evidence", "Evidências"],
  ["s50-sec-rag", "Contexto RAG"],
  ["s50-sec-technical", "Diagnóstico"],
  ["s50-sec-review", "Revisão"],
] as const;

/**
 * UX-05 — índice das seções realmente presentes. Âncoras reais; ao seguir um
 * link, o foco vai ao título da seção (sem rastrear rolagem).
 */
function SectionIndex({ redacted }: { redacted: boolean }) {
  return (
    <nav className="section-index" aria-label="Seções deste documento">
      <ol>
        {sections
          .filter(([id]) => !(redacted && id === "s50-sec-review"))
          .map(([id, label]) => (
            <li key={id}>
              <a
                href={`#${id}`}
                onClick={(event) => {
                  const target = document.getElementById(id);
                  if (!target) return;
                  event.preventDefault();
                  target.scrollIntoView?.({
                    block: "start",
                    behavior: reducedMotion() ? "auto" : "smooth",
                  });
                  // Sem título, o diagnóstico recebe o foco no próprio
                  // <summary>, já focável e nomeado; não sai da ordem de Tab.
                  const heading =
                    target.querySelector<HTMLElement>("h2, h3") ??
                    target.querySelector<HTMLElement>("summary") ??
                    target;
                  if (
                    heading.tagName !== "SUMMARY" &&
                    !heading.hasAttribute("tabindex")
                  )
                    heading.setAttribute("tabindex", "-1");
                  heading.focus({ preventScroll: true });
                }}
              >
                {label}
              </a>
            </li>
          ))}
      </ol>
    </nav>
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
  const investigation = useMemo(() => buildInvestigation(doc), [doc]);
  const support = useMemo(
    () => resolveA09(doc.processing.a09_explanation, investigation),
    [doc.processing.a09_explanation, investigation],
  );
  const a09Ids = useMemo(() => a09EvidenceIds(support), [support]);
  const findingIndex = useMemo(
    () =>
      new Map(
        [
          ...investigation.mentions.findings,
          ...investigation.events.findings,
        ].map((finding) => [finding.key, finding]),
      ),
    [investigation],
  );
  const [selected, setSelected] = useState<string | null>(
    () => investigation.evidence[0]?.evidence_id ?? null,
  );
  const [origin, setOrigin] = useState<Origin | null>(null);
  const [focusTick, setFocusTick] = useState(0);
  const inspectorHeading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    if (focusTick === 0) return;
    // Foco e rolagem somente após navegação explícita até o inspetor.
    inspectorHeading.current?.closest(".inspector-region")?.scrollIntoView?.({
      block: "nearest",
      behavior: reducedMotion() ? "auto" : "smooth",
    });
    inspectorHeading.current?.focus({ preventScroll: true });
  }, [focusTick]);
  function inspect(evidenceId: string, from: Origin | null) {
    setSelected(evidenceId);
    setOrigin(from);
    setFocusTick((tick) => tick + 1);
  }
  function selectFromList(evidenceId: string) {
    setSelected(evidenceId);
    setOrigin(null);
    // Em layout empilhado, o inspetor fica abaixo da lista: leva o leitor até ele.
    if (window.matchMedia?.("(max-width: 68.75em)").matches)
      setFocusTick((tick) => tick + 1);
  }
  const [reveal, setReveal] = useState<Reveal | null>(null);
  function returnToOrigin() {
    if (!origin) return;
    // O acionador pode ter sido ocultado por filtro ou limite: revelar antes.
    if (origin.findingKey)
      setReveal((current) => ({
        key: origin.findingKey!,
        target: "action",
        tick: (current?.tick ?? 0) + 1,
      }));
    else document.getElementById(origin.triggerId)?.focus();
    setOrigin(null);
  }
  function goToFinding(key: string) {
    setReveal((current) => ({
      key,
      target: "card",
      tick: (current?.tick ?? 0) + 1,
    }));
  }
  return (
    <section
      ref={section}
      className="s50-detail"
      aria-labelledby="s50-detail-title"
    >
      <header className="detail-hero anchor-target" id="s50-sec-identity">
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
      <SectionIndex redacted={doc.validity.content_redacted} />
      <div className="detail-columns anchor-target" id="s50-sec-analysis">
        <AnalysisPanel value={doc} />
        <div className="detail-aside">
          <A09Consultative
            value={doc.processing.a09}
            explanation={doc.processing.a09_explanation}
            support={support}
            inspect={(evidenceId, triggerId) =>
              inspect(evidenceId, {
                triggerId,
                label: "Voltar à explicação A09",
              })
            }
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
      <div id="s50-findings" className="anchor-target">
        <S50Findings
          investigation={investigation}
          inspect={inspect}
          inspected={selected}
          reveal={reveal}
          stageLabel={describeAgentStatus(
            doc.processing.agents.extraction.status,
          ).label.toLowerCase()}
        />
      </div>
      <div id="s50-sec-evidence" className="anchor-target">
        <S50EvidenceExplorer
          investigation={investigation}
          findings={findingIndex}
          a09Ids={a09Ids}
          selected={selected}
          select={selectFromList}
          origin={origin}
          returnToOrigin={returnToOrigin}
          goToFinding={goToFinding}
          headingRef={inspectorHeading}
        />
      </div>
      <div id="s50-sec-rag" className="anchor-target">
        <S50RagSection document={doc} />
      </div>
      <div className="disclosure-group anchor-target" id="s50-sec-technical">
        <TechnicalDetails value={value} />
      </div>
      {!doc.validity.content_redacted && (
        <div id="s50-sec-review" className="anchor-target">
          <S50Feedback
            key={`${value.source_kind}:${value.query_identity}`}
            value={value}
          />
        </div>
      )}
    </section>
  );
}

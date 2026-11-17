import { useEffect, useMemo, useRef, useState } from "react";
import {
  ArrowLeft,
  ArrowUpRight,
  EyeOff,
  Quote,
  ShieldCheck,
} from "lucide-react";
import { Panel, StatusPill } from "../components/ui";
import { safeUrl } from "../services/contracts";
import {
  codePointSlice,
  type S51AnyDocument,
  type S51Evidence,
  type S51Operations,
  type S51StageName,
} from "../services/s51-contracts";
import {
  describeCategory,
  describeClassification,
  describeQualifier,
  describeSpanField,
} from "../services/s50-presentation";
import {
  categoryNames,
  conditionInfo,
  describeDisplayReason,
  describeOutcome,
  describeStageReason,
  detailOutcome,
  formatDuration,
} from "../services/s51-presentation";

type Doc = S51AnyDocument["document"];
type Stage = Doc["stages"][S51StageName];
const stageTitles: Record<S51StageName, string> = {
  A05: "A05 · Classificação",
  A06: "A06 · Extração",
  A08: "A08 · Sumarização extrativa",
};
const kindNames: Record<S51Evidence["kind"], string> = {
  classification_span: "Trecho usado pela classificação",
  mention: "Menção lexical",
  event_candidate: "Evento candidato (não confirmado)",
  summary_span: "Trecho literal do resumo",
};
function reducedMotion() {
  return window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
}

/** Texto preparado exibível com destaque do intervalo selecionado. */
export function PreparedText({
  content,
  evidence,
  regionRef,
}: {
  content: NonNullable<Doc["content"]>;
  evidence: S51Evidence | null;
  regionRef: React.RefObject<HTMLDivElement | null>;
}) {
  const render = (field: "normalized_title" | "prepared_text") => {
    const value = content[field];
    if (value === undefined) return null;
    if (!evidence || evidence.span.field !== field) return value;
    const { start, end } = evidence.span;
    return (
      <>
        {codePointSlice(value, 0, start)}
        <mark>{codePointSlice(value, start, end)}</mark>
        {codePointSlice(value, end, Number.MAX_SAFE_INTEGER)}
      </>
    );
  };
  return (
    <div
      className="s51-text"
      ref={regionRef}
      tabIndex={-1}
      role="region"
      aria-label="Texto preparado do documento"
    >
      {content.normalized_title !== undefined && (
        <p className="s51-text-title">{render("normalized_title")}</p>
      )}
      {content.prepared_text !== undefined ? (
        <p className="s51-text-body">{render("prepared_text")}</p>
      ) : (
        <p className="metadata">Texto preparado não exibível.</p>
      )}
      <p className="metadata" aria-live="polite">
        {evidence
          ? `Destaque: ${kindNames[evidence.kind]} · ${describeSpanField(evidence.span.field)} [${evidence.span.start}, ${evidence.span.end})`
          : "Selecione uma evidência para destacá-la no texto."}
      </p>
    </div>
  );
}

/** Indicadores da tentativa (C1-v2): envio, tokens e tempo; nunca payload. */
function Operations({ value }: { value: S51Operations }) {
  if (!value.attempted)
    return (
      <p className="metadata">Nenhuma tentativa registrada nesta etapa.</p>
    );
  return (
    <dl className="s51-operation-facts">
      <div>
        <dt>Resposta do modelo</dt>
        <dd>{value.model_response ? "Recebida" : "Não houve (sem envio)"}</dd>
      </div>
      <div>
        <dt>Tokens de entrada</dt>
        <dd>{value.prompt_tokens?.toLocaleString("pt-BR") ?? "—"}</dd>
      </div>
      <div>
        <dt>Tokens de saída</dt>
        <dd>
          {value.usage_recorded
            ? (value.completion_tokens?.toLocaleString("pt-BR") ?? "—")
            : "Não registrados"}
        </dd>
      </div>
      <div>
        <dt>Inferência</dt>
        <dd>
          {value.inference_seconds === null
            ? "—"
            : formatDuration(value.inference_seconds)}
        </dd>
      </div>
    </dl>
  );
}

function StageHeader({ name, stage }: { name: S51StageName; stage: Stage }) {
  const reason = describeStageReason(stage.reason);
  const outcome = describeOutcome(detailOutcome(name, stage));
  return (
    <>
      <div className="pill-row">
        <StatusPill value={outcome} />
        <code className="inline-code">{stage.status}</code>
      </div>
      <p className="metadata">{outcome.description}</p>
      {reason && (
        <p className="metadata">
          {reason} <code className="inline-code">{stage.reason}</code>
        </p>
      )}
      {"operations" in stage && <Operations value={stage.operations} />}
      {stage.result === null && !reason && outcome.code === "VALID" && (
        <p className="stage-empty">
          Nenhum resultado exibível para {stageTitles[name]}.
        </p>
      )}
    </>
  );
}

export function EvidenceButton({
  id,
  inspect,
  label = "Ver no texto",
}: {
  id: string;
  inspect: (id: string) => void;
  label?: string;
}) {
  return (
    <button
      className="text-button"
      onClick={() => inspect(id)}
      id={`s51-trigger-${id}`}
    >
      {label}
    </button>
  );
}

export function S51DocumentView({
  value,
  close,
  initialEvidence = null,
}: {
  value: S51AnyDocument;
  close: () => void;
  /** Evidência a selecionar ao abrir (identidade de apresentação S51). */
  initialEvidence?: string | null;
}) {
  const doc = value.document;
  const heading = useRef<HTMLHeadingElement>(null);
  const section = useRef<HTMLElement>(null);
  const textRegion = useRef<HTMLDivElement>(null);
  useEffect(() => {
    section.current?.scrollIntoView?.({
      block: "start",
      behavior: reducedMotion() ? "auto" : "smooth",
    });
    heading.current?.focus({ preventScroll: true });
  }, [value.query_identity]);
  const evidence = useMemo(
    () => new Map(doc.evidence.map((item) => [item.evidence_id, item])),
    [doc.evidence],
  );
  const [selected, setSelected] = useState<string | null>(null);
  const [tick, setTick] = useState(0);
  useEffect(() => {
    if (tick === 0) return;
    textRegion.current?.scrollIntoView?.({
      block: "nearest",
      behavior: reducedMotion() ? "auto" : "smooth",
    });
    textRegion.current?.focus({ preventScroll: true });
  }, [tick]);
  function inspect(id: string) {
    setSelected(id);
    setTick((current) => current + 1);
  }
  useEffect(() => {
    // Aberto a partir da fila A09: seleciona o trecho somente se esta resposta
    // S51, já sujeita aos direitos correntes, contém a mesma evidência.
    if (initialEvidence && evidence.has(initialEvidence)) {
      setSelected(initialEvidence);
      setTick((current) => current + 1);
    }
  }, [value.query_identity, initialEvidence, evidence]);
  const redacted = doc.display.state === "REDACTED";
  const { identity, display, stages } = doc;
  const originalUrl = redacted ? null : safeUrl(identity.original_url ?? null);
  const a05 = stages.A05.result;
  const a06 = stages.A06.result;
  const a08 = stages.A08.result;
  const classification = describeClassification({
    status: stages.A05.status,
    decision: a05?.decision ?? null,
    label: a05?.label ?? null,
  });
  const mentionsById = new Map(
    (a06?.mentions ?? []).map((mention) => [mention.mention_id, mention]),
  );
  const title = doc.content?.normalized_title ?? identity.candidate_id;
  const selectedEvidence = selected ? (evidence.get(selected) ?? null) : null;
  return (
    <section
      ref={section}
      className="s50-detail s51-detail"
      aria-labelledby="s51-detail-title"
    >
      <header className="detail-hero">
        <div className="detail-hero-top">
          <button className="button ghost" onClick={close}>
            <ArrowLeft size={16} aria-hidden="true" /> Voltar à lista
          </button>
          <span className="eyebrow">
            DOCUMENTO ABERTO · CONDIÇÃO {value.condition}
          </span>
        </div>
        <h2 id="s51-detail-title" ref={heading} tabIndex={-1}>
          {title}
        </h2>
        <p className="metadata">
          <span className="identifier">{identity.candidate_id}</span> ·{" "}
          {categoryNames[identity.category]} · posição {identity.rank} na
          execução
        </p>
        <div className="pill-row">
          {!redacted && <StatusPill value={classification} />}
          <StatusPill
            value={{
              label: redacted
                ? "Conteúdo redigido"
                : "Exibição interna autorizada",
              tone: redacted ? "attention" : "positive",
              code: display.state,
            }}
          />
          <StatusPill
            value={{
              label: "Avaliação científica não realizada",
              tone: "attention",
              code: doc.validity.scientific_evaluation,
            }}
          />
        </div>
        <dl className="identity-grid">
          {(
            [
              ["Fonte", identity.source_name ?? identity.source_id],
              ["Publicação (como na fonte)", identity.published_at_raw],
              ["Coleta", identity.collected_at],
              ["Idioma", identity.language],
              ["Escopo textual", identity.content_scope],
              ["Documento", identity.document_id],
            ] as const
          )
            .filter(([, field]) => typeof field === "string" && field)
            .map(([label, field]) => (
              <div key={label}>
                <dt>{label}</dt>
                <dd>{field}</dd>
              </div>
            ))}
          {originalUrl && (
            <div>
              <dt>Fonte original</dt>
              <dd>
                <a
                  className="text-link"
                  href={originalUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  Abrir publicação original{" "}
                  <ArrowUpRight size={15} aria-hidden="true" />
                  <span className="sr-only"> (abre em nova aba)</span>
                </a>
              </dd>
            </div>
          )}
        </dl>
        {redacted && (
          <p className="notice redaction-notice" role="note">
            <EyeOff size={16} aria-hidden="true" />
            <span>
              Conteúdo e resultados derivados redigidos.{" "}
              {describeDisplayReason(display.reason)}
            </span>
          </p>
        )}
      </header>

      {!redacted && (
        <Panel
          title="Direitos e atribuição"
          description="Exibição interna para revisão acadêmica local e privada. Redistribuição não autorizada."
          className="s51-rights"
        >
          <dl className="provenance">
            <dt>Atribuição</dt>
            <dd>{display.attribution ?? "Não registrada"}</dd>
            <dt>Licença ou termos</dt>
            <dd>
              {display.license_id ?? "Termos específicos da fonte"}
              {display.terms_reference && (
                <>
                  {" "}
                  ·{" "}
                  <code className="inline-code">{display.terms_reference}</code>
                </>
              )}
            </dd>
            <dt>Campos exibíveis</dt>
            <dd>{display.fields.map(describeSpanField).join(", ")}</dd>
            <dt>Válido até</dt>
            <dd>{display.valid_until}</dd>
            <dt>Finalidade</dt>
            <dd>
              <code className="inline-code">{display.purpose}</code>
            </dd>
          </dl>
        </Panel>
      )}

      {!redacted && doc.content && (
        <div className="detail-columns">
          <Panel
            title="Texto preparado"
            description={`Campo congelado no corpus E23, exatamente como consumido pela condição ${value.condition}.`}
          >
            <PreparedText
              content={doc.content}
              evidence={selectedEvidence}
              regionRef={textRegion}
            />
          </Panel>
          <div className="detail-aside">
            <Panel title={stageTitles.A05}>
              <StageHeader name="A05" stage={stages.A05} />
              {a05 && (
                <dl className="stage-facts">
                  <div>
                    <dt>Resultado</dt>
                    <dd>
                      <StatusPill value={classification} />
                    </dd>
                  </div>
                  <div>
                    <dt>Código do motivo</dt>
                    <dd>
                      <code>{a05.reason_code}</code>
                    </dd>
                  </div>
                  <div>
                    <dt>Trechos de suporte</dt>
                    <dd>
                      {a05.evidence_ids.length === 0
                        ? "Nenhum trecho registrado"
                        : a05.evidence_ids.map((id, index) => (
                            <EvidenceButton
                              key={id}
                              id={id}
                              inspect={inspect}
                              label={`Ver trecho ${index + 1}`}
                            />
                          ))}
                    </dd>
                  </div>
                </dl>
              )}
            </Panel>
            <Panel title={stageTitles.A08}>
              <StageHeader name="A08" stage={stages.A08} />
              {a08 && (
                <>
                  <figure className="agent-summary">
                    <figcaption>
                      <Quote size={15} aria-hidden="true" /> Resumo extrativo
                      (concatenação de trechos literais)
                    </figcaption>
                    <p className="summary-text">{a08.summary}</p>
                  </figure>
                  <ol className="plain-list">
                    {a08.evidence_ids.map((id, index) => (
                      <li key={id}>
                        Trecho {index + 1}{" "}
                        <EvidenceButton id={id} inspect={inspect} />
                      </li>
                    ))}
                  </ol>
                  <p className="metadata">
                    Menções referenciadas pelo resumo (vínculo persistido):{" "}
                    {a08.lexical_mention_ids.length === 0
                      ? "nenhuma"
                      : a08.lexical_mention_ids.length}
                  </p>
                  {a08.limitations.length > 0 && (
                    <ul className="plain-list">
                      {a08.limitations.map((item) => (
                        <li key={item}>
                          <code className="inline-code">{item}</code>
                        </li>
                      ))}
                    </ul>
                  )}
                </>
              )}
            </Panel>
          </div>
        </div>
      )}

      <Panel
        title={stageTitles.A06}
        description="Menções lexicais e eventos candidatos com seus intervalos literais."
      >
        <StageHeader name="A06" stage={stages.A06} />
        {a06 && (
          <>
            {a06.mentions.length === 0 ? (
              <p className="stage-empty">Nenhuma menção extraída.</p>
            ) : (
              <div
                className="table-scroll"
                role="region"
                aria-label="Menções extraídas"
                tabIndex={0}
              >
                <table className="data-table s50-table s51-mentions">
                  <caption className="sr-only">
                    Menções lexicais extraídas por A06
                  </caption>
                  <thead>
                    <tr>
                      <th scope="col">Trecho</th>
                      <th scope="col">Categoria</th>
                      <th scope="col">Regra</th>
                      <th scope="col">
                        <span className="sr-only">Ação</span>
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {a06.mentions.map((mention) => {
                      const item = evidence.get(mention.evidence_id);
                      const cited = a08?.lexical_mention_ids.includes(
                        mention.mention_id,
                      );
                      return (
                        <tr
                          key={mention.mention_id}
                          className={
                            selected === mention.evidence_id
                              ? "is-selected"
                              : undefined
                          }
                        >
                          <td data-label="Trecho">
                            <strong>{item?.text ?? "Texto protegido"}</strong>
                            {cited && (
                              <small>Referenciada pelo resumo A08</small>
                            )}
                          </td>
                          <td data-label="Categoria">
                            {describeCategory(mention.category) ??
                              mention.category}{" "}
                            <code className="inline-code">
                              {mention.category}
                            </code>
                          </td>
                          <td data-label="Regra">
                            <code className="inline-code">
                              {mention.rule_id}
                            </code>
                          </td>
                          <td data-label="Ação" className="action-cell">
                            <EvidenceButton
                              id={mention.evidence_id}
                              inspect={inspect}
                            />
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
            {a06.events.length === 0 ? (
              <p className="metadata">
                Nenhum evento candidato extraído. A ausência de eventos não
                comprova ausência epidemiológica.
              </p>
            ) : (
              <ul className="plain-list">
                {a06.events.map((event) => (
                  <li key={event.event_id}>
                    <strong>{event.event_type}</strong> · candidato textual não
                    confirmado ·{" "}
                    {describeQualifier("negation", event.negation)?.label} ·{" "}
                    {describeQualifier("uncertainty", event.uncertainty)?.label}{" "}
                    · menções:{" "}
                    {event.mention_ids
                      .map((id) => mentionsById.get(id)?.category ?? id)
                      .join(", ")}{" "}
                    <EvidenceButton id={event.evidence_id} inspect={inspect} />
                  </li>
                ))}
              </ul>
            )}
          </>
        )}
      </Panel>

      <Panel title="Proveniência e limitações" className="s51-limitations">
        <p className="inline-icon">
          <ShieldCheck size={16} aria-hidden="true" /> Resultado reaberto e
          validado pelo contrato canônico de{" "}
          {conditionInfo[value.condition].name} a cada consulta; nenhuma etapa
          foi executada pela interface.
        </p>
        <ul className="plain-list">
          {doc.limitations.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      </Panel>

      <details className="technical-details">
        <summary>Diagnóstico técnico</summary>
        <dl className="code-list">
          {(
            [
              ["query_identity", value.query_identity],
              ["document_version", identity.document_version],
              ["prepared_id", identity.prepared_id],
              ["prepared_sha256", identity.prepared_sha256],
              ["content_sha256", identity.content_sha256],
              ["corpus_sha256", value.corpus_sha256],
              value.condition === "C0"
                ? (["plan_sha256", value.plan_sha256] as const)
                : (["manifest_sha256", value.manifest_sha256] as const),
              ...(["A05", "A06", "A08"] as const).flatMap((name) => {
                const result = stages[name].result;
                return result
                  ? [[`${name}.result_sha256`, result.result_sha256] as const]
                  : [];
              }),
              ...(a05
                ? [
                    [
                      "A05.method",
                      `${a05.classifier_id} · ${a05.classifier_version} · ${a05.configuration_version}`,
                    ] as const,
                  ]
                : []),
              ...(a06
                ? [["A06.method", `${a06.method} · ${a06.version}`] as const]
                : []),
              ...(a08
                ? [["A08.method", `${a08.method} · ${a08.version}`] as const]
                : []),
            ] as const
          ).map(([name, code]) => (
            <div key={name}>
              <dt>{name}</dt>
              <dd>
                <code>{code}</code>
              </dd>
            </div>
          ))}
        </dl>
        <p className="metadata">
          Identidades de evidência são identidades de apresentação para seleção
          na interface; não comprovam relação científica.
        </p>
      </details>
    </section>
  );
}

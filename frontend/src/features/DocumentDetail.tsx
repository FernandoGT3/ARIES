import { useEffect, useRef, useState } from "react";
import { Link, useLocation, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, ArrowUpRight, Quote } from "lucide-react";
import { kindNames, useSource } from "../app/context";
import {
  a09Labels,
  describeCategory,
  describeEventType,
  describeQualifier,
} from "../services/s50-presentation";
import { api } from "../services/api";
import { EvidenceView } from "../components/EvidenceView";
import { StageDetails } from "../components/StageDetails";
import {
  checkEvidence,
  references,
  type EvidenceReference,
} from "../services/exploration";
import {
  safeUrl,
  stageNames,
  type DocumentResponse,
  type EvidenceStage,
} from "../services/contracts";
import {
  Badge,
  ErrorState,
  LoadingState,
  PageHeader,
  Panel,
  labelText,
  stageText,
  StateValue,
} from "../components/ui";

function Evidence({
  identity,
  stage,
  index,
  onBlocked,
  reference,
}: {
  identity: string;
  stage: EvidenceStage;
  index: number;
  onBlocked: (error: Error) => void;
  reference: EvidenceReference;
}) {
  const { kind } = useSource();
  const query = useQuery({
    queryKey: [kind, "evidence", identity, stage, index],
    queryFn: async ({ signal }) =>
      checkEvidence(
        reference,
        await api.evidence(kind, identity, stage, index, signal),
      ),
  });
  useEffect(() => {
    if (query.isError) onBlocked(query.error);
  }, [query.isError, query.error, onBlocked]);
  if (query.isError)
    return (
      <ErrorState error={query.error} retry={() => void query.refetch()} />
    );
  if (query.isFetching || !query.data) return <LoadingState />;
  return <EvidenceView data={query.data} />;
}
function Analysis({
  data,
  retry,
}: {
  data: DocumentResponse;
  retry: () => void;
}) {
  const [blocked, setBlocked] = useState<Error | null>(null);
  const [selection, setSelection] = useState<{
    stage: EvidenceStage;
    index: number;
  } | null>(null);
  const location = useLocation();
  const evidencePanel = useRef<HTMLElement>(null);
  useEffect(() => {
    const stage = stageNames.find((name) => location.hash === `#stage-${name}`);
    if (!stage || blocked) return;
    const details = document.getElementById(`stage-${stage}`);
    if (details instanceof HTMLDetailsElement) {
      details.open = true;
      details.querySelector("summary")?.focus();
      details.scrollIntoView?.({ block: "start" });
    }
  }, [location.hash, location.key, blocked]);
  useEffect(() => {
    if (selection) {
      evidencePanel.current?.focus();
      evidencePanel.current?.scrollIntoView?.({ block: "start" });
    }
  }, [selection]);
  if (blocked) return <ErrorState error={blocked} retry={retry} />;
  const a = data.analysis;
  const c = a.stages.classification.result;
  const e = a.stages.extraction.result;
  const s = a.stages.summarization.result;
  const p = a.stages.prioritization.result;
  const url = safeUrl(a.source.original_url);
  const choices = [
    ["classification", "Classificação", c?.evidence.length ?? 0],
    ["mentions", "Menção", e?.mentions.length ?? 0],
    ["events", "Evento candidato", e?.events.length ?? 0],
    ["summarization", "Resumo", s?.evidence.length ?? 0],
  ] as const;
  return (
    <>
      <div className="detail-meta">
        <Badge tone="teal">{kindNames[data.bundle_kind]}</Badge>
        <Badge>Versão {a.document_version}</Badge>
        <span>{a.source.source_name}</span>
        <span>
          {a.source.published_at_raw
            ? `Publicação declarada: ${a.source.published_at_raw}`
            : "Publicação não informada"}
        </span>
      </div>
      <nav className="stage-strip" aria-label="Etapas deste documento">
        {stageNames.map((stage) => (
          <Link key={stage} to={`#stage-${stage}`} className="stage-jump">
            <span>{stageText[stage]}</span>
            <Badge
              tone={
                a.stages[stage].status === "FAILED"
                  ? "error"
                  : a.stages[stage].status === "SKIPPED"
                    ? "warning"
                    : "teal"
              }
            >
              {stageText[a.stages[stage].status]}
            </Badge>
            {a.stages[stage].error_code && (
              <small>{a.stages[stage].error_code}</small>
            )}
          </Link>
        ))}
      </nav>
      <div className="detail-grid">
        <div>
          <Panel
            title="Resumo extrativo"
            description={
              s ? `${s.method} · ${s.version}` : "Resultado indisponível"
            }
          >
            {s?.summary ? (
              <p className="summary-text">{s.summary}</p>
            ) : (
              <p>Nenhum resumo disponível. {s?.status}</p>
            )}
            {s?.evidence.length ? (
              <button
                className="text-button"
                onClick={() =>
                  setSelection({ stage: "summarization", index: 0 })
                }
              >
                Inspecionar evidência do resumo
              </button>
            ) : null}
            {s?.limitations.map((value) => (
              <p key={value} className="metadata">
                {value}
              </p>
            ))}
          </Panel>
          <Panel
            title="Menções e eventos"
            description="Extração lexical · candidatos textuais não confirmados"
          >
            <p className="metadata">
              {e ? (
                <>
                  {e.method} · {e.version} · <StateValue code={e.state} />
                </>
              ) : (
                "Extração indisponível"
              )}
            </p>
            {e?.mentions.length ? (
              <div className="mention-list">
                {e.mentions.map((m, i) => (
                  <button
                    className="mention-button"
                    key={i}
                    onClick={() =>
                      setSelection({ stage: "mentions", index: i })
                    }
                  >
                    <span>{m.text}</span>
                    <small>
                      {describeCategory(m.category) ?? m.category}{" "}
                      <code className="inline-code">{m.category}</code>
                    </small>
                  </button>
                ))}
              </div>
            ) : (
              <p>Não há menções suportadas disponíveis.</p>
            )}
            {e?.events.map((event, i) => (
              <article className="event-row" key={i}>
                <strong>
                  {describeEventType(event.event_type) ?? (
                    <code className="inline-code">{event.event_type}</code>
                  )}
                </strong>
                <p>{event.text}</p>
                <p className="qualifier-line">
                  Negação:{" "}
                  {describeQualifier("negation", event.negation)?.label}{" "}
                  <code className="inline-code">{event.negation}</code> ·
                  Incerteza:{" "}
                  {describeQualifier("uncertainty", event.uncertainty)?.label}{" "}
                  <code className="inline-code">{event.uncertainty}</code>
                </p>
                <Badge tone="warning">Candidato textual · não confirmado</Badge>
                <button
                  className="text-button"
                  onClick={() => setSelection({ stage: "events", index: i })}
                >
                  Inspecionar evento {i + 1}
                </button>
              </article>
            ))}
            {e && e.events.length === 0 && (
              <p>Nenhum evento textual candidato neste resultado.</p>
            )}
          </Panel>
        </div>
        <div>
          <Panel
            title="Classificação"
            description={
              c
                ? `${c.classifier_id} · ${c.classifier_version}`
                : "Resultado indisponível"
            }
          >
            <Badge tone={c?.label === "relevant" ? "teal" : "neutral"}>
              {labelText(c?.decision ?? null, c?.label ?? null)}
            </Badge>
            <p className="technical">
              {c?.reason_code ?? "Sem motivo de classificação disponível"}
            </p>
            <p className="metadata">
              Resultado da baseline de engenharia; não é uma avaliação
              científica.
            </p>
          </Panel>
          <Panel title="Prioridade experimental">
            <p className="metadata">
              {p ? `${p.method} · ${p.version}` : "Método indisponível"}
            </p>
            <div className="priority-detail">
              {p?.decision.review_priority ?? "—"}
              <span>
                {p ? (a09Labels[p.state] ?? p.state) : "Indisponível"}
              </span>
            </div>
            {p && (
              <p>
                {a09Labels[p.decision.reason_code] ?? "Motivo não traduzido"}{" "}
                <code className="inline-code">{p.decision.reason_code}</code>
              </p>
            )}
            <p>
              {p
                ? p.requires_human_review
                  ? "Candidato à revisão humana"
                  : "Revisão não indicada por esta regra"
                : "Estado de revisão indisponível"}
            </p>
            <Badge tone="warning">
              {p?.alert_authorized === false
                ? "Nenhum alerta autorizado"
                : "Autorização não disponível"}
            </Badge>
          </Panel>
        </div>
      </div>
      <section
        ref={evidencePanel}
        tabIndex={-1}
        aria-label="Inspeção de evidências do documento"
      >
        <Panel
          title="Inspecionar evidências"
          description="Cada abertura consulta novamente direitos, integridade e proveniência."
        >
          <div className="evidence-actions">
            {choices.flatMap(([stage, name, count]) =>
              Array.from({ length: count }, (_, index) => (
                <button
                  className="button"
                  key={`${stage}-${index}`}
                  aria-pressed={
                    selection?.stage === stage && selection.index === index
                  }
                  onClick={() => setSelection({ stage, index })}
                >
                  <Quote size={15} />
                  {name} {index + 1}
                </button>
              )),
            )}
            {choices.every(([, , count]) => !count) && (
              <p>Nenhuma evidência disponível neste resultado.</p>
            )}
          </div>
          {selection && (
            <Evidence
              key={`${selection.stage}-${selection.index}`}
              identity={data.query_identity}
              onBlocked={setBlocked}
              reference={references(data).find(
                (r) =>
                  r.stage === selection.stage && r.index === selection.index,
              )!}
              {...selection}
            />
          )}
        </Panel>
      </section>
      <Link
        className="text-link"
        to={`/evidence?document=${encodeURIComponent(data.query_identity)}`}
      >
        Abrir exploração de evidências deste documento
      </Link>
      <StageDetails data={data} />
      <Panel
        title="Proveniência e identidade"
        description="Identificadores preservados para rastreabilidade."
      >
        <dl className="provenance">
          <dt>Documento</dt>
          <dd>{a.document_id}</dd>
          <dt>Execução</dt>
          <dd>{a.execution_id ?? "Indisponível"}</dd>
          <dt>Direitos (referência)</dt>
          <dd>{a.rights_reference ?? "Indisponível"}</dd>
          <dt>Identificador externo</dt>
          <dd>{a.source.external_id ?? "Indisponível"}</dd>
          <dt>Versão</dt>
          <dd>{a.document_version}</dd>
          <dt>Identidade de consulta</dt>
          <dd className="technical">{data.query_identity}</dd>
          <dt>Prepared ID</dt>
          <dd className="technical">{a.prepared_id ?? "Não disponível"}</dd>
          <dt>Publicação</dt>
          <dd>{a.source.published_at_raw ?? "Não informada"}</dd>
          <dt>Coleta</dt>
          <dd>{a.source.collected_at}</dd>
          <dt>Escopo do conteúdo</dt>
          <dd>{a.source.content_scope}</dd>
          <dt>Fonte original</dt>
          <dd>
            {url ? (
              <a
                className="text-link"
                href={url}
                target="_blank"
                rel="noopener noreferrer"
              >
                Abrir fonte <ArrowUpRight size={15} />
              </a>
            ) : (
              "URL indisponível ou não segura"
            )}
          </dd>
        </dl>
      </Panel>
    </>
  );
}
export function DocumentDetail() {
  const { identity = "" } = useParams();
  const { kind } = useSource();
  const query = useQuery({
    queryKey: [kind, "document", identity],
    queryFn: ({ signal }) => api.document(kind, identity, signal),
  });
  const loaded = query.data && !query.isFetching ? query.data : null;
  return (
    <>
      <Link className="text-link back-link" to="/documents">
        <ArrowLeft size={16} aria-hidden="true" />
        Todos os documentos
      </Link>
      <PageHeader
        eyebrow="DOCUMENTO · CONSULTA DOCUMENTAL"
        title={loaded ? loaded.analysis.document_id : "Documento"}
      >
        Resultados, qualificadores e referências mantidos na origem; cada
        evidência é revalidada ao ser aberta.
      </PageHeader>
      {query.isError ? (
        <ErrorState error={query.error} retry={() => void query.refetch()} />
      ) : query.isFetching || !query.data ? (
        <LoadingState />
      ) : (
        <Analysis
          key={query.data.query_identity}
          data={query.data}
          retry={() => void query.refetch()}
        />
      )}
    </>
  );
}

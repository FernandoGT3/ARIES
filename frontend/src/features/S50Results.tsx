import { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { FileSearch, ShieldCheck } from "lucide-react";
import {
  Badge,
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  Panel,
} from "../components/ui";
import { s50Api } from "../services/api";
import {
  s50SourceSchema,
  type S50Document,
  type S50Source,
} from "../services/s50-contracts";

const sourceNames: Record<S50Source, string> = {
  FUNCTIONAL_BATCH: "Lote funcional offline",
  PROSPECTIVE_BATCH: "Lote prospectivo governado",
};
const agentNames = {
  classification: "A05 · Classificação",
  extraction: "A06 · Extração",
  summarization: "A08 · Sumarização",
} as const;
function text(value: unknown): string {
  return typeof value === "string" ? value : "—";
}
function values(value: unknown): string[] {
  return Array.isArray(value)
    ? value.filter(
        (candidate): candidate is string => typeof candidate === "string",
      )
    : [];
}
function ResultDetail({ value }: { value: S50Document }) {
  const document = value.document;
  const classification = document.processing.agents.classification.result;
  const extraction = document.processing.agents.extraction.result;
  const summary = document.processing.agents.summarization.result;
  return (
    <div className="s50-detail" aria-live="polite">
      <Panel title="Identidade e validade">
        <dl className="detail-grid">
          <div>
            <dt>Documento</dt>
            <dd>{text(document.identity.document_id)}</dd>
          </div>
          <div>
            <dt>Versão</dt>
            <dd>{text(document.identity.document_version)}</dd>
          </div>
          <div>
            <dt>Fonte</dt>
            <dd>{text(document.identity.source_id)}</dd>
          </div>
          {document.identity.collected_at !== undefined && (
            <div>
              <dt>Coleta original</dt>
              <dd>{text(document.identity.collected_at)}</dd>
            </div>
          )}
          {document.identity.published_at_raw !== undefined && (
            <div>
              <dt>Publicação declarada</dt>
              <dd>{text(document.identity.published_at_raw)}</dd>
            </div>
          )}
          {document.identity.event_date !== undefined && (
            <div>
              <dt>Data do evento</dt>
              <dd>{text(document.identity.event_date)}</dd>
            </div>
          )}
          <div>
            <dt>Proveniência</dt>
            <dd>{document.validity.provenance}</dd>
          </div>
          <div>
            <dt>Chamadas reais</dt>
            <dd>{document.validity.real_generation_calls}</dd>
          </div>
          <div>
            <dt>Avaliação científica</dt>
            <dd>{document.validity.scientific_evaluation}</dd>
          </div>
        </dl>
        {document.validity.content_redacted && (
          <p className="notice" role="status">
            Conteúdo redigido pelos direitos de exibição.
          </p>
        )}
      </Panel>
      <div className="s50-agent-grid">
        {Object.entries(agentNames).map(([name, label]) => {
          const stage =
            document.processing.agents[name as keyof typeof agentNames];
          return (
            <Panel key={name} title={label} description={stage.status}>
              {stage.error && <Badge tone="error">{stage.error}</Badge>}
              {stage.result === null ? (
                <p className="metadata">
                  Resultado indisponível ou não executado.
                </p>
              ) : (
                <dl className="detail-list">
                  {name === "classification" && (
                    <>
                      <div>
                        <dt>Decisão</dt>
                        <dd>{text(classification?.decision)}</dd>
                      </div>
                      <div>
                        <dt>Rótulo</dt>
                        <dd>{text(classification?.label)}</dd>
                      </div>
                      <div>
                        <dt>Motivo</dt>
                        <dd>{text(classification?.reason_code)}</dd>
                      </div>
                    </>
                  )}
                  {name === "extraction" && (
                    <>
                      <div>
                        <dt>Menções</dt>
                        <dd>
                          {Array.isArray(extraction?.mentions)
                            ? extraction.mentions.length
                            : 0}
                        </dd>
                      </div>
                      <div>
                        <dt>Eventos candidatos</dt>
                        <dd>
                          {Array.isArray(extraction?.events)
                            ? extraction.events.length
                            : 0}
                        </dd>
                      </div>
                    </>
                  )}
                  {name === "summarization" && (
                    <>
                      <div>
                        <dt>Resumo</dt>
                        <dd>{text(summary?.summary)}</dd>
                      </div>
                      <div>
                        <dt>Limitações</dt>
                        <dd>
                          {values(summary?.limitations).join(" · ") || "—"}
                        </dd>
                      </div>
                    </>
                  )}
                </dl>
              )}
            </Panel>
          );
        })}
      </div>
      <Panel
        title="Evidências permitidas"
        description="Somente literais já liberados pela projeção de origem."
      >
        {document.evidence.length === 0 ? (
          <p className="metadata">Nenhuma evidência exibível.</p>
        ) : (
          <ul className="s50-evidence-list">
            {document.evidence.map((entry) => (
              <li key={entry.evidence_id}>
                <Badge>{entry.stage}</Badge> <strong>{entry.kind}</strong>
                {entry.text && <blockquote>{entry.text}</blockquote>}
                {entry.span && (
                  <code>
                    {entry.span.field}:{entry.span.start}–{entry.span.end}
                  </code>
                )}
                {(entry.negation || entry.uncertainty) && (
                  <p>
                    Negação: {entry.negation ?? "—"} · Incerteza:{" "}
                    {entry.uncertainty ?? "—"}
                  </p>
                )}
              </li>
            ))}
          </ul>
        )}
      </Panel>
      <Panel
        title="RAG e proveniência"
        description="Referências observadas; o texto irrestrito dos chunks não é exposto."
      >
        <p>
          {document.rag.hits.length} chunks referenciados ·{" "}
          {document.rag.retrieval_status ?? "status indisponível"}
        </p>
        <ol className="s50-rag-list">
          {document.rag.hits.map((hit, index) => (
            <li key={`${hit.chunk_id ?? "chunk"}-${index}`}>
              <code>{hit.chunk_id ?? "identidade indisponível"}</code>
              {hit.rank !== undefined && ` · rank ${hit.rank}`}
              {hit.score !== undefined && ` · score ${hit.score}`}
            </li>
          ))}
        </ol>
        {Object.entries(document.rag.agents).map(([agent, observation]) => (
          <dl className="detail-list" key={agent}>
            <div>
              <dt>{agent}</dt>
              <dd>
                incluídos {observation.included?.length ?? 0} · enviados{" "}
                {observation.sent?.length ?? 0} · citados{" "}
                {observation.cited?.length ?? 0}
              </dd>
            </div>
            <div>
              <dt>Consumo observado</dt>
              <dd>
                {observation.retrieval_consumed ? "sim" : "não"} ·{" "}
                {observation.citation_provenance ?? "proveniência indisponível"}
              </dd>
            </div>
          </dl>
        ))}
      </Panel>
      <Panel title="A09 consultivo">
        <p>
          <strong>Score:</strong>{" "}
          {document.processing.a09.score === null
            ? "não elegível"
            : `${document.processing.a09.score} (ordinal consultivo)`}
        </p>
        <p>
          <strong>Revisão humana:</strong>{" "}
          {document.processing.a09.requires_human_review === false
            ? "não indicada"
            : "necessária ou não observada"}
        </p>
        <p>
          <strong>Estado:</strong>{" "}
          {document.processing.a09.state ?? "indisponível"}
        </p>
        <p>
          <strong>Justificativa:</strong>{" "}
          {document.processing.a09.reason ?? "não observada"}
        </p>
        <Badge tone="warning">alert_authorized=false</Badge>
      </Panel>
      <Panel title="Limitações">
        <ul>
          {document.limitations.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      </Panel>
    </div>
  );
}

export function S50Results() {
  const [source, setSource] = useState<S50Source>("PROSPECTIVE_BATCH");
  const [selected, setSelected] = useState<string | null>(null);
  const client = useQueryClient();
  const overview = useQuery({
    queryKey: ["s50", source, "overview"],
    queryFn: ({ signal }) => s50Api.overview(source, signal),
  });
  const detail = useQuery({
    queryKey: ["s50", source, "document", selected],
    queryFn: ({ signal }) => s50Api.document(source, selected!, signal),
    enabled: selected !== null,
  });
  useEffect(
    () => () => void client.cancelQueries({ queryKey: ["s50"] }),
    [client],
  );
  function change(next: S50Source) {
    if (next === source) return;
    void client.cancelQueries({ queryKey: ["s50"] });
    client.removeQueries({ queryKey: ["s50"] });
    setSelected(null);
    setSource(next);
  }
  return (
    <>
      <PageHeader eyebrow="TCC II · S50-A" title="Resultados persistidos">
        Consulta read-only de lotes reabertos pelos contratos de origem. Nenhuma
        análise é executada.
      </PageHeader>
      <div className="source-bar s50-source-bar">
        <ShieldCheck size={18} />
        <label htmlFor="s50-source">Origem S50-A</label>
        <select
          id="s50-source"
          value={source}
          onChange={(event) =>
            change(s50SourceSchema.parse(event.target.value))
          }
        >
          {Object.entries(sourceNames).map(([key, name]) => (
            <option key={key} value={key}>
              {name}
            </option>
          ))}
        </select>
      </div>
      {overview.isPending ? (
        <LoadingState />
      ) : overview.isError ? (
        <ErrorState
          error={overview.error}
          retry={() => void overview.refetch()}
        />
      ) : (
        <S50OverviewContent
          value={overview.data}
          selected={selected}
          setSelected={setSelected}
          detail={detail}
        />
      )}
    </>
  );
}

function S50OverviewContent({
  value,
  selected,
  setSelected,
  detail,
}: {
  value: import("../services/s50-contracts").S50Overview;
  selected: string | null;
  setSelected: (value: string) => void;
  detail: ReturnType<typeof useQuery<S50Document>>;
}) {
  return (
    <>
      <div className="stats-grid s50-stats">
        <div className="stat-card">
          <span>Documentos</span>
          <strong>{value.batch.documents}</strong>
        </div>
        <div className="stat-card">
          <span>Redigidos</span>
          <strong>{value.batch.redacted_documents}</strong>
        </div>
        <div className="stat-card">
          <span>Chamadas reais</span>
          <strong>{value.batch.real_generation_calls}</strong>
        </div>
      </div>
      <Panel
        title="Documentos"
        description={`${value.batch.batch_id} · ${value.batch.provenance}`}
      >
        {value.items.length === 0 ? (
          <EmptyState />
        ) : (
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Documento</th>
                  <th>Estado</th>
                  <th>Classificação</th>
                  <th>Exibição</th>
                  <th>Ação</th>
                </tr>
              </thead>
              <tbody>
                {value.items.map((item) => (
                  <tr key={item.query_identity}>
                    <td>
                      <strong>{item.document_id}</strong>
                      <small>{item.document_version}</small>
                    </td>
                    <td>{item.status ?? "—"}</td>
                    <td>
                      {item.classification.label ??
                        item.classification.decision ??
                        "—"}
                    </td>
                    <td>{item.content_redacted ? "Redigido" : "Permitido"}</td>
                    <td>
                      <button
                        className="button"
                        onClick={() => setSelected(item.query_identity)}
                        aria-label={`Abrir ${item.document_id}`}
                      >
                        <FileSearch size={16} /> Abrir
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
      {selected &&
        (detail.isPending ? (
          <LoadingState />
        ) : detail.isError ? (
          <ErrorState
            error={detail.error}
            retry={() => void detail.refetch()}
          />
        ) : (
          <ResultDetail value={detail.data} />
        ))}
    </>
  );
}

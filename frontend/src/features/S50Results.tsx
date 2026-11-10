import { useEffect, useMemo, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  BellOff,
  ClipboardCheck,
  Eye,
  EyeOff,
  FileSearch,
  FileText,
  ScanSearch,
  Search,
} from "lucide-react";
import { CountDistribution } from "../components/CountDistribution";
import {
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  Panel,
  StatCard,
  StatusPill,
} from "../components/ui";
import { s50Api } from "../services/api";
import {
  type S50Document,
  type S50Overview,
  type S50Source,
} from "../services/s50-contracts";
import {
  MISSING_STATUS,
  a09ReviewStatus,
  classificationOptions,
  describeClassification,
  describePriority,
  describeProcessingStatus,
  describeProjectionAccess,
  describeProvenance,
  describeScientificEvaluation,
  emptyFilters,
  matchesFilters,
  statusKey,
  summarizeItems,
  type ClassificationKind,
  type ItemFilters,
  type S50Item,
} from "../services/s50-presentation";
import { S50DocumentView } from "./S50DocumentView";

const sources: { value: S50Source; name: string; description: string }[] = [
  {
    value: "PROSPECTIVE_BATCH",
    name: "Lote prospectivo governado",
    description: "Admissão prospectiva com decisões por plano e direitos.",
  },
  {
    value: "FUNCTIONAL_BATCH",
    name: "Lote funcional offline",
    description: "Integração de engenharia do pipeline em lote.",
  },
];

function SourcePicker({
  value,
  onChange,
}: {
  value: S50Source;
  onChange: (next: S50Source) => void;
}) {
  return (
    <fieldset className="source-picker">
      <legend>Conjunto consultado</legend>
      <div className="source-options">
        {sources.map((source) => (
          <label
            key={source.value}
            className={`source-option ${value === source.value ? "is-selected" : ""}`}
          >
            <input
              type="radio"
              name="s50-source"
              value={source.value}
              checked={value === source.value}
              onChange={() => onChange(source.value)}
            />
            <span>
              <strong>{source.name}</strong>
              <small>{source.description}</small>
            </span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}

export function S50Results() {
  const [source, setSource] = useState<S50Source>("PROSPECTIVE_BATCH");
  const [selected, setSelected] = useState<string | null>(null);
  const restore = useRef<string | null>(null);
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
  useEffect(() => {
    // Ao fechar o detalhe, o foco volta ao botão que o abriu.
    if (selected !== null || restore.current === null) return;
    document.getElementById(`s50-open-${restore.current}`)?.focus();
    restore.current = null;
  }, [selected]);
  function change(next: S50Source) {
    if (next === source) return;
    void client.cancelQueries({ queryKey: ["s50"] });
    client.removeQueries({ queryKey: ["s50"] });
    restore.current = null;
    setSelected(null);
    setSource(next);
  }
  function close() {
    restore.current = selected;
    setSelected(null);
  }
  return (
    <div className="s50-page">
      <PageHeader eyebrow="INVESTIGAÇÃO · S50-A" title="Resultados persistidos">
        Explore documentos já analisados pelos agentes, confira proveniência e
        limitações e abra cada resultado para examinar evidências. A página
        apenas consulta resultados; nenhuma análise é executada.
      </PageHeader>
      <SourcePicker value={source} onChange={change} />
      {overview.isPending ? (
        <LoadingState />
      ) : overview.isError ? (
        <ErrorState
          error={overview.error}
          retry={() => void overview.refetch()}
        />
      ) : (
        <S50OverviewContent
          key={source}
          source={source}
          value={overview.data}
          selected={selected}
          open={setSelected}
          close={close}
          detail={detail}
        />
      )}
    </div>
  );
}

function BatchContext({
  value,
  source,
}: {
  value: S50Overview;
  source: S50Source;
}) {
  const batch = value.batch;
  const provenance = describeProvenance(batch.provenance);
  const evaluation = describeScientificEvaluation(batch.scientific_evaluation);
  const access = describeProjectionAccess(batch.projection_access);
  return (
    <section className="batch-context" aria-labelledby="s50-batch-title">
      <div className="batch-context-main">
        <p className="eyebrow">
          {sources.find((item) => item.value === source)?.name.toUpperCase()}
        </p>
        <h2 id="s50-batch-title">
          Lote <span className="identifier">{batch.batch_id}</span>
        </h2>
        <div className="pill-row">
          <StatusPill value={provenance} />
          <StatusPill value={evaluation} />
          <StatusPill value={access} />
        </div>
        <p className="batch-explain">
          {provenance.description} {evaluation.description}
        </p>
      </div>
      <dl className="batch-facts">
        <div>
          <dt>Chamadas reais a modelo</dt>
          <dd>{batch.real_generation_calls.toLocaleString("pt-BR")}</dd>
        </div>
        <div>
          <dt>Alertas</dt>
          <dd className="inline-icon">
            <BellOff size={15} aria-hidden="true" /> Desabilitados
          </dd>
        </div>
      </dl>
      <details className="technical-details batch-technical">
        <summary>Identificação técnica do lote</summary>
        <dl className="code-list">
          <div>
            <dt>provenance</dt>
            <dd>
              <code>{batch.provenance}</code>
            </dd>
          </div>
          <div>
            <dt>scientific_evaluation</dt>
            <dd>
              <code>{batch.scientific_evaluation}</code>
            </dd>
          </div>
          <div>
            <dt>projection_access</dt>
            <dd>
              <code>{batch.projection_access}</code>
            </dd>
          </div>
          <div>
            <dt>plan_sha256</dt>
            <dd>
              <code>{batch.plan_sha256}</code>
            </dd>
          </div>
          <div>
            <dt>source_schema</dt>
            <dd>
              <code>{value.source_schema}</code>
            </dd>
          </div>
          <div>
            <dt>presentation</dt>
            <dd>
              <code>
                {value.presentation_version} · {value.presentation_sha256}
              </code>
            </dd>
          </div>
        </dl>
      </details>
    </section>
  );
}

function BatchComposition({ value }: { value: S50Overview }) {
  const summary = useMemo(() => summarizeItems(value.items), [value.items]);
  const total = value.batch.documents;
  return (
    <>
      <div className="stats-grid s50-stats">
        <StatCard
          label="Documentos"
          value={total}
          note="carregados neste lote"
          icon={<FileText aria-hidden="true" />}
        />
        <StatCard
          label="Classificados como relevantes"
          value={summary.classification.relevant}
          note={`de ${total} · classificação automática experimental`}
          icon={<ScanSearch aria-hidden="true" />}
        />
        <StatCard
          label="Revisão humana indicada"
          value={summary.review.REQUIRED}
          note="indicação consultiva; revisão ainda não observada"
          icon={<ClipboardCheck aria-hidden="true" />}
        />
        <StatCard
          label="Conteúdo redigido"
          value={value.batch.redacted_documents}
          note="protegidos pelos direitos de exibição"
          icon={<EyeOff aria-hidden="true" />}
        />
      </div>
      <Panel
        title="Composição do lote"
        description="Contagens dos itens retornados por esta origem. Não são métricas de qualidade nem resultados científicos."
      >
        <div className="composition-grid">
          <CountDistribution
            label="Estado do processamento"
            total={total}
            rows={Object.entries(value.batch.counts).map(([code, count]) => {
              const status = describeProcessingStatus(code);
              return {
                label: status.known
                  ? status.label
                  : `${status.label} (${code})`,
                count,
              };
            })}
          />
          <CountDistribution
            label="Classificação"
            total={total}
            rows={classificationOptions.map((option) => ({
              label: option.label,
              count: summary.classification[option.value],
            }))}
          />
          <CountDistribution
            label="Prioridade consultiva A09"
            total={total}
            rows={[
              { label: "Prioridade 0", count: summary.priority[0] },
              { label: "Prioridade 1", count: summary.priority[1] },
              { label: "Prioridade 2", count: summary.priority[2] },
              {
                label: "Não calculada (score nulo)",
                count: summary.priority.null,
              },
            ]}
          />
        </div>
        <p className="panel-footnote">
          Prioridade é um ordinal consultivo de revisão, não probabilidade nem
          risco epidemiológico; score nulo não equivale a 0 e score 0 não
          comprova ausência de resistência. Abstenção não é irrelevância.
        </p>
      </Panel>
    </>
  );
}

function DocumentRow({
  item,
  selected,
  open,
}: {
  item: S50Item;
  selected: boolean;
  open: (id: string) => void;
}) {
  const classification = describeClassification(item.classification);
  const priority = describePriority(item.a09);
  const review = a09ReviewStatus(item.a09);
  return (
    <tr
      className={selected ? "is-selected" : undefined}
      aria-current={selected || undefined}
    >
      <td data-label="Documento">
        <strong className="identifier">{item.document_id}</strong>
        <small>Versão {item.document_version}</small>
        <span className="inline-icon display-tag">
          {item.content_redacted ? (
            <EyeOff size={14} aria-hidden="true" />
          ) : (
            <Eye size={14} aria-hidden="true" />
          )}
          {item.content_redacted ? "Redigido" : "Exibível"}
        </span>
        {selected && <span className="reading-tag">Em leitura</span>}
      </td>
      <td data-label="Processamento">
        <StatusPill value={describeProcessingStatus(item.status)} compact />
      </td>
      <td data-label="Classificação">
        <StatusPill value={classification} />
      </td>
      <td data-label="Prioridade consultiva">
        <span className="priority-cell">
          <span>{priority.label}</span>
          {review === "REQUIRED" && (
            <StatusPill
              value={{
                label: "Revisão indicada",
                tone: "attention",
                code: null,
              }}
            />
          )}
        </span>
      </td>
      <td data-label="Ação" className="action-cell">
        <button
          id={`s50-open-${item.query_identity}`}
          className={`button ${selected ? "" : "primary"}`}
          onClick={() => open(item.query_identity)}
          aria-label={`Abrir ${item.document_id}`}
        >
          <FileSearch size={16} aria-hidden="true" />
          {selected ? "Aberto" : "Abrir"}
        </button>
      </td>
    </tr>
  );
}

function DocumentList({
  items,
  selected,
  open,
}: {
  items: readonly S50Item[];
  selected: string | null;
  open: (id: string) => void;
}) {
  const [filters, setFilters] = useState<ItemFilters>(emptyFilters);
  const statuses = useMemo(
    () => [...new Set(items.map((item) => statusKey(item.status)))].sort(),
    [items],
  );
  const visible = items.filter((item) => matchesFilters(item, filters));
  const active =
    filters.query.trim() !== "" ||
    filters.classification !== "" ||
    filters.status !== "";
  return (
    <Panel
      title="Documentos do lote"
      description="Selecione um documento para examinar resultados, evidências e situação consultiva."
      className="documents-panel"
    >
      <div
        className="s50-toolbar"
        role="search"
        aria-label="Filtrar documentos deste lote"
      >
        <label className="search-field">
          <Search size={16} aria-hidden="true" />
          <span className="sr-only">Buscar neste lote</span>
          <input
            type="search"
            value={filters.query}
            placeholder="Buscar identificador ou versão neste lote"
            onChange={(event) =>
              setFilters({ ...filters, query: event.target.value })
            }
          />
        </label>
        <label>
          Classificação
          <select
            value={filters.classification}
            onChange={(event) =>
              setFilters({
                ...filters,
                classification: event.target.value as ClassificationKind | "",
              })
            }
          >
            <option value="">Todas</option>
            {classificationOptions.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </label>
        <label>
          Processamento
          <select
            value={filters.status}
            onChange={(event) =>
              setFilters({ ...filters, status: event.target.value })
            }
          >
            <option value="">Todos</option>
            {statuses.map((status) => (
              <option key={status} value={status}>
                {
                  describeProcessingStatus(
                    status === MISSING_STATUS ? null : status,
                  ).label
                }
              </option>
            ))}
          </select>
        </label>
        {active && (
          <button
            className="text-button"
            onClick={() => setFilters(emptyFilters)}
          >
            Limpar filtros
          </button>
        )}
      </div>
      <p className="results-caption" role="status">
        <span>
          Mostrando {visible.length} de {items.length}{" "}
          {items.length === 1 ? "documento" : "documentos"} deste lote
        </span>
        <span>Busca e filtros locais ao lote carregado</span>
      </p>
      {visible.length === 0 ? (
        <EmptyState title="Nenhum documento corresponde aos filtros">
          A busca considera apenas identificador e versão dos documentos deste
          lote. Limpe os filtros para ver todos.
        </EmptyState>
      ) : (
        <div
          className="table-scroll"
          role="region"
          aria-label="Tabela de documentos do lote"
          tabIndex={0}
        >
          <table className="data-table s50-table">
            <caption className="sr-only">
              Documentos do lote com permissão de exibição, processamento,
              classificação e prioridade consultiva
            </caption>
            <thead>
              <tr>
                <th scope="col">Documento</th>
                <th scope="col">Processamento</th>
                <th scope="col">Classificação</th>
                <th scope="col">Prioridade consultiva</th>
                <th scope="col">
                  <span className="sr-only">Ação</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {visible.map((item) => (
                <DocumentRow
                  key={item.query_identity}
                  item={item}
                  selected={item.query_identity === selected}
                  open={open}
                />
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Panel>
  );
}

function S50OverviewContent({
  source,
  value,
  selected,
  open,
  close,
  detail,
}: {
  source: S50Source;
  value: S50Overview;
  selected: string | null;
  open: (value: string) => void;
  close: () => void;
  detail: ReturnType<typeof useQuery<S50Document>>;
}) {
  return (
    <>
      <BatchContext value={value} source={source} />
      <BatchComposition value={value} />
      {value.items.length === 0 ? (
        <Panel title="Documentos do lote">
          <EmptyState title="Este lote não contém documentos">
            A origem foi reaberta, mas não retornou documentos. Nenhuma análise
            é executada pela interface.
          </EmptyState>
        </Panel>
      ) : (
        <DocumentList items={value.items} selected={selected} open={open} />
      )}
      {selected &&
        (detail.isPending ? (
          <section
            className="s50-detail-loading"
            aria-label="Abrindo documento"
          >
            <LoadingState />
          </section>
        ) : detail.isError ? (
          <ErrorState
            error={detail.error}
            retry={() => void detail.refetch()}
          />
        ) : (
          <S50DocumentView
            key={detail.data.query_identity}
            value={detail.data}
            close={close}
          />
        ))}
    </>
  );
}

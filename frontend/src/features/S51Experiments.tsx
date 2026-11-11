import { useEffect, useMemo, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  BellOff,
  Eye,
  EyeOff,
  FileSearch,
  FileText,
  FlaskConical,
  Quote,
  ScanSearch,
  Search,
  ShieldAlert,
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
import { QueryError, s51Api } from "../services/api";
import type {
  S51Condition,
  S51Item,
  S51Overview,
} from "../services/s51-contracts";
import {
  classificationOptions,
  describeAgentStatus,
  type ClassificationKind,
} from "../services/s50-presentation";
import {
  categoryNames,
  categoryOrder,
  classificationOf,
  emptyS51Filters,
  matchesS51,
  type S51Filters,
} from "../services/s51-presentation";
import { S51DocumentView } from "./S51DocumentView";

const conditions = [
  {
    value: "C0" as const,
    name: "C0 · Baseline determinística",
    description: "RULE_BASELINE: regras A05/A06/A08 sem modelo generativo.",
  },
];

function ConditionPicker({ value }: { value: S51Condition }) {
  return (
    <fieldset className="source-picker">
      <legend>Condição experimental</legend>
      <div className="source-options">
        {conditions.map((condition) => (
          <label
            key={condition.value}
            className={`source-option ${value === condition.value ? "is-selected" : ""}`}
          >
            <input
              type="radio"
              name="s51-condition"
              value={condition.value}
              checked={value === condition.value}
              readOnly
            />
            <span>
              <strong>{condition.name}</strong>
              <small>{condition.description}</small>
            </span>
          </label>
        ))}
        <label className="source-option is-disabled">
          <input type="radio" name="s51-condition" value="C1" disabled />
          <span>
            <strong>C1 · gpt-oss-20b</strong>
            <small>
              Indisponível: não há resultados C1 persistidos nem autorização de
              exibição.
            </small>
          </span>
        </label>
      </div>
    </fieldset>
  );
}

/** Indisponibilidade distinta de falha: não configurado, bloqueado ou erro. */
function OverviewFailure({
  error,
  retry,
}: {
  error: Error;
  retry: () => void;
}) {
  const code = error instanceof QueryError ? error.code : null;
  if (code === "HTTP_503")
    return (
      <Panel title="Condição não configurada">
        <EmptyState title="Resultados C0 indisponíveis neste servidor">
          O servidor local não recebeu os pacotes privados do corpus E23 e da
          condição C0. Nenhum resultado é exibido e nada é processado pela
          interface. O operador configura os pacotes ao iniciar o servidor.
        </EmptyState>
      </Panel>
    );
  if (code === "HTTP_409")
    return (
      <div className="error-state" role="alert">
        <ShieldAlert aria-hidden="true" />
        <h2>Consulta bloqueada pelo contrato</h2>
        <p>
          A reabertura canônica do corpus ou da condição C0 falhou (direitos,
          integridade, identidade ou software). Nenhum conteúdo foi liberado.
        </p>
        <button className="button" onClick={retry}>
          Consultar novamente
        </button>
      </div>
    );
  return <ErrorState error={error} retry={retry} />;
}

export function S51Experiments() {
  const condition: S51Condition = "C0";
  const [selected, setSelected] = useState<string | null>(null);
  const restore = useRef<string | null>(null);
  const client = useQueryClient();
  const overview = useQuery({
    queryKey: ["s51", condition, "overview"],
    queryFn: ({ signal }) => s51Api.overview(condition, signal),
  });
  const binding = overview.data
    ? {
        corpus_sha256: overview.data.corpus_sha256,
        plan_sha256: overview.data.plan_sha256,
      }
    : null;
  const detail = useQuery({
    queryKey: [
      "s51",
      condition,
      binding?.corpus_sha256,
      binding?.plan_sha256,
      "document",
      selected,
    ],
    queryFn: ({ signal }) =>
      s51Api.document(condition, selected!, binding!, signal),
    enabled: selected !== null && binding !== null,
  });
  useEffect(
    () => () => void client.cancelQueries({ queryKey: ["s51"] }),
    [client],
  );
  useEffect(() => {
    // Ao fechar o detalhe, o foco volta ao botão que o abriu.
    if (selected !== null || restore.current === null) return;
    document.getElementById(`s51-open-${restore.current}`)?.focus();
    restore.current = null;
  }, [selected]);
  function close() {
    restore.current = selected;
    setSelected(null);
  }
  return (
    <div className="s50-page s51-page">
      <PageHeader eyebrow="EXPERIMENTOS · S51" title="Experimentos">
        Consulte o corpus E23 e os resultados persistidos de cada condição
        experimental. A página apenas reabre e valida resultados existentes;
        nenhum documento é processado novamente.
      </PageHeader>
      <ConditionPicker value={condition} />
      {overview.isPending ? (
        <LoadingState />
      ) : overview.isError ? (
        <OverviewFailure
          error={overview.error}
          retry={() => void overview.refetch()}
        />
      ) : (
        <>
          <ExperimentContext value={overview.data} />
          <ExperimentComposition value={overview.data} />
          {overview.data.items.length === 0 ? (
            <Panel title="Documentos do corpus">
              <EmptyState title="A condição não retornou documentos">
                O pacote foi reaberto, mas não contém documentos.
              </EmptyState>
            </Panel>
          ) : (
            <DocumentList
              items={overview.data.items}
              selected={selected}
              open={setSelected}
            />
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
              <S51DocumentView
                key={detail.data.query_identity}
                value={detail.data}
                close={close}
              />
            ))}
        </>
      )}
    </div>
  );
}

function ExperimentContext({ value }: { value: S51Overview }) {
  const { corpus, execution } = value;
  return (
    <section className="batch-context" aria-labelledby="s51-context-title">
      <div className="batch-context-main">
        <p className="eyebrow">CORPUS E23 · CONDIÇÃO {value.condition}</p>
        <h2 id="s51-context-title">Baseline determinística por regras</h2>
        <div className="pill-row">
          <StatusPill
            value={{
              label: "Regras determinísticas",
              tone: "info",
              code: execution.provenance,
            }}
          />
          <StatusPill
            value={{
              label: "Avaliação científica não realizada",
              tone: "attention",
              code: value.validity.scientific_evaluation,
            }}
          />
          <StatusPill
            value={{ label: "RAG não executado", tone: "neutral", code: null }}
          />
        </div>
        <p className="batch-explain">
          {corpus.documents.toLocaleString("pt-BR")} documentos reais
          selecionados deterministicamente e congelados antes de qualquer
          predição. A condição C0 aplicou A05 (classificação), A06 (extração) e
          A08 (sumarização extrativa) por regras, sem LLM. As contagens abaixo
          são operacionais; não há gold nem métricas científicas.
        </p>
      </div>
      <dl className="batch-facts">
        <div>
          <dt>Retentativas</dt>
          <dd>{execution.retry.toLocaleString("pt-BR")}</dd>
        </div>
        <div>
          <dt>Fallback</dt>
          <dd>{execution.fallback ? "Sim" : "Não"}</dd>
        </div>
        <div>
          <dt>Destinos externos</dt>
          <dd>{execution.external_destinations.toLocaleString("pt-BR")}</dd>
        </div>
        <div>
          <dt>Alertas</dt>
          <dd className="inline-icon">
            <BellOff size={15} aria-hidden="true" /> Desabilitados
          </dd>
        </div>
      </dl>
      <details className="technical-details batch-technical">
        <summary>Identificação técnica do corpus e da execução</summary>
        <dl className="code-list">
          {(
            [
              ["corpus_sha256", value.corpus_sha256],
              ["corpus.schema", corpus.schema],
              ["selection_policy", corpus.selection_policy],
              ["frozen_at", corpus.frozen_at],
              ["plan_sha256", value.plan_sha256],
              ["results_sha256", execution.results_sha256],
              ["results_schema", execution.results_schema],
              ["observed_at_utc", execution.observed_at_utc],
              ["producer_sha256", execution.producer_sha256],
              ...Object.entries(execution.methods).map(
                ([stage, method]) =>
                  [`method.${stage}`, method.join(" · ")] as const,
              ),
              [
                "presentation",
                `${value.presentation_version} · ${value.presentation_sha256}`,
              ],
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
      </details>
    </section>
  );
}

const stageTitles = {
  A05: "A05 · Classificação",
  A06: "A06 · Extração",
  A08: "A08 · Sumarização",
} as const;

function ExperimentComposition({ value }: { value: S51Overview }) {
  const summary = value.summary;
  const total = value.corpus.documents;
  const labels = summary.classification_labels;
  // O resumo persistido é uma contagem completa sobre todos os resultados:
  // rótulo ausente significa nenhuma ocorrência, não dado desconhecido.
  const label = (key: string) => labels[key] ?? 0;
  return (
    <>
      <div className="stats-grid s50-stats">
        <StatCard
          label="Documentos"
          value={total}
          note="corpus E23 congelado"
          icon={<FileText aria-hidden="true" />}
        />
        <StatCard
          label="Classificados como relevantes"
          value={label("relevant")}
          note={`de ${total} · ${label("abstained")} abstenções`}
          icon={<ScanSearch aria-hidden="true" />}
        />
        <StatCard
          label="Menções extraídas"
          value={summary.mentions}
          note={`${summary.candidate_events} eventos candidatos`}
          icon={<FlaskConical aria-hidden="true" />}
        />
        <StatCard
          label="Trechos de resumo"
          value={summary.summary_evidence_spans}
          note="spans literais selecionados por A08"
          icon={<Quote aria-hidden="true" />}
        />
        <StatCard
          label="Conteúdo redigido"
          value={value.availability.redacted}
          note="protegidos pelos direitos de exibição"
          icon={<EyeOff aria-hidden="true" />}
        />
      </div>
      <Panel
        title="Composição e estados operacionais"
        description="Denominadores do pacote C0 reaberto. Não são accuracy, precision, recall, F1 nem validação epidemiológica."
      >
        <div className="composition-grid">
          <CountDistribution
            label="Categoria documental"
            total={total}
            rows={categoryOrder.map((category) => ({
              label: categoryNames[category],
              code: category,
              count: value.corpus.categories[category] ?? 0,
            }))}
          />
          <CountDistribution
            label="Classificação A05"
            total={total}
            rows={[
              {
                label: "Relevante",
                code: "relevant",
                count: label("relevant"),
              },
              {
                label: "Irrelevante",
                code: "irrelevant",
                count: label("irrelevant"),
              },
              {
                label: "Abstenção",
                code: "abstained",
                count: label("abstained"),
              },
            ]}
          />
          {(["A05", "A06", "A08"] as const).map((stage) => (
            <CountDistribution
              key={stage}
              label={stageTitles[stage]}
              total={total}
              rows={Object.entries(summary.stage_denominators[stage]).map(
                ([code, count]) => ({
                  label: describeAgentStatus(code).label,
                  code,
                  count,
                }),
              )}
            />
          ))}
        </div>
        <p className="panel-footnote">
          Abstenção não é irrelevância. A06 e A08 só executam quando A05
          encaminha o documento como relevante; “não executada” não é falha.
          Zero eventos candidatos não comprova ausência epidemiológica de
          eventos.
        </p>
      </Panel>
    </>
  );
}

function StageCell({ item }: { item: S51Item }) {
  if (item.display_state === "REDACTED")
    return <span className="metadata">Protegido</span>;
  const a06 = item.stages.A06;
  const a08 = item.stages.A08;
  return (
    <span className="s51-stage-cell">
      <span>
        A06:{" "}
        {a06.mentions !== undefined
          ? `${a06.mentions} ${a06.mentions === 1 ? "menção" : "menções"}`
          : describeAgentStatus(a06.status).label.toLowerCase()}
      </span>
      <span>
        A08:{" "}
        {a08.summary_spans !== undefined
          ? `${a08.summary_spans} ${a08.summary_spans === 1 ? "trecho" : "trechos"}`
          : describeAgentStatus(a08.status).label.toLowerCase()}
      </span>
    </span>
  );
}

function DocumentRow({
  item,
  selected,
  open,
}: {
  item: S51Item;
  selected: boolean;
  open: (id: string) => void;
}) {
  const redacted = item.display_state === "REDACTED";
  return (
    <tr
      className={selected ? "is-selected" : undefined}
      aria-current={selected || undefined}
    >
      <td data-label="Documento">
        <strong className="s51-title">
          {item.title ?? "Título protegido pelos direitos de exibição"}
        </strong>
        <small>
          <span className="identifier">{item.candidate_id}</span> ·{" "}
          {categoryNames[item.category]} · fonte {item.source_id}
        </small>
        <span className="inline-icon display-tag">
          {redacted ? (
            <EyeOff size={14} aria-hidden="true" />
          ) : (
            <Eye size={14} aria-hidden="true" />
          )}
          {redacted ? "Redigido" : "Exibível"}
        </span>
        {selected && <span className="reading-tag">Em leitura</span>}
      </td>
      <td data-label="Classificação A05">
        {redacted ? (
          <StatusPill value={describeAgentStatus(item.stages.A05.status)} />
        ) : (
          <StatusPill value={classificationOf(item)} />
        )}
      </td>
      <td data-label="Extração e resumo">
        <StageCell item={item} />
      </td>
      <td data-label="Ação" className="action-cell">
        <button
          id={`s51-open-${item.query_identity}`}
          className={`button ${selected ? "" : "primary"}`}
          onClick={() => open(item.query_identity)}
          aria-label={`Abrir ${item.candidate_id}`}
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
  items: readonly S51Item[];
  selected: string | null;
  open: (id: string) => void;
}) {
  const [filters, setFilters] = useState<S51Filters>(emptyS51Filters);
  const visible = useMemo(
    () => items.filter((item) => matchesS51(item, filters)),
    [items, filters],
  );
  const active =
    filters.query.trim() !== "" ||
    filters.category !== "" ||
    filters.classification !== "" ||
    filters.display !== "";
  return (
    <Panel
      title="Documentos do corpus"
      description="Na ordem determinística da execução C0. Abra um documento para ler resultados e evidências."
      className="documents-panel"
    >
      <div
        className="s50-toolbar"
        role="search"
        aria-label="Filtrar documentos do corpus"
      >
        <label className="search-field">
          <Search size={16} aria-hidden="true" />
          <span className="sr-only">Buscar no corpus</span>
          <input
            type="search"
            value={filters.query}
            placeholder="Buscar título ou identificador"
            onChange={(event) =>
              setFilters({ ...filters, query: event.target.value })
            }
          />
        </label>
        <label>
          Categoria
          <select
            value={filters.category}
            onChange={(event) =>
              setFilters({
                ...filters,
                category: event.target.value as S51Filters["category"],
              })
            }
          >
            <option value="">Todas</option>
            {categoryOrder.map((category) => (
              <option key={category} value={category}>
                {categoryNames[category]}
              </option>
            ))}
          </select>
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
          Exibição
          <select
            value={filters.display}
            onChange={(event) =>
              setFilters({
                ...filters,
                display: event.target.value as S51Filters["display"],
              })
            }
          >
            <option value="">Todas</option>
            <option value="DISPLAYABLE">Exibível</option>
            <option value="REDACTED">Redigido</option>
          </select>
        </label>
        {active && (
          <button
            className="text-button"
            onClick={() => setFilters(emptyS51Filters)}
          >
            Limpar filtros
          </button>
        )}
      </div>
      <p className="results-caption" role="status">
        <span>
          Mostrando {visible.length} de {items.length}{" "}
          {items.length === 1 ? "documento" : "documentos"} do corpus
        </span>
        <span>Busca e filtros locais aos documentos carregados</span>
      </p>
      {visible.length === 0 ? (
        <EmptyState title="Nenhum documento corresponde aos filtros">
          Limpe os filtros para ver todos os documentos do corpus.
        </EmptyState>
      ) : (
        <div
          className="table-scroll"
          role="region"
          aria-label="Tabela de documentos do corpus E23"
          tabIndex={0}
        >
          <table className="data-table s50-table s51-table">
            <caption className="sr-only">
              Documentos do corpus E23 com categoria, classificação A05 e
              resultados A06/A08 da condição C0
            </caption>
            <thead>
              <tr>
                <th scope="col">Documento</th>
                <th scope="col">Classificação A05</th>
                <th scope="col">Extração e resumo</th>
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

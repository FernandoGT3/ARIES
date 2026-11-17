import { useEffect, useMemo, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  AlertOctagon,
  BellOff,
  Coins,
  Eye,
  EyeOff,
  FileSearch,
  FileText,
  FlaskConical,
  Quote,
  ScanSearch,
  Search,
  Timer,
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
import { s51Api, s51Binding } from "../services/api";
import type {
  S51AnyOverview,
  S51C1v2Overview,
  S51Condition,
  S51Item,
  S51Outcome,
  S51Overview,
  S51StageName,
} from "../services/s51-contracts";
import { s51OutcomeSchema } from "../services/s51-contracts";
import {
  classificationOptions,
  type ClassificationKind,
} from "../services/s50-presentation";
import {
  categoryNames,
  categoryOrder,
  classificationOf,
  conditionInfo,
  describeOutcome,
  emptyS51Filters,
  formatDuration,
  itemOutcome,
  matchesS51,
  type S51Filters,
} from "../services/s51-presentation";
import { A09Queue } from "./A09Queue";
import { S51Comparison } from "./S51Comparison";
import { S51Failure } from "./S51Failure";
import { S51DocumentView } from "./S51DocumentView";

type View = S51Condition | "COMPARE" | "A09";
const views: { value: View; name: string; description: string }[] = [
  {
    value: "C0",
    name: conditionInfo.C0.name,
    description: conditionInfo.C0.method,
  },
  {
    value: "C1-v2",
    name: conditionInfo["C1-v2"].name,
    description: conditionInfo["C1-v2"].method,
  },
  {
    value: "COMPARE",
    name: "Comparação C0 × C1-v2",
    description: "Concordâncias pareadas por documento, sem gold",
  },
  {
    value: "A09",
    name: "Priorização consultiva · A09",
    description:
      "Fila derivada de C0 e C1-v2; não é condição experimental nem risco",
  },
];

function ViewPicker({
  value,
  onChange,
}: {
  value: View;
  onChange: (next: View) => void;
}) {
  return (
    <fieldset className="source-picker s51-view-picker">
      <legend>Condição experimental</legend>
      <div className="source-options">
        {views.map((view) => (
          <label
            key={view.value}
            className={`source-option ${value === view.value ? "is-selected" : ""}`}
          >
            <input
              type="radio"
              name="s51-view"
              value={view.value}
              checked={value === view.value}
              onChange={() => onChange(view.value)}
            />
            <span>
              <strong>{view.name}</strong>
              <small>{view.description}</small>
            </span>
          </label>
        ))}
        <label className="source-option is-disabled">
          <input type="radio" name="s51-view" value="C1-v3" disabled />
          <span>
            <strong>C1-v3</strong>
            <small>
              Em desenvolvimento: sem resultados persistidos nem autorização de
              exibição.
            </small>
          </span>
        </label>
      </div>
    </fieldset>
  );
}

export function S51Experiments() {
  const [view, setView] = useState<View>("C0");
  const [selected, setSelected] = useState<string | null>(null);
  const restore = useRef<string | null>(null);
  const client = useQueryClient();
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
  function change(next: View, open: string | null = null) {
    if (next === view && open === selected) return;
    // Trocar de condição descarta consultas e dados S51/A09 em memória.
    void client.cancelQueries({ queryKey: ["s51"] });
    client.removeQueries({ queryKey: ["s51"] });
    void client.cancelQueries({ queryKey: ["a09"] });
    client.removeQueries({ queryKey: ["a09"] });
    restore.current = null;
    setSelected(open);
    setView(next);
  }
  function close() {
    restore.current = selected;
    setSelected(null);
  }
  return (
    <div className="s50-page s51-page">
      <PageHeader eyebrow="EXPERIMENTOS · S51" title="Experimentos">
        Consulte o corpus E23 e os resultados persistidos de cada condição
        experimental, e compare as condições documento a documento. A página
        apenas reabre e valida resultados existentes; nada é processado de novo.
      </PageHeader>
      <ViewPicker value={view} onChange={(next) => change(next)} />
      {view === "A09" ? (
        <A09Queue />
      ) : view === "COMPARE" ? (
        <S51Comparison open={(condition, id) => change(condition, id)} />
      ) : (
        <ConditionView
          key={view}
          condition={view}
          selected={selected}
          open={setSelected}
          close={close}
        />
      )}
    </div>
  );
}

function ConditionView({
  condition,
  selected,
  open,
  close,
}: {
  condition: S51Condition;
  selected: string | null;
  open: (id: string) => void;
  close: () => void;
}) {
  const overview = useQuery({
    queryKey: ["s51", condition, "overview"],
    queryFn: ({ signal }) => s51Api.overview(condition, signal),
  });
  const binding = overview.data ? s51Binding(overview.data) : null;
  const detail = useQuery({
    queryKey: [
      "s51",
      condition,
      binding?.corpus_sha256,
      binding?.execution_sha256,
      "document",
      selected,
    ],
    queryFn: ({ signal }) =>
      s51Api.document(condition, selected!, binding!, signal),
    enabled: selected !== null && binding !== null,
  });
  if (overview.isPending) return <LoadingState />;
  if (overview.isError)
    return (
      <S51Failure
        error={overview.error}
        retry={() => void overview.refetch()}
        subject={`Resultados ${conditionInfo[condition].short}`}
      />
    );
  const value = overview.data;
  return (
    <>
      {value.condition === "C0" ? (
        <C0Context value={value} />
      ) : (
        <C1v2Context value={value} />
      )}
      {value.condition === "C0" ? (
        <C0Composition value={value} />
      ) : (
        <C1v2Composition value={value} />
      )}
      {value.items.length === 0 ? (
        <Panel title="Documentos do corpus">
          <EmptyState title="A condição não retornou documentos">
            O pacote foi reaberto, mas não contém documentos.
          </EmptyState>
        </Panel>
      ) : (
        <DocumentList
          condition={value.condition}
          items={value.items}
          selected={selected}
          open={open}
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
  );
}

function TechnicalList({
  rows,
}: {
  rows: readonly (readonly [string, string])[];
}) {
  return (
    <dl className="code-list">
      {rows.map(([name, code]) => (
        <div key={name}>
          <dt>{name}</dt>
          <dd>
            <code>{code}</code>
          </dd>
        </div>
      ))}
    </dl>
  );
}

function ContextPills({ value }: { value: S51AnyOverview }) {
  return (
    <div className="pill-row">
      <StatusPill
        value={
          value.condition === "C0"
            ? {
                label: "Regras determinísticas",
                tone: "info",
                code: value.execution.provenance,
              }
            : {
                label: "Lote LLM selado e reaberto",
                tone: "info",
                code: value.execution.provenance,
              }
        }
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
  );
}

function C0Context({ value }: { value: S51Overview }) {
  const { corpus, execution } = value;
  return (
    <section className="batch-context" aria-labelledby="s51-context-title">
      <div className="batch-context-main">
        <p className="eyebrow">CORPUS E23 · CONDIÇÃO {value.condition}</p>
        <h2 id="s51-context-title">Baseline determinística por regras</h2>
        <ContextPills value={value} />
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
        <TechnicalList
          rows={[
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
          ]}
        />
      </details>
    </section>
  );
}

function C1v2Context({ value }: { value: S51C1v2Overview }) {
  const { corpus, execution } = value;
  return (
    <section className="batch-context" aria-labelledby="s51-context-title">
      <div className="batch-context-main">
        <p className="eyebrow">CORPUS E23 · CONDIÇÃO {value.condition}</p>
        <h2 id="s51-context-title">
          Modelo {execution.model} em sessões supervisionadas
        </h2>
        <ContextPills value={value} />
        <p className="batch-explain">
          Os mesmos {corpus.documents.toLocaleString("pt-BR")} documentos do
          E23, uma sessão privada por documento, temperatura 0 e sem retry ou
          fallback. “Válido” significa estruturalmente válido pelo contrato, não
          correto; rejeições e erros operacionais são resultados da condição,
          não respostas negativas.
        </p>
      </div>
      <dl className="batch-facts">
        <div>
          <dt>Lote</dt>
          <dd>
            {execution.batch_status === "COMPLETE"
              ? "Completo"
              : execution.batch_status}
          </dd>
        </div>
        <div>
          <dt>Sessões encerradas</dt>
          <dd>
            {execution.sessions_terminated} de {execution.sessions}
          </dd>
        </div>
        <div>
          <dt>Retentativas</dt>
          <dd>{execution.retry}</dd>
        </div>
        <div>
          <dt>Alertas</dt>
          <dd className="inline-icon">
            <BellOff size={15} aria-hidden="true" /> Desabilitados
          </dd>
        </div>
      </dl>
      <details className="technical-details batch-technical">
        <summary>Identificação técnica do corpus e do lote</summary>
        <TechnicalList
          rows={[
            ["corpus_sha256", value.corpus_sha256],
            ["selection_policy", corpus.selection_policy],
            ["manifest_sha256", value.manifest_sha256],
            ["producer_sha256", execution.producer_sha256],
            ["model_identity_sha256", execution.model_identity_sha256],
            ["execution_environment", execution.execution_environment],
            ["first_observed_at_utc", execution.first_observed_at_utc],
            ["last_observed_at_utc", execution.last_observed_at_utc],
            ...Object.entries(execution.methods).map(
              ([stage, method]) =>
                [`method.${stage}`, (method ?? []).join(" · ")] as const,
            ),
            [
              "presentation",
              `${value.presentation_version} · ${value.presentation_sha256}`,
            ],
          ]}
        />
      </details>
    </section>
  );
}

const stageTitles: Record<S51StageName, string> = {
  A05: "A05 · Classificação",
  A06: "A06 · Extração",
  A08: "A08 · Sumarização",
};

function C0Composition({ value }: { value: S51Overview }) {
  const summary = value.summary;
  const total = value.corpus.documents;
  // O resumo persistido é uma contagem completa sobre todos os resultados:
  // rótulo ausente significa nenhuma ocorrência, não dado desconhecido.
  const label = (key: string) => summary.classification_labels[key] ?? 0;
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
          <CategoryDistribution value={value} />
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
          {(["A06", "A08"] as const).map((stage) => (
            <OutcomeDistribution
              key={stage}
              stage={stage}
              total={total}
              counts={countOutcomes(value.items, stage)}
            />
          ))}
        </div>
        <p className="panel-footnote">
          Abstenção não é irrelevância. A06 e A08 só executam quando A05
          encaminha o documento como relevante; “não executado” não é falha.
          Zero eventos candidatos não comprova ausência epidemiológica de
          eventos.
        </p>
      </Panel>
    </>
  );
}

function countOutcomes(items: readonly S51Item[], stage: S51StageName) {
  const counts: Partial<Record<S51Outcome, number>> = {};
  for (const item of items) {
    const outcome = itemOutcome(item, stage);
    counts[outcome] = (counts[outcome] ?? 0) + 1;
  }
  return counts;
}

function CategoryDistribution({ value }: { value: S51AnyOverview }) {
  return (
    <CountDistribution
      label="Categoria documental"
      total={value.corpus.documents}
      rows={categoryOrder.map((category) => ({
        label: categoryNames[category],
        code: category,
        count: value.corpus.categories[category] ?? 0,
      }))}
    />
  );
}

function OutcomeDistribution({
  stage,
  total,
  counts,
}: {
  stage: S51StageName;
  total: number;
  counts: Partial<Record<S51Outcome, number>>;
}) {
  return (
    <CountDistribution
      label={`Desfecho ${stageTitles[stage]}`}
      total={total}
      rows={s51OutcomeSchema.options
        .filter((code) => (counts[code] ?? 0) > 0)
        .map((code) => ({
          label: describeOutcome(code).label,
          code,
          count: counts[code] ?? 0,
        }))}
    />
  );
}

function C1v2Composition({ value }: { value: S51C1v2Overview }) {
  const summary = value.summary;
  const total = value.corpus.documents;
  const label = (key: string) => summary.classification_labels[key] ?? 0;
  const outcomes = summary.outcomes;
  const valid = (stage: "A06" | "A08") =>
    (outcomes[stage].VALID ?? 0) + (outcomes[stage].VALID_EMPTY ?? 0);
  const executed = (stage: "A06" | "A08") =>
    valid(stage) +
    (outcomes[stage].REJECTED ?? 0) +
    (outcomes[stage].OPERATIONAL_ERROR ?? 0);
  const tokens = summary.tokens;
  return (
    <>
      <div className="stats-grid s50-stats">
        <StatCard
          label="Classificados como relevantes"
          value={label("relevant")}
          note={`de ${total} · ${label("irrelevant")} irrelevantes · ${outcomes.A05.OPERATIONAL_ERROR ?? 0} sem observação`}
          icon={<ScanSearch aria-hidden="true" />}
        />
        <StatCard
          label="A06 estruturalmente válidas"
          value={valid("A06")}
          note={`de ${executed("A06")} executadas · ${outcomes.A06.VALID_EMPTY ?? 0} vazias`}
          icon={<FlaskConical aria-hidden="true" />}
        />
        <StatCard
          label="A08 estruturalmente válidas"
          value={valid("A08")}
          note={`de ${executed("A08")} executadas · ${summary.summary_evidence_spans} trechos`}
          icon={<Quote aria-hidden="true" />}
        />
        <StatCard
          label="Respostas rejeitadas"
          value={summary.attempts.rejected}
          note={`de ${summary.attempts.total} tentativas · validade de contrato`}
          icon={<AlertOctagon aria-hidden="true" />}
        />
        <StatCard
          label="Conteúdo redigido"
          value={value.availability.redacted}
          note="protegidos pelos direitos de exibição"
          icon={<EyeOff aria-hidden="true" />}
        />
      </div>
      <Panel
        title="Desfechos por etapa"
        description="Contagens dos checkpoints selados. “Válido” é validade estrutural, não correção; não são métricas científicas."
      >
        <div className="composition-grid">
          <CategoryDistribution value={value} />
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
                label: "Sem observação (erro operacional)",
                code: "OPERATIONAL_ERROR",
                count: outcomes.A05.OPERATIONAL_ERROR ?? 0,
              },
            ]}
          />
          {(["A06", "A08"] as const).map((stage) => (
            <OutcomeDistribution
              key={stage}
              stage={stage}
              total={total}
              counts={outcomes[stage]}
            />
          ))}
        </div>
        <p className="panel-footnote">
          A06 e A08 só executam depois de uma etapa anterior válida. Rejeição
          significa que o modelo respondeu fora do contrato; não diz nada sobre
          o conteúdo do documento. Zero eventos candidatos não comprova ausência
          epidemiológica.
        </p>
      </Panel>
      <Panel
        title="Indicadores operacionais"
        description="Custos e tentativas do lote selado. Não indicam qualidade."
        className="s51-operations"
      >
        <dl className="s51-metric-grid">
          <div>
            <dt>
              <Activity size={15} aria-hidden="true" /> Tentativas
            </dt>
            <dd>{summary.attempts.total.toLocaleString("pt-BR")}</dd>
            <p>
              {summary.attempts.accepted} aceitas · {summary.attempts.rejected}{" "}
              rejeitadas · {summary.attempts.operational_error} com erro
              operacional sem envio
            </p>
          </div>
          <div>
            <dt>
              <Coins size={15} aria-hidden="true" /> Tokens de entrada enviados
            </dt>
            <dd>{tokens.prompt_sent.toLocaleString("pt-BR")}</dd>
            <p>
              {tokens.prompt_accepted.toLocaleString("pt-BR")} em respostas
              aceitas · {tokens.prompt_rejected.toLocaleString("pt-BR")} em
              rejeitadas · contagem exata do preflight
            </p>
          </div>
          <div>
            <dt>
              <Coins size={15} aria-hidden="true" /> Tokens de saída registrados
            </dt>
            <dd>{tokens.completion_recorded.toLocaleString("pt-BR")}</dd>
            <p>
              {tokens.output_usage_complete
                ? "Completo."
                : "Parcial: respostas rejeitadas não registraram usage."}{" "}
              Total registrado {tokens.total_recorded.toLocaleString("pt-BR")}.
            </p>
          </div>
          <div>
            <dt>
              <Timer size={15} aria-hidden="true" /> Inferência
            </dt>
            <dd>{formatDuration(summary.inference_seconds)}</dd>
            <p>
              Da partida do transporte ao desfecho, somado nas tentativas. Não
              inclui preparação nem o envelope das sessões.
            </p>
          </div>
        </dl>
      </Panel>
    </>
  );
}

function OutcomePill({ item, stage }: { item: S51Item; stage: S51StageName }) {
  const outcome = itemOutcome(item, stage);
  const value = item.stages[stage] as {
    mentions?: number;
    summary_spans?: number;
  };
  const count =
    outcome === "VALID" && stage === "A06" && value.mentions !== undefined
      ? ` · ${value.mentions} ${value.mentions === 1 ? "menção" : "menções"}`
      : outcome === "VALID" &&
          stage === "A08" &&
          value.summary_spans !== undefined
        ? ` · ${value.summary_spans} ${value.summary_spans === 1 ? "trecho" : "trechos"}`
        : "";
  const semantic = describeOutcome(outcome);
  return (
    <StatusPill
      value={{
        ...semantic,
        short: `${semantic.short ?? semantic.label}${count}`,
      }}
      compact
    />
  );
}

function A05Cell({ item }: { item: S51Item }) {
  const outcome = itemOutcome(item, "A05");
  if (item.display_state === "REDACTED" || outcome === "OPERATIONAL_ERROR")
    return <StatusPill value={describeOutcome(outcome)} compact />;
  return <StatusPill value={classificationOf(item)} />;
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
          {categoryNames[item.category]} · posição {item.rank}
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
      <td data-label="A05">
        <A05Cell item={item} />
      </td>
      <td data-label="A06">
        <OutcomePill item={item} stage="A06" />
      </td>
      <td data-label="A08">
        <OutcomePill item={item} stage="A08" />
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
  condition,
  items,
  selected,
  open,
}: {
  condition: S51Condition;
  items: readonly S51Item[];
  selected: string | null;
  open: (id: string) => void;
}) {
  const [filters, setFilters] = useState<S51Filters>(emptyS51Filters);
  const visible = useMemo(
    () => items.filter((item) => matchesS51(item, filters)),
    [items, filters],
  );
  const outcomes = useMemo(
    () =>
      s51OutcomeSchema.options.filter((code) =>
        items.some((item) =>
          (["A06", "A08"] as const).some(
            (stage) => itemOutcome(item, stage) === code,
          ),
        ),
      ),
    [items],
  );
  const active =
    filters.query.trim() !== "" ||
    filters.category !== "" ||
    filters.classification !== "" ||
    filters.outcome !== "" ||
    filters.display !== "";
  return (
    <Panel
      title="Documentos do corpus"
      description={`Na ordem da execução ${conditionInfo[condition].short}. Abra um documento para ler resultados, evidências e indicadores.`}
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
          Desfecho A06/A08
          <select
            value={filters.outcome}
            onChange={(event) =>
              setFilters({
                ...filters,
                outcome: event.target.value as S51Filters["outcome"],
              })
            }
          >
            <option value="">Todos</option>
            {outcomes.map((code) => (
              <option key={code} value={code}>
                {describeOutcome(code).label}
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
              Documentos do corpus E23 com o desfecho de A05, A06 e A08 na
              condição {conditionInfo[condition].short}
            </caption>
            <thead>
              <tr>
                <th scope="col">Documento</th>
                <th scope="col">A05</th>
                <th scope="col">A06</th>
                <th scope="col">A08</th>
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

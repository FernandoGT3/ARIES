import { useId, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useSearchParams } from "react-router-dom";
import { useOverview, useSource } from "../app/context";
import {
  InvestigationFilters,
  initialFilters,
  matchesItem,
} from "../components/InvestigationFilters";
import { EvidenceView } from "../components/EvidenceView";
import {
  Badge,
  DocumentLink,
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  Panel,
} from "../components/ui";
import { evidenceStages, type Item } from "../services/contracts";
import {
  describeCategory,
  describeEventType,
  describeSpanField,
} from "../services/s50-presentation";
import {
  DOCUMENT_PAGE_SIZE,
  EVIDENCE_PAGE_SIZE,
  loadDocuments,
  loadEvidence,
} from "../services/exploration";

function EvidenceBatch({ items }: { items: Item[] }) {
  const { kind } = useSource();
  const [enabled, setEnabled] = useState(false);
  const query = useQuery({
    queryKey: [kind, "evidence-documents", items.map((i) => i.query_identity)],
    queryFn: ({ signal }) => loadDocuments(kind, items, signal),
    enabled,
  });
  return (
    <Panel
      title="Consultar evidências deste lote"
      description="Até três documentos por lote. Carregue as referências e depois os trechos; nenhuma análise é executada."
    >
      {!enabled ? (
        <button className="button" onClick={() => setEnabled(true)}>
          Carregar referências
        </button>
      ) : query.isError ? (
        <ErrorState error={query.error} retry={() => void query.refetch()} />
      ) : query.isFetching || !query.data ? (
        <LoadingState />
      ) : (
        <EvidencePages key={query.dataUpdatedAt} rows={query.data} />
      )}
    </Panel>
  );
}
/** Rótulos das etapas de evidência S38; o código fica visível no trecho. */
const evidenceStageLabels: Record<string, string> = {
  classification: "Classificação",
  mentions: "Menção",
  events: "Evento candidato",
  summarization: "Resumo extrativo",
};
/** Categoria traduzida pelo mesmo vocabulário de extração do S50, ou null. */
function categoryLabel(stage: string, category: string) {
  if (category === stage) return null;
  return stage === "events"
    ? (describeEventType(category) ?? category)
    : (describeCategory(category) ?? category);
}
function EvidencePages({
  rows,
}: {
  rows: Awaited<ReturnType<typeof loadDocuments>>;
}) {
  const [stage, setStage] = useState("");
  const [category, setCategory] = useState("");
  const [page, setPage] = useState(0);
  const filtered = rows.filter(
    (r) =>
      (!stage || r.stage === stage) && (!category || r.category === category),
  );
  const shown = filtered.slice(
    page * EVIDENCE_PAGE_SIZE,
    (page + 1) * EVIDENCE_PAGE_SIZE,
  );
  return (
    <>
      <div className="investigation-filters">
        <label>
          Etapa da evidência
          <select
            value={stage}
            onChange={(e) => {
              setStage(e.target.value);
              setPage(0);
            }}
          >
            <option value="">Todas</option>
            {evidenceStages.map((s) => (
              <option key={s} value={s}>
                {evidenceStageLabels[s] ?? s}
              </option>
            ))}
          </select>
        </label>
        <label>
          Categoria da evidência
          <select
            value={category}
            onChange={(e) => {
              setCategory(e.target.value);
              setPage(0);
            }}
          >
            <option value="">Todas</option>
            {[...new Set(rows.map((r) => r.category))].map((c) => {
              const stageOf = rows.find((r) => r.category === c)?.stage ?? "";
              return (
                <option key={c} value={c}>
                  {categoryLabel(stageOf, c) ?? evidenceStageLabels[c] ?? c}
                </option>
              );
            })}
          </select>
        </label>
      </div>
      <p role="status">
        {filtered.length} referências neste lote de documentos. Filtros de
        etapa/categoria abrangem somente este lote.
      </p>
      {!filtered.length ? (
        <EmptyState title="Nenhuma evidência disponível neste recorte">
          Ausência de evidência consultável não é um resultado negativo
          científico.
        </EmptyState>
      ) : (
        <>
          <Pager
            page={page}
            total={filtered.length}
            size={EVIDENCE_PAGE_SIZE}
            onChange={setPage}
            label="trechos"
          />
          <LiteralPage key={`${stage}:${category}:${page}`} rows={shown} />
        </>
      )}
    </>
  );
}
function LiteralPage({
  rows,
}: {
  rows: Awaited<ReturnType<typeof loadDocuments>>;
}) {
  const { kind } = useSource();
  const [enabled, setEnabled] = useState(false);
  const inspector = useRef<HTMLElement>(null);
  const triggers = useRef(new Map<number, HTMLButtonElement>());
  const inspectorId = useId();
  const [selection, setSelection] = useState<number | null>(null);
  const [search, setSearch] = useState("");
  const query = useQuery({
    queryKey: [
      kind,
      "evidence-literals",
      rows.map((r) => [r.identity, r.stage, r.index]),
    ],
    queryFn: ({ signal }) => loadEvidence(kind, rows, signal),
    enabled,
  });
  if (!enabled)
    return (
      <button className="button" onClick={() => setEnabled(true)}>
        Carregar até {EVIDENCE_PAGE_SIZE} trechos ({rows.length} nesta página)
      </button>
    );
  if (query.isError)
    return (
      <ErrorState error={query.error} retry={() => void query.refetch()} />
    );
  if (query.isFetching || !query.data) return <LoadingState />;
  const selected = selection === null ? undefined : query.data[selection];
  const filtered = query.data
    .map((row, index) => ({ ...row, index }))
    .filter((r) =>
      r.evidence.text.toLocaleLowerCase().includes(search.toLocaleLowerCase()),
    );
  return (
    <>
      <label className="literal-search">
        Buscar nos trechos desta página
        <input
          type="search"
          value={search}
          onChange={(e) => {
            setSearch(e.target.value);
            setSelection(null);
          }}
        />
      </label>
      <p role="status">{filtered.length} trechos exibidos nesta página</p>
      <div className="investigation-grid">
        <div className="evidence-list">
          {filtered.map(({ ref, evidence, index }) => (
            <article
              className="evidence-card"
              key={`${ref.identity}:${ref.stage}:${ref.index}`}
            >
              <header className="evidence-card-head">
                <span className="detail-meta">
                  <Badge>{evidenceStageLabels[ref.stage] ?? ref.stage}</Badge>
                  {categoryLabel(ref.stage, ref.category) && (
                    <Badge tone="teal">
                      {categoryLabel(ref.stage, ref.category)}
                    </Badge>
                  )}
                </span>
                <span className="evidence-card-source">
                  <DocumentLink identity={ref.identity}>
                    {ref.document.document_id} · {ref.document.document_version}
                  </DocumentLink>
                  <span className="metadata">
                    {ref.document.source.source_name} · etapa concluída
                  </span>
                </span>
              </header>
              <blockquote>{evidence.text}</blockquote>
              <footer className="evidence-card-foot">
                <p className="metadata">
                  {describeSpanField(evidence.evidence.field)} [
                  {evidence.evidence.start}, {evidence.evidence.end}){" "}
                  <code className="inline-code">
                    {ref.stage}
                    {ref.category !== ref.stage ? ` · ${ref.category}` : ""}
                  </code>
                </p>
                <button
                  className="button"
                  aria-pressed={selection === index}
                  aria-controls={inspectorId}
                  ref={(element) => {
                    if (element) triggers.current.set(index, element);
                    else triggers.current.delete(index);
                  }}
                  onClick={() => {
                    setSelection(index);
                    inspector.current?.focus();
                    inspector.current?.scrollIntoView?.({ block: "start" });
                  }}
                >
                  Inspecionar trecho {index + 1}
                </button>
              </footer>
            </article>
          ))}
          {!filtered.length && (
            <EmptyState title="Nenhum trecho para esta busca" />
          )}
        </div>
        <section
          className="evidence-inspector"
          aria-label="Detalhes da evidência"
          ref={inspector}
          id={inspectorId}
          tabIndex={-1}
        >
          {selected ? (
            <>
              <button
                className="text-button"
                onClick={() => {
                  if (selection !== null)
                    triggers.current.get(selection)?.focus();
                }}
              >
                Voltar ao trecho selecionado
              </button>
              <EvidenceView data={selected.evidence} />
              <p className="technical">
                Referência do resultado:{" "}
                {selected.ref.resultHash ?? "Indisponível"}
              </p>
              <p className="metadata">
                Motivo de classificação:{" "}
                {selected.ref.document.stages.classification.result
                  ?.reason_code ? (
                  <code className="inline-code">
                    {
                      selected.ref.document.stages.classification.result
                        .reason_code
                    }
                  </code>
                ) : (
                  "Indisponível"
                )}
              </p>
              <button className="button" onClick={() => void query.refetch()}>
                Revalidar esta página
              </button>
            </>
          ) : (
            <EmptyState title="Escolha um trecho">
              Inspecione coordenadas, qualificadores e vínculos com o resultado
              original.
            </EmptyState>
          )}
        </section>
      </div>
    </>
  );
}
export function Pager({
  page,
  total,
  size,
  onChange,
  label,
}: {
  page: number;
  total: number;
  size: number;
  onChange: (n: number) => void;
  label: string;
}) {
  return (
    <nav className="pager" aria-label={`Paginação de ${label}`}>
      <button
        className="button"
        disabled={page === 0}
        onClick={() => onChange(page - 1)}
      >
        Anterior · {label}
      </button>
      <span role="status">
        Página {page + 1} de {Math.max(1, Math.ceil(total / size))}
        <small className="pager-range">
          {total ? page * size + 1 : 0}–{Math.min((page + 1) * size, total)} de{" "}
          {total} {label}
        </small>
      </span>
      <button
        className="button"
        disabled={(page + 1) * size >= total}
        onClick={() => onChange(page + 1)}
      >
        Próxima · {label}
      </button>
    </nav>
  );
}
export function EvidenceExplorer() {
  const query = useOverview();
  const [params] = useSearchParams();
  const [filters, setFilters] = useState({
    ...initialFilters,
    document: params.get("document") ?? "",
  });
  const [page, setPage] = useState(0);
  const items = query.data?.items.filter((i) => matchesItem(i, filters)) ?? [];
  const shown = items.slice(
    page * DOCUMENT_PAGE_SIZE,
    (page + 1) * DOCUMENT_PAGE_SIZE,
  );
  return (
    <>
      <PageHeader eyebrow="EXPLORAÇÃO TRANSVERSAL" title="Evidências">
        Trechos literais, referências e qualificadores. Consulta local, sem
        produção de novas análises.
      </PageHeader>
      {query.isError ? (
        <ErrorState error={query.error} retry={() => void query.refetch()} />
      ) : query.isFetching || !query.data ? (
        <LoadingState />
      ) : (
        <>
          <InvestigationFilters
            items={query.data.items}
            value={filters}
            onChange={(value) => {
              setFilters(value);
              setPage(0);
            }}
          />
          <p role="status">
            {items.length} de {query.data.items.length} documentos no recorte
          </p>
          {!shown.length ? (
            <EmptyState title="Nenhum documento para estes filtros" />
          ) : (
            <>
              <Pager
                page={page}
                total={items.length}
                size={DOCUMENT_PAGE_SIZE}
                onChange={setPage}
                label="documentos"
              />
              <p className="metadata">
                Neste lote:{" "}
                {shown
                  .map((i) => `${i.document_id} · ${i.document_version}`)
                  .join("; ")}
              </p>
              <EvidenceBatch
                key={`${JSON.stringify(filters)}:${page}`}
                items={shown}
              />
            </>
          )}
        </>
      )}
    </>
  );
}

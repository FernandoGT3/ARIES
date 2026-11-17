import { useEffect, useMemo, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  ArrowUpRight,
  Ban,
  CircleCheck,
  CircleX,
  EyeOff,
  FileSearch,
  Info,
  Quote,
  Search,
  ShieldCheck,
} from "lucide-react";
import {
  EmptyState,
  ErrorState,
  LoadingState,
  Panel,
  StatusPill,
} from "../components/ui";
import { s51Api } from "../services/api";
import { safeUrl } from "../services/contracts";
import {
  s51C1v3Conditions,
  s51C1v3Variants,
  type S51C1v3Condition,
  type S51C1v3ConditionDetail,
  type S51C1v3Document,
  type S51C1v3Item,
  type S51C1v3Overview,
  type S51Category,
  type S51QvDocument,
} from "../services/s51-contracts";
import {
  describeCategory,
  describeQualifier,
  describeSpanField,
} from "../services/s50-presentation";
import {
  c1v3ConditionNames,
  categoryNames,
  categoryOrder,
  criterionText,
  describeC1v3A06,
  describeC1v3A08,
  describeDisplayReason,
  describeOutcome,
  describeQvClass,
  describeStageReason,
} from "../services/s51-presentation";
import { EvidenceButton, PreparedText } from "./S51DocumentView";
import { S51Failure } from "./S51Failure";

const exploratory = {
  label: "Q-v2: avaliação automatizada exploratória, não gold",
  tone: "attention" as const,
  code: "EXPLORATORY_AUTOMATED_JUDGE_NOT_GOLD",
};
const percent = new Intl.NumberFormat("pt-BR", {
  style: "percent",
  maximumFractionDigits: 0,
});
function reducedMotion() {
  return window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
}

export function S51C1v3View() {
  const [selected, setSelected] = useState<string | null>(null);
  const restore = useRef<string | null>(null);
  const client = useQueryClient();
  const overview = useQuery({
    queryKey: ["s51", "C1-v3", "overview"],
    queryFn: ({ signal }) => s51Api.c1v3Overview(signal),
  });
  const binding = overview.data
    ? {
        corpus_sha256: overview.data.corpus_sha256,
        closure_sha256: overview.data.closure_sha256,
      }
    : null;
  const detail = useQuery({
    queryKey: [
      "s51",
      "C1-v3",
      binding?.corpus_sha256,
      binding?.closure_sha256,
      "document",
      selected,
    ],
    queryFn: ({ signal }) => s51Api.c1v3Document(selected!, binding!, signal),
    enabled: selected !== null && binding !== null,
  });
  useEffect(
    () => () => void client.cancelQueries({ queryKey: ["s51"] }),
    [client],
  );
  useEffect(() => {
    if (selected !== null || restore.current === null) return;
    document.getElementById(`s51-v3-open-${restore.current}`)?.focus();
    restore.current = null;
  }, [selected]);
  if (overview.isPending) return <LoadingState />;
  if (overview.isError)
    return (
      <S51Failure
        error={overview.error}
        retry={() => void overview.refetch()}
        subject="Resultados C1-v3"
      />
    );
  const value = overview.data;
  return (
    <>
      <Conclusion value={value} />
      <Criteria value={value} />
      <Design value={value} />
      <DocumentList
        items={value.items}
        selected={selected}
        open={setSelected}
      />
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
          <C1v3DocumentView
            key={detail.data.query_identity}
            value={detail.data}
            close={() => {
              restore.current = selected;
              setSelected(null);
            }}
          />
        ))}
    </>
  );
}

function Conclusion({ value }: { value: S51C1v3Overview }) {
  const c = value.conclusion;
  return (
    <section
      className="batch-context s51-conclusion"
      aria-labelledby="s51-v3-conclusion"
    >
      <div className="batch-context-main">
        <p className="eyebrow">C1-V3 · RODADA R1 ENCERRADA SOB O E1 V1</p>
        <h2 id="s51-v3-conclusion">
          Nenhuma configuração satisfez todos os critérios pré-registrados
        </h2>
        <div className="pill-row">
          <StatusPill
            value={{
              label: "Sem configuração selecionada",
              tone: "attention",
              code: c.outcome,
            }}
            showCode
          />
          <StatusPill
            value={{ label: "selected = null", tone: "neutral", code: null }}
          />
          <StatusPill value={exploratory} />
          <StatusPill
            value={{
              label: "Avaliação científica não realizada",
              tone: "attention",
              code: c.scientific_evaluation,
            }}
          />
        </div>
        <p className="batch-explain">
          Percorrendo a ordem congelada ({c.selection_order.join(" → ")}),
          nenhuma variante atendeu ao mesmo tempo H0, C1, C2 e C3. A C1-v3 é
          relatada como não bem-sucedida no E23. Nenhuma variante é vencedora,
          nem a que tem mais menções ou resumos utilizáveis. A rodada r2 não é
          executável sob o E1 v1, e as {c.unused_calls} chamadas e{" "}
          {c.unused_slots} vagas restantes não são realocadas.
        </p>
        <p className="notice s51-caveat" role="note">
          <Info size={16} aria-hidden="true" />
          <span>
            Não é uma execução sobre os 23 documentos: o A06 rodou em P13 (
            {value.design.a06_calls} chamadas), o A08 em{" "}
            {value.design.a08_pairs} pares e a A08-iso em P7 (
            {value.design.a08_iso_calls}), com quatro variantes de validação
            sobre as mesmas respostas.
          </span>
        </p>
      </div>
      <dl className="batch-facts">
        <div>
          <dt>Rodada r2</dt>
          <dd>Não executável</dd>
        </div>
        <div>
          <dt>Piora pareada A08-iso</dt>
          <dd>{c.a08_iso_no_paired_worsening ? "Não" : "Sim (viola C3)"}</dd>
        </div>
      </dl>
    </section>
  );
}

function Verdict({ ok, label }: { ok: boolean; label: string }) {
  return (
    <span
      className={`s51-verdict ${ok ? "is-pass" : "is-fail"}`}
      aria-label={`${label}: ${ok ? "atende" : "não atende"}`}
    >
      {ok ? (
        <CircleCheck size={15} aria-hidden="true" />
      ) : (
        <CircleX size={15} aria-hidden="true" />
      )}
      {ok ? "Atende" : "Não atende"}
    </span>
  );
}

function Criteria({ value }: { value: S51C1v3Overview }) {
  const keys = ["gates_h0", "C1", "C2", "C3"] as const;
  const counts = value.reference !== null;
  return (
    <Panel
      title="Critérios pré-registrados por variante"
      description="Resultado oficial do fechamento selado, na ordem congelada de preferência. Elegível significa apto a participar da seleção, não aprovado."
    >
      <div
        className="table-scroll"
        role="region"
        aria-label="Critérios por variante"
        tabIndex={0}
      >
        <table className="data-table s50-table s51-criteria">
          <caption className="sr-only">
            Critérios H0, C1, C2 e C3 por variante da C1-v3
          </caption>
          <thead>
            <tr>
              <th scope="col">Variante</th>
              {keys.map((key) => (
                <th scope="col" key={key}>
                  {key === "gates_h0" ? "H0" : key}
                </th>
              ))}
              {counts && (
                <>
                  <th scope="col">Informativos</th>
                  <th scope="col">Resumos utilizáveis</th>
                  <th scope="col">Menções</th>
                </>
              )}
            </tr>
          </thead>
          <tbody>
            {value.conclusion.selection_order.map((variant) => {
              const row = value.criteria[variant];
              return (
                <tr key={variant}>
                  <td data-label="Variante">
                    <strong>{variant}</strong>
                    <small>
                      {row.eligible ? "Elegível" : "Inelegível"} ·{" "}
                      {row.evaluable ? "avaliável" : "não avaliável"}
                    </small>
                  </td>
                  {keys.map((key) => (
                    <td key={key} data-label={key === "gates_h0" ? "H0" : key}>
                      <Verdict ok={row[key]} label={criterionText[key]!} />
                    </td>
                  ))}
                  {counts && (
                    <>
                      <td data-label="Informativos">
                        {row.informative_documents} de 13
                      </td>
                      <td data-label="Resumos utilizáveis">
                        {row.usable_summaries} de 13
                      </td>
                      <td data-label="Menções">{row.n_mentions}</td>
                    </>
                  )}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <dl className="s51-fact-list">
        {keys.map((key) => (
          <div key={key}>
            <dt>{criterionText[key]}</dt>
            <dd>
              {key === "gates_h0"
                ? "Nenhuma variante viola os invariantes de integridade."
                : key === "C1"
                  ? "SEM_FUNDAMENTO = 0, inclusive em eventos. Em P e P+V2 é atendido por vacuidade (nenhuma menção), o que não indica qualidade."
                  : key === "C2"
                    ? `Mais documentos informativos que a C1-v2${value.reference ? ` (${value.reference.informative_documents})` : ""}.`
                    : `Zero afirmação não sustentada, resumos utilizáveis ≥ C1-v2${value.reference ? ` (${value.reference.usable_summaries})` : ""} e nenhuma piora pareada na A08-iso.`}
            </dd>
          </div>
        ))}
      </dl>
      {!counts && (
        <p className="panel-footnote">
          Há documentos redigidos: as contagens oficiais ficam ocultas para que
          nada se deduza por subtração; os veredictos continuam visíveis.
        </p>
      )}
    </Panel>
  );
}

function Design({ value }: { value: S51C1v3Overview }) {
  const d = value.design;
  const v = value.verification;
  return (
    <div className="detail-columns s51-compare-columns">
      <Panel
        title="Desenho e execução"
        description="Populações fixadas antes da execução; denominadores diferentes."
      >
        <dl className="s51-fact-list">
          <div>
            <dt>P13 · encaminhados ao A06 pela C1-v2</dt>
            <dd>{d.populations.P13.map((r) => `r${r}`).join(", ")}</dd>
          </div>
          <div>
            <dt>P10 · P13 ∩ encaminhados pelo C0</dt>
            <dd>{d.populations.P10.map((r) => `r${r}`).join(", ")}</dd>
          </div>
          <div>
            <dt>P7 · A06 aceito na C1-v2 (A08-iso)</dt>
            <dd>{d.populations.P7.map((r) => `r${r}`).join(", ")}</dd>
          </div>
          <div>
            <dt>Variantes sobre as mesmas respostas</dt>
            <dd>{d.variants.join(" · ")}</dd>
          </div>
          <div>
            <dt>Chamadas</dt>
            <dd>
              A06 {d.a06_calls} · A08 {d.a08_pairs} pares · A08-iso{" "}
              {d.a08_iso_calls} · total {d.calls}
            </dd>
          </div>
          <div>
            <dt>Modelo e prompts</dt>
            <dd>
              {d.model} ·{" "}
              <code className="inline-code">{d.prompts.join(", ")}</code>
            </dd>
          </div>
        </dl>
      </Panel>
      <Panel
        title="Verificação e avaliação"
        description="O conteúdo só aparece quando reproduz o hash selado."
      >
        <p className="inline-icon">
          <ShieldCheck size={16} aria-hidden="true" /> Conteúdo reproduzido
          pelos validadores congelados: {v.content_verified} de{" "}
          {v.content_total} documento × condição
          {v.content_total
            ? ` (${percent.format(v.content_verified / v.content_total)})`
            : ""}
          .
        </p>
        {!v.software && (
          <p className="notice redaction-notice" role="note">
            <Ban size={16} aria-hidden="true" />
            <span>
              Instrumentos divergentes ({v.reconstruction_reason}): somente o
              desfecho estrutural é exibido.
            </span>
          </p>
        )}
        <dl className="s51-fact-list">
          <div>
            <dt>Avaliação Q-v2</dt>
            <dd>
              <StatusPill value={exploratory} />
            </dd>
          </div>
          <div>
            <dt>Avaliador</dt>
            <dd>
              {value.evaluator.model} · {value.evaluator.surface} · lotes{" "}
              {Object.entries(value.evaluator.batches)
                .map(([k, n]) => `${k} ${n}`)
                .join(", ")}
            </dd>
          </div>
          <div>
            <dt>Incidentes registrados</dt>
            <dd>
              {value.incidents.length
                ? value.incidents
                    .map((i) => `${i.reason ?? "—"} (${i.scope ?? "—"})`)
                    .join(" · ")
                : "Nenhum"}
            </dd>
          </div>
        </dl>
      </Panel>
    </div>
  );
}

function ConditionCell({
  item,
  name,
}: {
  item: S51C1v3Item;
  name: S51C1v3Condition;
}) {
  const c = item.conditions[name];
  if (!c) return <span className="metadata">—</span>;
  return (
    <span className="s51-pair-pills s51-stack">
      {c.a06_status !== undefined && (
        <StatusPill
          value={{
            ...describeC1v3A06(c.a06_status, c.upstream_kind),
            short: `A06 ${describeC1v3A06(c.a06_status, c.upstream_kind).short ?? describeC1v3A06(c.a06_status, c.upstream_kind).label}`,
          }}
          compact
        />
      )}
      <StatusPill
        value={{
          ...describeC1v3A08(c.a08_status, c.summary_status),
          short: `A08 ${describeC1v3A08(c.a08_status, c.summary_status).short ?? describeC1v3A08(c.a08_status, c.summary_status).label}`,
        }}
        compact
      />
    </span>
  );
}

function DocumentList({
  items,
  selected,
  open,
}: {
  items: readonly S51C1v3Item[];
  selected: string | null;
  open: (id: string) => void;
}) {
  const [category, setCategory] = useState<S51Category | "">("");
  const [population, setPopulation] = useState<"" | "P10" | "P7">("");
  const [query, setQuery] = useState("");
  const visible = useMemo(() => {
    const needle = query.trim().toLocaleLowerCase("pt-BR");
    return items.filter(
      (item) =>
        (!category || item.category === category) &&
        (!population || item.populations.includes(population)) &&
        (!needle ||
          [item.candidate_id, item.title ?? ""].some((v) =>
            v.toLocaleLowerCase("pt-BR").includes(needle),
          )),
    );
  }, [items, category, population, query]);
  const active = category !== "" || population !== "" || query.trim() !== "";
  return (
    <Panel
      title="Documentos de P13 por variante"
      description="Desfechos selados A06/A08 em cada variante e na A08-iso. Abra um documento para ler o conteúdo aceito e a avaliação Q-v2."
      className="documents-panel"
    >
      <div
        className="s50-toolbar"
        role="search"
        aria-label="Filtrar documentos C1-v3"
      >
        <label className="search-field">
          <Search size={16} aria-hidden="true" />
          <span className="sr-only">Buscar em P13</span>
          <input
            type="search"
            value={query}
            placeholder="Buscar título ou identificador"
            onChange={(event) => setQuery(event.target.value)}
          />
        </label>
        <label>
          Categoria
          <select
            value={category}
            onChange={(event) =>
              setCategory(event.target.value as S51Category | "")
            }
          >
            <option value="">Todas</option>
            {categoryOrder.map((code) => (
              <option key={code} value={code}>
                {categoryNames[code]}
              </option>
            ))}
          </select>
        </label>
        <label>
          População
          <select
            value={population}
            onChange={(event) =>
              setPopulation(event.target.value as "" | "P10" | "P7")
            }
          >
            <option value="">P13 (todos)</option>
            <option value="P10">P10</option>
            <option value="P7">P7 (A08-iso)</option>
          </select>
        </label>
        {active && (
          <button
            className="text-button"
            onClick={() => {
              setCategory("");
              setPopulation("");
              setQuery("");
            }}
          >
            Limpar filtros
          </button>
        )}
      </div>
      <p className="results-caption" role="status">
        <span>
          Mostrando {visible.length} de {items.length} documentos de P13
        </span>
        <span>Filtros locais aos documentos carregados</span>
      </p>
      {visible.length === 0 ? (
        <EmptyState title="Nenhum documento corresponde aos filtros">
          Limpe os filtros para ver os 13 documentos.
        </EmptyState>
      ) : (
        <div
          className="table-scroll"
          role="region"
          aria-label="Tabela de documentos C1-v3"
          tabIndex={0}
        >
          <table className="data-table s50-table s51-c1v3-table">
            <caption className="sr-only">
              Desfechos A06 e A08 de cada documento de P13 nas quatro variantes
              e na A08-iso
            </caption>
            <thead>
              <tr>
                <th scope="col">Documento</th>
                {s51C1v3Variants.map((variant) => (
                  <th scope="col" key={variant}>
                    {variant}
                  </th>
                ))}
                <th scope="col">A08-iso</th>
                <th scope="col">
                  <span className="sr-only">Ação</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {visible.map((item) => {
                const isSelected = item.query_identity === selected;
                return (
                  <tr
                    key={item.query_identity}
                    className={isSelected ? "is-selected" : undefined}
                    aria-current={isSelected || undefined}
                  >
                    <td data-label="Documento">
                      <strong className="s51-title">
                        {item.title ??
                          "Título protegido pelos direitos de exibição"}
                      </strong>
                      <small>
                        <span className="identifier">{item.candidate_id}</span>{" "}
                        · {categoryNames[item.category]} · r{item.rank} ·{" "}
                        {item.populations.join(" ")}
                      </small>
                      {item.display_state === "REDACTED" && (
                        <span className="inline-icon display-tag">
                          <EyeOff size={14} aria-hidden="true" /> Redigido
                        </span>
                      )}
                    </td>
                    {s51C1v3Variants.map((variant) => (
                      <td key={variant} data-label={variant}>
                        <ConditionCell item={item} name={`P·r1:${variant}`} />
                      </td>
                    ))}
                    <td data-label="A08-iso">
                      <ConditionCell item={item} name="A08-iso" />
                    </td>
                    <td data-label="Ação" className="action-cell">
                      <button
                        id={`s51-v3-open-${item.query_identity}`}
                        className={`button ${isSelected ? "" : "primary"}`}
                        onClick={() => open(item.query_identity)}
                        aria-label={`Abrir ${item.candidate_id} na C1-v3`}
                      >
                        <FileSearch size={16} aria-hidden="true" />
                        {isSelected ? "Aberto" : "Abrir"}
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </Panel>
  );
}

function QvCard({
  value,
  title,
}: {
  value: S51QvDocument | null;
  title: string;
}) {
  if (!value)
    return <p className="metadata">Sem avaliação Q-v2 para esta condição.</p>;
  const klass = describeQvClass(value.a06_class);
  return (
    <div className="s51-qv-card" aria-label={title}>
      <StatusPill value={exploratory} />
      <dl className="s51-operation-facts">
        <div>
          <dt>Classe A06</dt>
          <dd>{klass ? <StatusPill value={klass} /> : "Não se aplica"}</dd>
        </div>
        <div>
          <dt>Menções corretas</dt>
          <dd>
            {value.verdicts.CORRETA ?? 0} de {value.mentions ?? 0}
          </dd>
        </div>
        <div>
          <dt>Eventos sustentados / sem fundamento</dt>
          <dd>
            {value.event_verdicts.SUSTENTADO ?? 0} /{" "}
            {value.event_verdicts.SEM_FUNDAMENTO ?? 0}
          </dd>
        </div>
        <div>
          <dt>Itens centrais cobertos</dt>
          <dd>
            {value.central_items_recovered} de {value.central_items ?? "—"}
          </dd>
        </div>
        {value.a08 && (
          <>
            <div>
              <dt>Resumo utilizável</dt>
              <dd>{value.a08.usable ? "Sim" : "Não"}</dd>
            </div>
            <div>
              <dt>Afirmações não sustentadas</dt>
              <dd>{value.a08.unsupported_claims ?? "—"}</dd>
            </div>
            <div>
              <dt>Unidades essenciais (literal)</dt>
              <dd>
                {value.a08.essential_literal_coverage ?? "—"} de{" "}
                {value.a08.essential_units ?? "—"}
              </dd>
            </div>
          </>
        )}
      </dl>
    </div>
  );
}

function C1v3DocumentView({
  value,
  close,
}: {
  value: S51C1v3Document;
  close: () => void;
}) {
  const doc = value.document;
  const available = s51C1v3Conditions.filter((name) => doc.conditions[name]);
  const [condition, setCondition] = useState<S51C1v3Condition>(available[0]!);
  const [selected, setSelected] = useState<string | null>(null);
  const [tick, setTick] = useState(0);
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
  useEffect(() => {
    if (tick === 0) return;
    textRegion.current?.focus({ preventScroll: true });
  }, [tick]);
  const current = doc.conditions[condition] as S51C1v3ConditionDetail;
  const evidence = new Map(current.evidence.map((e) => [e.evidence_id, e]));
  const highlighted = selected ? (evidence.get(selected) ?? null) : null;
  const redacted = doc.display.state === "REDACTED";
  const originalUrl = redacted
    ? null
    : safeUrl(doc.identity.original_url ?? null);
  function inspect(id: string) {
    setSelected(id);
    setTick((t) => t + 1);
  }
  return (
    <section
      ref={section}
      className="s50-detail s51-detail"
      aria-labelledby="s51-v3-detail-title"
    >
      <header className="detail-hero">
        <div className="detail-hero-top">
          <button className="button ghost" onClick={close}>
            <ArrowLeft size={16} aria-hidden="true" /> Voltar à lista
          </button>
          <span className="eyebrow">DOCUMENTO ABERTO · C1-V3 R1</span>
        </div>
        <h2 id="s51-v3-detail-title" ref={heading} tabIndex={-1}>
          {doc.content?.normalized_title ?? doc.identity.candidate_id}
        </h2>
        <p className="metadata">
          <span className="identifier">{doc.identity.candidate_id}</span> ·{" "}
          {categoryNames[doc.identity.category]} · r{doc.identity.rank} ·{" "}
          {doc.identity.populations.join(" ")}
        </p>
        {redacted ? (
          <p className="notice redaction-notice" role="note">
            <EyeOff size={16} aria-hidden="true" />
            <span>
              Conteúdo, resultados e avaliação redigidos.{" "}
              {describeDisplayReason(doc.display.reason)}
            </span>
          </p>
        ) : (
          <>
            <p className="metadata">
              Atribuição: {doc.display.attribution ?? "não registrada"} ·{" "}
              {doc.display.license_id ?? "termos da fonte"} · exibição interna
              até {doc.display.valid_until}; redistribuição não autorizada.
            </p>
            {originalUrl && (
              <p className="metadata">
                Fonte original:{" "}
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
              </p>
            )}
          </>
        )}
      </header>
      <fieldset className="source-picker s51-condition-picker">
        <legend>Condição deste documento</legend>
        <div className="source-options">
          {available.map((name) => (
            <label
              key={name}
              className={`source-option ${condition === name ? "is-selected" : ""}`}
            >
              <input
                type="radio"
                name="s51-v3-condition"
                value={name}
                checked={condition === name}
                onChange={() => {
                  setCondition(name);
                  setSelected(null);
                }}
              />
              <span>
                <strong>{c1v3ConditionNames[name]}</strong>
                <small>
                  {name.startsWith("A08-iso")
                    ? "A08 com o A06 selado da C1-v2"
                    : "Variante de validação sobre a resposta P·r1"}
                </small>
              </span>
            </label>
          ))}
        </div>
      </fieldset>
      <div className="detail-columns">
        {doc.content ? (
          <Panel
            title="Texto preparado"
            description="Campo congelado do E23; destaque do trecho selecionado."
          >
            <PreparedText
              content={doc.content}
              evidence={highlighted}
              regionRef={textRegion}
            />
          </Panel>
        ) : (
          <Panel title="Texto preparado">
            <EmptyState title="Conteúdo protegido">
              Os direitos de exibição deste documento não estão ativos.
            </EmptyState>
          </Panel>
        )}
        <div className="detail-aside">
          <ConditionPanel
            name={condition}
            value={current}
            evidence={evidence}
            inspect={inspect}
            software={doc.verification.software}
          />
          <Panel title={`Avaliação Q-v2 · ${c1v3ConditionNames[condition]}`}>
            <QvCard value={current.qv2} title="Avaliação da condição" />
          </Panel>
        </div>
      </div>
      <Panel
        title="Este documento nas condições"
        description="Desfechos selados e classe Q-v2 lado a lado. Denominadores e populações diferem; não é comparação de acurácia."
      >
        <div
          className="table-scroll"
          role="region"
          aria-label="Condições deste documento"
          tabIndex={0}
        >
          <table className="data-table s50-table s51-doc-conditions">
            <caption className="sr-only">
              Desfechos e avaliação Q-v2 do documento por condição
            </caption>
            <thead>
              <tr>
                <th scope="col">Condição</th>
                <th scope="col">A06</th>
                <th scope="col">A08</th>
                <th scope="col">Classe Q-v2</th>
                <th scope="col">Resumo utilizável</th>
              </tr>
            </thead>
            <tbody>
              {(["C0", "C1-v2"] as const).map((name) => {
                const qv = doc.c1v2.qv2[name] ?? null;
                const klass = describeQvClass(qv?.a06_class ?? null);
                return (
                  <tr key={name}>
                    <td data-label="Condição">
                      <strong>{name}</strong>
                      <small>referência selada</small>
                    </td>
                    <td data-label="A06">
                      {name === "C1-v2" ? (
                        <StatusPill
                          value={describeOutcome(doc.c1v2.A06)}
                          compact
                        />
                      ) : (
                        "—"
                      )}
                    </td>
                    <td data-label="A08">
                      {name === "C1-v2" ? (
                        <StatusPill
                          value={describeOutcome(doc.c1v2.A08)}
                          compact
                        />
                      ) : (
                        "—"
                      )}
                    </td>
                    <td data-label="Classe Q-v2">
                      {klass ? <StatusPill value={klass} compact /> : "—"}
                    </td>
                    <td data-label="Resumo utilizável">
                      {qv?.a08 ? (qv.a08.usable ? "Sim" : "Não") : "—"}
                    </td>
                  </tr>
                );
              })}
              {available.map((name) => {
                const c = doc.conditions[name]!;
                const klass = describeQvClass(c.qv2?.a06_class ?? null);
                return (
                  <tr
                    key={name}
                    className={name === condition ? "is-selected" : undefined}
                  >
                    <td data-label="Condição">
                      <strong>{c1v3ConditionNames[name]}</strong>
                      <small>C1-v3</small>
                    </td>
                    <td data-label="A06">
                      {c.a06_status !== undefined ? (
                        <StatusPill
                          value={describeC1v3A06(c.a06_status, c.upstream_kind)}
                          compact
                        />
                      ) : (
                        "—"
                      )}
                    </td>
                    <td data-label="A08">
                      <StatusPill
                        value={describeC1v3A08(c.a08_status, c.summary_status)}
                        compact
                      />
                    </td>
                    <td data-label="Classe Q-v2">
                      {klass ? <StatusPill value={klass} compact /> : "—"}
                    </td>
                    <td data-label="Resumo utilizável">
                      {c.qv2?.a08 ? (c.qv2.a08.usable ? "Sim" : "Não") : "—"}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </Panel>
      <Panel title="Limitações" className="s51-limitations">
        <ul className="plain-list">
          {doc.limitations.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      </Panel>
    </section>
  );
}

function ConditionPanel({
  name,
  value,
  evidence,
  inspect,
  software,
}: {
  name: S51C1v3Condition;
  value: S51C1v3ConditionDetail;
  evidence: Map<string, { text: string | null }>;
  inspect: (id: string) => void;
  software: boolean;
}) {
  const a06Reason = describeStageReason(value.a06_reason ?? null);
  const a08Reason = describeStageReason(value.a08_reason);
  return (
    <Panel title={`Resultado · ${c1v3ConditionNames[name]}`}>
      <div className="pill-row">
        {value.a06_status !== undefined && (
          <StatusPill
            value={describeC1v3A06(value.a06_status, value.upstream_kind)}
          />
        )}
        <StatusPill
          value={describeC1v3A08(value.a08_status, value.summary_status)}
        />
      </div>
      {a06Reason && (
        <p className="metadata">
          A06: {a06Reason}{" "}
          <code className="inline-code">{value.a06_reason}</code>
        </p>
      )}
      {a08Reason && (
        <p className="metadata">
          A08: {a08Reason}{" "}
          <code className="inline-code">{value.a08_reason}</code>
        </p>
      )}
      {!value.content_verified ? (
        <p className="metadata">
          {software
            ? "Sem conteúdo aceito a exibir, ou o conteúdo não reproduziu o hash selado: apenas o desfecho estrutural."
            : "Instrumentos divergentes: apenas o desfecho estrutural."}
        </p>
      ) : (
        <p className="metadata inline-icon">
          <ShieldCheck size={14} aria-hidden="true" /> Conteúdo reproduzido e
          conferido contra o hash selado.
        </p>
      )}
      {value.A06 && (
        <>
          <h3 className="s51-subhead">
            Menções aceitas ({value.A06.mentions.length})
          </h3>
          {value.A06.mentions.length === 0 ? (
            <p className="stage-empty">
              Extração aceita sem menções. Vazio não comprova ausência no texto.
            </p>
          ) : (
            <ul className="plain-list s51-mention-list">
              {value.A06.mentions.map((mention) => (
                <li key={mention.mention_id}>
                  <strong>
                    {evidence.get(mention.evidence_id)?.text ?? "—"}
                  </strong>{" "}
                  · {describeCategory(mention.category) ?? mention.category}{" "}
                  <EvidenceButton id={mention.evidence_id} inspect={inspect} />
                </li>
              ))}
            </ul>
          )}
          {value.A06.events.length > 0 && (
            <>
              <h3 className="s51-subhead">
                Eventos candidatos (não confirmados)
              </h3>
              <ul className="plain-list">
                {value.A06.events.map((event) => (
                  <li key={event.event_id}>
                    <strong>{event.event_type}</strong> ·{" "}
                    {describeQualifier("negation", event.negation)?.label} ·{" "}
                    {describeQualifier("uncertainty", event.uncertainty)?.label}{" "}
                    <EvidenceButton id={event.evidence_id} inspect={inspect} />
                  </li>
                ))}
              </ul>
            </>
          )}
        </>
      )}
      {value.A08 && (
        <figure className="agent-summary">
          <figcaption>
            <Quote size={15} aria-hidden="true" /> Resumo extrativo aceito
          </figcaption>
          {value.A08.summary ? (
            <p className="summary-text">{value.A08.summary}</p>
          ) : (
            <p className="stage-empty">Sem frase adequada (resumo vazio).</p>
          )}
          {value.A08.evidence_ids.length > 0 && (
            <ol className="plain-list">
              {value.A08.evidence_ids.map((id, index) => (
                <li key={id}>
                  Trecho {index + 1}{" "}
                  <EvidenceButton id={id} inspect={inspect} />
                </li>
              ))}
            </ol>
          )}
        </figure>
      )}
      {value.v2_typographic_matches ? (
        <p className="metadata">
          V2: {value.v2_typographic_matches} citação(ões) recuperada(s) por
          normalização tipográfica restrita.
        </p>
      ) : null}
      <p className="metadata">
        Somente elementos aceitos e literais no{" "}
        {describeSpanField("prepared_text")} ou no título; descartados e
        rejeitados não aparecem.
      </p>
    </Panel>
  );
}

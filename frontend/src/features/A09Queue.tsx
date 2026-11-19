import { useEffect, useMemo, useRef, useState, type RefObject } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ClipboardList,
  FileSearch,
  Files,
  Layers,
  ListChecks,
  Wrench,
  X,
} from "lucide-react";
import {
  ErrorState,
  LoadingState,
  Panel,
  StatCard,
  StatusPill,
} from "../components/ui";
import { a09Api, s51Api, s51Binding, type A09Binding } from "../services/api";
import type {
  A09Area,
  A09Condition,
  A09Document,
  A09Item,
  A09Overview,
} from "../services/a09-contracts";
import {
  a09IndicationSchema,
  a09SupportSchema,
} from "../services/a09-contracts";
import {
  areaInfo,
  areaOrder,
  categoryText,
  describeRouting,
  describeScore,
  emptyA09Filters,
  indicationText,
  matchesA09,
  performedText,
  reasonLabel,
  referenceText,
  routingOrder,
  stageLabels,
  supportText,
  type A09Filters,
} from "../services/a09-presentation";
import { conditionInfo } from "../services/s51-presentation";
import { S51DocumentView } from "./S51DocumentView";
import { S51Failure } from "./S51Failure";

const conditions: readonly A09Condition[] = ["C0", "C1-v2"];
/** Documento S51 aberto a partir da fila, com o acionador que recebe o foco de volta. */
export type Reading = {
  condition: A09Condition;
  id: string;
  evidence: string | null;
  trigger: string;
};

function focusById(id: string | null) {
  if (id) document.getElementById(id)?.focus();
}

/**
 * Fila consultiva A09-P3: lê a saída A09-P2 derivada de C0 e C1-v2 e reutiliza
 * o detalhe S51 para documentos e evidências. Nada é calculado no navegador.
 */
export function A09Queue() {
  const client = useQueryClient();
  useEffect(
    () => () => void client.cancelQueries({ queryKey: ["a09"] }),
    [client],
  );
  const overview = useQuery({
    queryKey: ["a09", "overview"],
    queryFn: ({ signal }) => a09Api.overview(signal),
  });
  if (overview.isPending) return <LoadingState />;
  if (overview.isError)
    return (
      <S51Failure
        error={overview.error}
        retry={() => void overview.refetch()}
        subject="Fila consultiva A09"
      />
    );
  return <QueueWorkspace overview={overview.data} />;
}

function QueueWorkspace({ overview }: { overview: A09Overview }) {
  const binding: A09Binding = {
    manifest_sha256: overview.manifest_sha256,
    corpus_sha256: overview.corpus_sha256,
  };
  const [condition, setCondition] = useState<A09Condition>("C0");
  const [selected, setSelected] = useState<string | null>(null);
  const [reading, setReading] = useState<Reading | null>(null);
  const restore = useRef<string | null>(null);
  useEffect(() => {
    // Ao fechar um detalhe, o foco volta ao botão que o abriu.
    if (restore.current === null) return;
    if (selected === null || reading === null) {
      focusById(restore.current);
      restore.current = null;
    }
  }, [selected, reading]);
  function changeCondition(next: A09Condition) {
    if (next === condition) return;
    setSelected(null);
    setReading(null);
    restore.current = null;
    setCondition(next);
  }
  function openAssessment(id: string) {
    setReading(null);
    setSelected(id);
  }
  function closeAssessment() {
    restore.current = selected ? `a09-open-${selected}` : null;
    setReading(null);
    setSelected(null);
  }
  function openDocument(next: Reading) {
    setReading(next);
  }
  function closeDocument() {
    restore.current = reading?.trigger ?? null;
    setReading(null);
  }
  return (
    <>
      <QueueContext value={overview} />
      <QueuePanel
        key={condition}
        condition={condition}
        binding={binding}
        selected={selected}
        changeCondition={changeCondition}
        openAssessment={openAssessment}
        openDocument={openDocument}
      />
      {selected && (
        <AssessmentDetail
          key={selected}
          condition={condition}
          id={selected}
          binding={binding}
          close={closeAssessment}
          openDocument={openDocument}
        />
      )}
      {reading && (
        <S51Pane
          key={`${reading.id}:${reading.evidence ?? ""}`}
          reading={reading}
          close={closeDocument}
        />
      )}
    </>
  );
}

function QueueContext({ value }: { value: A09Overview }) {
  return (
    <Panel
      title="Priorização consultiva · A09"
      description="Avaliações derivadas (A09-P2) dos resultados selados de C0 e C1-v2. Não fazem parte das condições científicas originais e não estimam risco epidemiológico."
      className="a09-queue-context"
    >
      <div className="stats-grid s50-stats">
        <StatCard
          label="Documentos do corpus"
          value={value.documents}
          note="Documentos únicos do E23 avaliados"
          icon={<Files size={18} aria-hidden="true" />}
        />
        <StatCard
          label="Avaliações documento–condição"
          value={value.assessments}
          note={`Cada documento avaliado em ${conditions.length} condições`}
          icon={<Layers size={18} aria-hidden="true" />}
        />
        <StatCard
          label="Revisão indicada"
          value={value.areas.REVIEW}
          note="Avaliações com apreciação humana indicada"
          icon={<ListChecks size={18} aria-hidden="true" />}
        />
        <StatCard
          label="Pendências técnicas"
          value={value.areas.TECHNICAL}
          note="Sem conclusão consultiva suficiente"
          icon={<Wrench size={18} aria-hidden="true" />}
        />
        <StatCard
          label="Sem revisão indicada"
          value={value.areas.NOT_INDICATED}
          note="Não comprova ausência de AMR"
          icon={<ClipboardList size={18} aria-hidden="true" />}
        />
        <StatCard
          label="Avaliações S34 derivadas"
          value={value.s34_assessments}
          note="Somente C0 elegível; C1-v2 não tem score"
          icon={<FileSearch size={18} aria-hidden="true" />}
        />
      </div>
      <div
        className="table-scroll"
        role="region"
        aria-label="Distribuição por condição"
        tabIndex={0}
      >
        <table className="data-table s50-table a09-distribution">
          <caption className="sr-only">
            Avaliações por condição e área da fila consultiva
          </caption>
          <thead>
            <tr>
              <th scope="col">Condição</th>
              <th scope="col">Avaliações</th>
              {areaOrder.map((area) => (
                <th scope="col" key={area}>
                  {areaInfo[area].title}
                </th>
              ))}
              <th scope="col">Com score S34</th>
            </tr>
          </thead>
          <tbody>
            {conditions.map((condition) => {
              const summary = value.conditions[condition];
              return (
                <tr key={condition}>
                  <th scope="row">{conditionInfo[condition].name}</th>
                  <td data-label="Avaliações">{summary.assessments}</td>
                  {areaOrder.map((area) => (
                    <td key={area} data-label={areaInfo[area].title}>
                      {summary.areas[area]}
                    </td>
                  ))}
                  <td data-label="Com score S34">
                    {condition === "C0" ? summary.s34_scored : "não aplicável"}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <ul className="a09-limitations">
        {value.limitations.map((text) => (
          <li key={text}>{text}</li>
        ))}
      </ul>
    </Panel>
  );
}

function QueuePanel({
  condition,
  binding,
  selected,
  changeCondition,
  openAssessment,
  openDocument,
}: {
  condition: A09Condition;
  binding: A09Binding;
  selected: string | null;
  changeCondition: (next: A09Condition) => void;
  openAssessment: (id: string) => void;
  openDocument: (reading: Reading) => void;
}) {
  const queue = useQuery({
    queryKey: ["a09", binding.manifest_sha256, condition, "queue"],
    queryFn: ({ signal }) => a09Api.queue(condition, binding, signal),
  });
  const [filters, setFilters] = useState<A09Filters>(emptyA09Filters);
  const items = useMemo(() => queue.data?.items ?? [], [queue.data]);
  const byId = useMemo(
    () => new Map(items.map((item) => [item.record_id, item])),
    [items],
  );
  const routings = routingOrder.filter((code) =>
    items.some((item) => item.routing === code),
  );
  const visible = items.filter((item) => matchesA09(item, filters));
  const active =
    filters.routing !== "" ||
    filters.indication !== "" ||
    filters.support !== "";
  return (
    <Panel
      title="Fila consultiva"
      description="Organizada por área de trabalho. A prioridade S34 é ordenada pela regra S34; avaliações sem score seguem a posição no E23. Condições não são comparadas numericamente."
      className="documents-panel a09-queue"
    >
      <fieldset className="source-picker a09-condition-picker">
        <legend>Condição da fila</legend>
        <div className="source-options">
          {conditions.map((value) => (
            <label
              key={value}
              className={`source-option ${value === condition ? "is-selected" : ""}`}
            >
              <input
                type="radio"
                name="a09-condition"
                value={value}
                checked={value === condition}
                onChange={() => changeCondition(value)}
              />
              <span>
                <strong>{conditionInfo[value].name}</strong>
                <small>{conditionInfo[value].method}</small>
              </span>
            </label>
          ))}
        </div>
      </fieldset>
      {queue.isPending ? (
        <LoadingState />
      ) : queue.isError ? (
        <ErrorState error={queue.error} retry={() => void queue.refetch()} />
      ) : (
        <>
          <div
            className="s50-toolbar"
            role="search"
            aria-label="Filtrar a fila consultiva"
          >
            <label>
              Encaminhamento
              <select
                value={filters.routing}
                onChange={(event) =>
                  setFilters({
                    ...filters,
                    routing: event.target.value as A09Filters["routing"],
                  })
                }
              >
                <option value="">Todos</option>
                {routings.map((code) => (
                  <option key={code} value={code}>
                    {describeRouting(code).label}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Indicação de revisão
              <select
                value={filters.indication}
                onChange={(event) =>
                  setFilters({
                    ...filters,
                    indication: event.target.value as A09Filters["indication"],
                  })
                }
              >
                <option value="">Todas</option>
                {a09IndicationSchema.options.map((code) => (
                  <option key={code} value={code}>
                    {indicationText[code]}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Evidências
              <select
                value={filters.support}
                onChange={(event) =>
                  setFilters({
                    ...filters,
                    support: event.target.value as A09Filters["support"],
                  })
                }
              >
                <option value="">Todas</option>
                {a09SupportSchema.options.map((code) => (
                  <option key={code} value={code}>
                    {supportText[code]}
                  </option>
                ))}
              </select>
            </label>
            {active && (
              <button
                className="text-button"
                onClick={() => setFilters(emptyA09Filters)}
              >
                Limpar filtros
              </button>
            )}
          </div>
          <p className="results-caption" role="status">
            <span>
              Mostrando {visible.length} de {items.length} avaliações da
              condição {conditionInfo[condition].short}
            </span>
            <span>Filtros locais às avaliações carregadas</span>
          </p>
          {areaOrder.map((area) => (
            <AreaSection
              key={area}
              area={area}
              condition={condition}
              s34={queue.data.groups[area].s34
                .map((id) => byId.get(id))
                .filter((item): item is A09Item => !!item)
                .filter((item) => matchesA09(item, filters))}
              unscored={queue.data.groups[area].unscored
                .map((id) => byId.get(id))
                .filter((item): item is A09Item => !!item)
                .filter((item) => matchesA09(item, filters))}
              selected={selected}
              openAssessment={openAssessment}
              openDocument={openDocument}
            />
          ))}
        </>
      )}
    </Panel>
  );
}

function AreaSection({
  area,
  condition,
  s34,
  unscored,
  selected,
  openAssessment,
  openDocument,
}: {
  area: A09Area;
  condition: A09Condition;
  s34: A09Item[];
  unscored: A09Item[];
  selected: string | null;
  openAssessment: (id: string) => void;
  openDocument: (reading: Reading) => void;
}) {
  const info = areaInfo[area];
  const headingId = `a09-area-${area}`;
  return (
    <section className="a09-area" aria-labelledby={headingId}>
      <h3 id={headingId}>
        {info.title}{" "}
        <span className="a09-area-count">({s34.length + unscored.length})</span>
      </h3>
      <p className="a09-area-description">{info.description}</p>
      {s34.length + unscored.length === 0 ? (
        <p className="metadata">{info.empty}</p>
      ) : (
        <>
          {s34.length > 0 && (
            <QueueTable
              caption={`${info.title}: prioridade S34, score decrescente, desempate pela identidade preparada`}
              title="Prioridade S34 · score decrescente"
              items={s34}
              condition={condition}
              selected={selected}
              openAssessment={openAssessment}
              openDocument={openDocument}
            />
          )}
          {unscored.length > 0 && (
            <QueueTable
              caption={`${info.title}: encaminhamentos sem score, na posição do corpus E23`}
              title="Sem score · posição no corpus E23"
              items={unscored}
              condition={condition}
              selected={selected}
              openAssessment={openAssessment}
              openDocument={openDocument}
            />
          )}
        </>
      )}
    </section>
  );
}

function QueueTable({
  caption,
  title,
  items,
  condition,
  selected,
  openAssessment,
  openDocument,
}: {
  caption: string;
  title: string;
  items: A09Item[];
  condition: A09Condition;
  selected: string | null;
  openAssessment: (id: string) => void;
  openDocument: (reading: Reading) => void;
}) {
  return (
    <div
      className="table-scroll"
      role="region"
      aria-label={caption}
      tabIndex={0}
    >
      <p className="a09-group-title">{title}</p>
      <table className="data-table s50-table s51-table a09-table">
        <caption className="sr-only">{caption}</caption>
        <thead>
          <tr>
            <th scope="col">Documento</th>
            <th scope="col">Encaminhamento</th>
            <th scope="col">Score S34</th>
            <th scope="col">Motivo</th>
            <th scope="col">Evidências</th>
            <th scope="col">Revisão humana</th>
            <th scope="col">
              <span className="sr-only">Ações</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {items.map((item) => {
            const isSelected = item.record_id === selected;
            return (
              <tr
                key={item.record_id}
                className={isSelected ? "is-selected" : undefined}
                aria-current={isSelected || undefined}
              >
                <td data-label="Documento">
                  <strong>Posição {item.rank}</strong>
                  <small>
                    <span className="identifier">{item.candidate_id}</span>
                  </small>
                  {item.display_state === "REDACTED" && (
                    <span className="inline-icon display-tag">
                      Exibição restrita
                    </span>
                  )}
                </td>
                <td data-label="Encaminhamento">
                  <StatusPill value={describeRouting(item.routing)} compact />
                </td>
                <td data-label="Score S34">
                  {item.score === null ? (
                    <span className="metadata">não aplicável</span>
                  ) : (
                    <strong>{item.score}</strong>
                  )}
                </td>
                <td data-label="Motivo">{reasonLabel(item)}</td>
                <td data-label="Evidências">
                  {supportText[item.support_status]}
                </td>
                <td data-label="Revisão humana">
                  {indicationText[item.review_indication]}
                  <small>{performedText[item.review_performed]}</small>
                </td>
                <td data-label="Ações" className="action-cell">
                  <button
                    id={`a09-open-${item.record_id}`}
                    className={`button ${isSelected ? "" : "primary"}`}
                    onClick={() => openAssessment(item.record_id)}
                    aria-label={`Ver justificativa da posição ${item.rank} na condição ${conditionInfo[condition].short}`}
                  >
                    {isSelected ? "Aberta" : "Justificativa"}
                  </button>
                  <button
                    id={`a09-s51-${item.record_id}`}
                    className="button ghost"
                    onClick={() =>
                      openDocument({
                        condition,
                        id: item.s51_query_identity,
                        evidence: null,
                        trigger: `a09-s51-${item.record_id}`,
                      })
                    }
                    aria-label={`Abrir o documento da posição ${item.rank} na condição ${conditionInfo[condition].short}`}
                  >
                    Documento
                  </button>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function AssessmentDetail({
  condition,
  id,
  binding,
  close,
  openDocument,
}: {
  condition: A09Condition;
  id: string;
  binding: A09Binding;
  close: () => void;
  openDocument: (reading: Reading) => void;
}) {
  const detail = useQuery({
    queryKey: ["a09", binding.manifest_sha256, condition, "document", id],
    queryFn: ({ signal }) => a09Api.document(condition, id, binding, signal),
  });
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    if (detail.data) heading.current?.focus();
  }, [detail.data]);
  if (detail.isPending)
    return (
      <section className="s50-detail-loading" aria-label="Abrindo avaliação">
        <LoadingState />
      </section>
    );
  if (detail.isError)
    return (
      <ErrorState error={detail.error} retry={() => void detail.refetch()} />
    );
  return (
    <AssessmentView
      value={detail.data}
      close={close}
      openDocument={openDocument}
      headingRef={heading}
    />
  );
}

function AssessmentView({
  value,
  close,
  openDocument,
  headingRef,
}: {
  value: A09Document;
  close: () => void;
  openDocument: (reading: Reading) => void;
  headingRef: RefObject<HTMLHeadingElement | null>;
}) {
  const { item, assessment, record } = value;
  const routing = describeRouting(assessment.routing);
  const displayable = item.display_state === "DISPLAYABLE";
  return (
    <section
      className="s50-detail a09-detail"
      aria-labelledby="a09-detail-title"
    >
      <header className="detail-hero">
        <div className="detail-hero-top">
          <button className="button ghost" onClick={close}>
            <X size={16} aria-hidden="true" /> Fechar justificativa
          </button>
          <span className="eyebrow">
            AVALIAÇÃO CONSULTIVA · {conditionInfo[value.condition].name}
          </span>
        </div>
        <h2 id="a09-detail-title" ref={headingRef} tabIndex={-1}>
          Posição {item.rank} · {routing.label}
        </h2>
        <p className="subtitle">{routing.description}</p>
      </header>
      <div className="a09-detail-grid">
        <Panel title="Por que este encaminhamento">
          <p>{assessment.reason.description}</p>
          <p className="metadata">{reasonLabel(item)}</p>
        </Panel>
        <Panel title="Score">
          <p>{describeScore(assessment.score)}</p>
        </Panel>
        <Panel title="Revisão humana">
          <p>
            <strong>{indicationText[assessment.review.indication]}</strong>
          </p>
          <p>{performedText[assessment.review.performed]}</p>
          <p className="metadata">
            A indicação é uma recomendação da política consultiva; não registra
            que um pesquisador revisou o documento.
          </p>
        </Panel>
      </div>
      <Panel
        title="Evidências registradas"
        description={supportText[assessment.support.status]}
      >
        {!displayable && (
          <p className="metadata">
            A exibição deste documento não está autorizada agora; trechos e
            identificadores não são mostrados.
          </p>
        )}
        {assessment.support.references.length === 0 ? (
          <p className="metadata">
            Esta avaliação não usa referências de evidência.
          </p>
        ) : (
          <ul className="a09-references">
            {assessment.support.references.map((reference, index) => {
              const event = assessment.support.events.find(
                (candidate) => candidate.event_id === reference.target_id,
              );
              const trigger = `a09-evidence-${index}`;
              return (
                <li key={`${reference.kind}-${reference.target_id ?? index}`}>
                  <strong>
                    {categoryText[reference.category] ?? reference.category}
                  </strong>{" "}
                  <span className="metadata">
                    {reference.kind === "event" ? "evento candidato" : "menção"}
                  </span>
                  {event && (
                    <span className="metadata">
                      {" · "}negação{" "}
                      {event.negation === "explicit"
                        ? "registrada"
                        : "não detectada"}
                      {" · "}incerteza{" "}
                      {event.uncertainty === "explicit"
                        ? "registrada"
                        : "não detectada"}
                      {" · "}não confirmado
                    </span>
                  )}
                  <p className="metadata">{referenceText[reference.status]}</p>
                  {displayable &&
                    reference.status === "AVAILABLE" &&
                    reference.evidence_id && (
                      <button
                        id={trigger}
                        className="text-button"
                        onClick={() =>
                          openDocument({
                            condition: value.condition,
                            id: item.s51_query_identity,
                            evidence: reference.evidence_id,
                            trigger,
                          })
                        }
                      >
                        Ver trecho no documento
                      </button>
                    )}
                </li>
              );
            })}
          </ul>
        )}
      </Panel>
      <Panel title="Limitações desta avaliação">
        <ul className="a09-limitations">
          {assessment.limitations.map((limitation) => (
            <li key={limitation.code}>{limitation.description}</li>
          ))}
        </ul>
      </Panel>
      <div className="a09-detail-actions">
        <button
          id="a09-detail-document"
          className="button primary"
          onClick={() =>
            openDocument({
              condition: value.condition,
              id: item.s51_query_identity,
              evidence: null,
              trigger: "a09-detail-document",
            })
          }
        >
          <FileSearch size={16} aria-hidden="true" /> Abrir resultados
          A05/A06/A08 desta condição
        </button>
      </div>
      <details className="technical-details">
        <summary>Rastreabilidade técnica</summary>
        <dl className="a09-trace">
          <dt>Encaminhamento</dt>
          <dd>
            <code>{assessment.routing}</code> · motivo{" "}
            <code>{assessment.reason.code}</code>
          </dd>
          <dt>Política</dt>
          <dd>
            <code>
              {assessment.method}/{assessment.version}
            </code>{" "}
            · contrato <code>{assessment.schema_version}</code>
          </dd>
          <dt>Score S34</dt>
          <dd>
            {assessment.score_method ? (
              <code>
                {assessment.score_method}/{assessment.score_version}
              </code>
            ) : (
              "não aplicável"
            )}{" "}
            · derivação <code>{record.s34_derivation}</code>
          </dd>
          <dt>Modalidade de origem</dt>
          <dd>
            <code>{record.modality}</code> · exibição na derivação{" "}
            <code>{record.derived_display_state}</code>, agora{" "}
            <code>{item.display_state}</code>
          </dd>
          <dt>Critérios observados</dt>
          <dd>
            <ul>
              {assessment.reason.criteria.map((criterion) => (
                <li key={criterion.code}>
                  <code>{criterion.code}</code> = <code>{criterion.value}</code>
                </li>
              ))}
            </ul>
          </dd>
          <dt>Etapas de origem</dt>
          <dd>
            <ul>
              {assessment.upstream.map((stage) => (
                <li key={stage.stage}>
                  {stageLabels[stage.stage]}: <code>{stage.outcome}</code>
                  {stage.method && (
                    <>
                      {" "}
                      ·{" "}
                      <code>
                        {stage.method}/{stage.version}
                      </code>
                    </>
                  )}
                </li>
              ))}
            </ul>
          </dd>
          <dt>Identidade da avaliação</dt>
          <dd>
            <code className="identifier">{assessment.assessment_id}</code>
          </dd>
          <dt>Saída A09-P2</dt>
          <dd>
            <code className="identifier">{value.manifest_sha256}</code>
          </dd>
        </dl>
      </details>
    </section>
  );
}

/** Detalhe S51 existente, aberto a partir da fila; mesmas consultas e direitos. */
export function S51Pane({
  reading,
  close,
}: {
  reading: Reading;
  close: () => void;
}) {
  const overview = useQuery({
    queryKey: ["s51", reading.condition, "overview"],
    queryFn: ({ signal }) => s51Api.overview(reading.condition, signal),
  });
  const binding = overview.data ? s51Binding(overview.data) : null;
  const detail = useQuery({
    queryKey: [
      "s51",
      reading.condition,
      binding?.corpus_sha256,
      binding?.execution_sha256,
      "document",
      reading.id,
    ],
    queryFn: ({ signal }) =>
      s51Api.document(reading.condition, reading.id, binding!, signal),
    enabled: binding !== null,
  });
  if (overview.isError)
    return (
      <ErrorState
        error={overview.error}
        retry={() => void overview.refetch()}
      />
    );
  if (detail.isError)
    return (
      <ErrorState error={detail.error} retry={() => void detail.refetch()} />
    );
  if (!detail.data)
    return (
      <section className="s50-detail-loading" aria-label="Abrindo documento">
        <LoadingState />
      </section>
    );
  return (
    <S51DocumentView
      value={detail.data}
      close={close}
      initialEvidence={reading.evidence}
    />
  );
}

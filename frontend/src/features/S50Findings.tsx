import { useEffect, useMemo, useState } from "react";
import { Activity, Crosshair, Link2, Tag, Unlink } from "lucide-react";
import { Panel, StatusPill } from "../components/ui";
import {
  emptyFindingFilters,
  filterFindings,
  isQualified,
  presentCategories,
  type Finding,
  type FindingFilters,
  type Investigation,
} from "../services/s50-investigation";
import {
  describeCategory,
  describeEventState,
  describeEventType,
  describeLink,
  describeQualifier,
} from "../services/s50-presentation";

/** Quantidade inicial de menções por categoria antes de "mostrar mais". */
const MENTION_PAGE = 12;
const groupKey = (category: string | null) => category ?? "__none__";
const reducedMotion = () =>
  window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

export type InspectFn = (
  evidenceId: string,
  origin: { triggerId: string; label: string; findingKey: string },
) => void;

/** Pedido para tornar um achado visível e focá-lo (card ou ação). */
export interface Reveal {
  key: string;
  target: "card" | "action";
  tick: number;
}

const categoryLabel = (code: string | null) =>
  code
    ? (describeCategory(code) ?? "Categoria não traduzida")
    : "Sem categoria";

function LinkAction({
  finding,
  inspect,
  inspected,
}: {
  finding: Finding;
  inspect: InspectFn;
  inspected: string | null;
}) {
  const link = finding.link;
  if (link.status !== "linked")
    return (
      <span className="finding-link is-unlinked">
        <Unlink size={14} aria-hidden="true" />
        {describeLink(link.status)}
      </span>
    );
  const triggerId = `finding-action-${finding.key}`;
  const active = inspected === link.evidenceId;
  const subject = finding.text
    ? `“${finding.text}”`
    : finding.kind === "event"
      ? "evento sem trecho"
      : "menção sem texto";
  return (
    <button
      id={triggerId}
      type="button"
      className={`finding-link-button ${active ? "is-active" : ""}`}
      aria-label={`Ver evidência de ${subject}`}
      onClick={() =>
        inspect(link.evidenceId, {
          triggerId,
          findingKey: finding.key,
          label:
            finding.kind === "event" ? "Voltar ao evento" : "Voltar à menção",
        })
      }
    >
      <Crosshair size={14} aria-hidden="true" />
      {active ? "Em inspeção" : "Ver evidência"}
    </button>
  );
}

function Qualifiers({ finding }: { finding: Finding }) {
  const items = [
    ["Negação", describeQualifier("negation", finding.negation ?? undefined)],
    [
      "Incerteza",
      describeQualifier("uncertainty", finding.uncertainty ?? undefined),
    ],
  ] as const;
  const present = items.filter(([, value]) => value !== null);
  if (present.length === 0)
    return <p className="metadata">Qualificadores não informados.</p>;
  return (
    <ul className="qualifier-list" aria-label="Qualificadores registrados">
      {present.map(([name, value]) => (
        <li key={name}>
          <StatusPill
            value={{
              label: `${name}: ${value!.label}`,
              tone: value!.code === "explicit" ? "attention" : "neutral",
              code: value!.code,
            }}
            showCode={!value!.known}
          />
        </li>
      ))}
    </ul>
  );
}

function EventCard({
  finding,
  inspect,
  inspected,
  showIds,
}: {
  finding: Finding;
  inspect: InspectFn;
  inspected: string | null;
  showIds: boolean;
}) {
  const type = describeEventType(finding.eventType);
  const state = describeEventState(finding.state);
  const qualified = isQualified(finding);
  return (
    <li
      id={`finding-${finding.key}`}
      tabIndex={-1}
      className={`finding-card event-card ${qualified ? "is-qualified" : ""}`}
    >
      <header className="finding-card-head">
        <span className="finding-kind">
          <Activity size={14} aria-hidden="true" /> Evento candidato
        </span>
        <span className="finding-type">
          {type ??
            (finding.eventType ? (
              <>
                Tipo <code>{finding.eventType}</code>
              </>
            ) : (
              "Tipo não informado"
            ))}
        </span>
      </header>
      {finding.text ? (
        <blockquote className="finding-quote">{finding.text}</blockquote>
      ) : (
        <p className="finding-quote is-empty">
          Trecho literal não disponibilizado para este evento.
        </p>
      )}
      <Qualifiers finding={finding} />
      <p className="finding-state">
        {state ?? "Estado não informado"} · não é confirmação epidemiológica.
      </p>
      <footer className="finding-foot">
        <LinkAction finding={finding} inspect={inspect} inspected={inspected} />
      </footer>
      {showIds && <FindingIds finding={finding} />}
    </li>
  );
}

function FindingIds({ finding }: { finding: Finding }) {
  const rows: [string, string | null][] = [
    [finding.kind === "event" ? "event_id" : "mention_id", finding.id],
    ["rule_id", finding.ruleId],
    ["category", finding.category],
    ["event_type", finding.eventType],
    ["state", finding.state],
  ];
  return (
    <dl className="finding-ids">
      {rows
        .filter(([, value]) => value !== null)
        .map(([key, value]) => (
          <div key={key}>
            <dt>{key}</dt>
            <dd>
              <code>{value}</code>
            </dd>
          </div>
        ))}
      {finding.id === null && (
        <div>
          <dt>{finding.kind === "event" ? "event_id" : "mention_id"}</dt>
          <dd className="metadata">não retornado</dd>
        </div>
      )}
    </dl>
  );
}

function MentionGroup({
  category,
  findings,
  inspect,
  inspected,
  showIds,
  expanded,
  expand,
}: {
  category: string | null;
  findings: Finding[];
  inspect: InspectFn;
  inspected: string | null;
  showIds: boolean;
  expanded: boolean;
  expand: () => void;
}) {
  const visible = expanded ? findings : findings.slice(0, MENTION_PAGE);
  const hidden = findings.length - visible.length;
  const label = categoryLabel(category);
  return (
    <section className="mention-group" aria-label={`Menções: ${label}`}>
      <h4>
        <Tag size={14} aria-hidden="true" />
        {label}
        <span className="count">{findings.length}</span>
        {category && !describeCategory(category) && <code>{category}</code>}
      </h4>
      <ul className="mention-rows">
        {visible.map((finding) => (
          <li key={finding.key} id={`finding-${finding.key}`} tabIndex={-1}>
            <span className="mention-text">
              {finding.text ?? (
                <span className="metadata">texto não disponibilizado</span>
              )}
            </span>
            <LinkAction
              finding={finding}
              inspect={inspect}
              inspected={inspected}
            />
            {showIds && <FindingIds finding={finding} />}
          </li>
        ))}
      </ul>
      {hidden > 0 && (
        <button type="button" className="text-button" onClick={expand}>
          Mostrar mais {hidden} {hidden === 1 ? "menção" : "menções"}
        </button>
      )}
    </section>
  );
}

function ListNote({
  state,
  rejected,
  noun,
}: {
  state: Investigation["mentions"]["state"];
  rejected: number;
  noun: string;
}) {
  const parts: string[] = [];
  if (state === "absent")
    parts.push(`Lista de ${noun} não retornada pelo agente.`);
  if (state === "invalid")
    parts.push(`Lista de ${noun} em formato incompatível; não exibida.`);
  if (rejected > 0)
    parts.push(
      `${rejected} ${rejected === 1 ? "registro incompatível ignorado" : "registros incompatíveis ignorados"} na lista de ${noun}.`,
    );
  return parts.length ? <p className="metadata">{parts.join(" ")}</p> : null;
}

/** UX-02B — exploração individual de menções e eventos candidatos A06. */
export function S50Findings({
  investigation,
  inspect,
  inspected,
  stageLabel,
  reveal = null,
}: {
  investigation: Investigation;
  inspect: InspectFn;
  inspected: string | null;
  /** Rótulo semântico do estado da etapa A06, usado quando não há resultado. */
  stageLabel: string;
  reveal?: Reveal | null;
}) {
  const [filters, setFilters] = useState<FindingFilters>(emptyFindingFilters);
  const [showIds, setShowIds] = useState(false);
  const [expanded, setExpanded] = useState<ReadonlySet<string>>(new Set());
  const [pending, setPending] = useState<Reveal | null>(null);
  const { mentions, events } = investigation;
  const all = useMemo(
    () => [...events.findings, ...mentions.findings],
    [events.findings, mentions.findings],
  );
  const categories = useMemo(
    () => presentCategories(mentions.findings),
    [mentions.findings],
  );
  useEffect(() => {
    // Revela o achado pedido: filtros que o ocultam são limpos e a categoria
    // é expandida além do limite inicial; o foco ocorre após nova renderização.
    if (!reveal) return;
    const finding = all.find((item) => item.key === reveal.key);
    if (!finding) return;
    setFilters((current) =>
      filterFindings([finding], current).length ? current : emptyFindingFilters,
    );
    if (finding.kind === "mention")
      setExpanded((current) =>
        new Set(current).add(groupKey(finding.category)),
      );
    setPending(reveal);
  }, [reveal, all]);
  useEffect(() => {
    if (!pending) return;
    const target =
      (pending.target === "action"
        ? document.getElementById(`finding-action-${pending.key}`)
        : null) ?? document.getElementById(`finding-${pending.key}`);
    target?.scrollIntoView?.({
      block: "center",
      behavior: reducedMotion() ? "auto" : "smooth",
    });
    target?.focus({ preventScroll: true });
    setPending(null);
  }, [pending]);
  const hasQualified = events.findings.some(isQualified);
  const linked = all.filter((finding) => finding.link.status === "linked");
  const visible = filterFindings(all, filters);
  const visibleEvents = visible.filter((finding) => finding.kind === "event");
  const visibleMentions = visible.filter(
    (finding) => finding.kind === "mention",
  );
  const groups = [
    ...new Set(visibleMentions.map((finding) => finding.category)),
  ].map((category) => ({
    category,
    findings: visibleMentions.filter(
      (finding) => finding.category === category,
    ),
  }));
  const active =
    filters.kind !== "all" ||
    filters.category !== "" ||
    filters.linkedOnly ||
    filters.qualifiedOnly;

  let body;
  if (investigation.redacted)
    body = (
      <p className="findings-empty">
        Achados redigidos pelos direitos de exibição.
      </p>
    );
  else if (!investigation.extractionAvailable)
    body = (
      <p className="findings-empty">
        O agente A06 não produziu achados nesta execução (etapa: {stageLabel}).
        Ausência de achados não indica ausência de resistência.
      </p>
    );
  else if (all.length === 0)
    body = (
      <>
        <p className="findings-empty">
          Nenhuma menção ou evento candidato registrado pela gramática limitada.
          Ausência lexical não comprova ausência de resistência.
        </p>
        <ListNote
          state={events.state}
          rejected={events.rejected}
          noun="eventos"
        />
        <ListNote
          state={mentions.state}
          rejected={mentions.rejected}
          noun="menções"
        />
      </>
    );
  else
    body = (
      <>
        <dl className="findings-summary">
          <div>
            <dt>Eventos candidatos</dt>
            <dd>{events.findings.length}</dd>
          </div>
          <div>
            <dt>Menções textuais</dt>
            <dd>{mentions.findings.length}</dd>
          </div>
          <div>
            <dt>
              <Link2 size={13} aria-hidden="true" /> Com evidência vinculada
            </dt>
            <dd>{linked.length}</dd>
          </div>
        </dl>
        <div className="findings-toolbar">
          <div
            className="segmented"
            role="group"
            aria-label="Tipo de achado exibido"
          >
            {(
              [
                ["all", "Todos", all.length],
                ["event", "Eventos", events.findings.length],
                ["mention", "Menções", mentions.findings.length],
              ] as const
            ).map(([kind, label, count]) => (
              <button
                key={kind}
                type="button"
                aria-pressed={filters.kind === kind}
                onClick={() => setFilters({ ...filters, kind })}
              >
                {label} <span className="count">{count}</span>
              </button>
            ))}
          </div>
          {categories.length > 1 && filters.kind !== "event" && (
            <label className="compact-field">
              Categoria
              <select
                value={filters.category}
                onChange={(event) =>
                  setFilters({ ...filters, category: event.target.value })
                }
              >
                <option value="">Todas</option>
                {categories.map((category) => (
                  <option key={category} value={category}>
                    {categoryLabel(category)}
                  </option>
                ))}
              </select>
            </label>
          )}
          <label className="check-field">
            <input
              type="checkbox"
              checked={filters.linkedOnly}
              onChange={(event) =>
                setFilters({ ...filters, linkedOnly: event.target.checked })
              }
            />
            Com evidência vinculada
          </label>
          {hasQualified && (
            <label className="check-field">
              <input
                type="checkbox"
                checked={filters.qualifiedOnly}
                onChange={(event) =>
                  setFilters({
                    ...filters,
                    qualifiedOnly: event.target.checked,
                  })
                }
              />
              Negação ou incerteza explícitas
            </label>
          )}
          <label className="check-field ids-toggle">
            <input
              type="checkbox"
              checked={showIds}
              onChange={(event) => setShowIds(event.target.checked)}
            />
            Mostrar identificadores
          </label>
        </div>
        <p className="results-caption" role="status">
          <span>
            Mostrando {visible.length} de {all.length} achados
          </span>
          {active && (
            <button
              type="button"
              className="text-button"
              onClick={() => setFilters(emptyFindingFilters)}
            >
              Limpar filtros
            </button>
          )}
        </p>
        {visible.length === 0 && (
          <p className="findings-empty">
            Nenhum achado corresponde aos filtros selecionados.
          </p>
        )}
        {visibleEvents.length > 0 && (
          <section className="findings-section" aria-labelledby="s50-events-h">
            <h3 id="s50-events-h">Eventos candidatos</h3>
            <ul className="event-cards">
              {visibleEvents.map((finding) => (
                <EventCard
                  key={finding.key}
                  finding={finding}
                  inspect={inspect}
                  inspected={inspected}
                  showIds={showIds}
                />
              ))}
            </ul>
          </section>
        )}
        {groups.length > 0 && (
          <section
            className="findings-section"
            aria-labelledby="s50-mentions-h"
          >
            <h3 id="s50-mentions-h">Menções textuais</h3>
            <p className="metadata">
              Ocorrências lexicais agrupadas pela categoria registrada; não são
              entidades normalizadas.
            </p>
            <div className="mention-groups">
              {groups.map((group) => (
                <MentionGroup
                  key={group.category ?? "none"}
                  category={group.category}
                  findings={group.findings}
                  inspect={inspect}
                  inspected={inspected}
                  showIds={showIds}
                  expanded={expanded.has(groupKey(group.category))}
                  expand={() =>
                    setExpanded((current) =>
                      new Set(current).add(groupKey(group.category)),
                    )
                  }
                />
              ))}
            </div>
          </section>
        )}
        <ListNote
          state={events.state}
          rejected={events.rejected}
          noun="eventos"
        />
        <ListNote
          state={mentions.state}
          rejected={mentions.rejected}
          noun="menções"
        />
      </>
    );
  return (
    <Panel
      title="Achados da extração"
      description="Menções lexicais e eventos candidatos registrados pelo agente A06. Menções não são entidades normalizadas; eventos não são ocorrências confirmadas."
      className="findings-panel"
    >
      {body}
    </Panel>
  );
}

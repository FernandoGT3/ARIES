import {
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
  type RefObject,
} from "react";
import {
  CircleAlert,
  CornerDownLeft,
  Database,
  Gauge,
  Link2,
  Unlink,
} from "lucide-react";
import { Panel } from "../components/ui";
import type { S50Document } from "../services/s50-contracts";
import {
  buildRagInvestigation,
  emptyRagFilters,
  filterRagItems,
  hitObservations,
  observations,
  ragAgents,
  ragItems,
  shortId,
  type RagAgent,
  type RagFilters,
  type RagHit,
  type RagInvestigation,
  type RagItem,
  type RagRef,
} from "../services/s50-rag-investigation";
import {
  describeConsumption,
  describeRagLink,
  formatScore,
} from "../services/s50-presentation";
import { S50RagOverview } from "./S50RagOverview";
import { S50RagTrace } from "./S50RagTrace";

const agentMeta = (name: RagAgent) =>
  ragAgents.find((item) => item.name === name)!;
const observationLabel = (name: string) =>
  observations.find((item) => item.name === name)?.label ?? name;
const reducedMotion = () =>
  window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

interface Origin {
  triggerId: string;
  label: string;
}

function HitSummary({
  hit,
  investigation,
}: {
  hit: RagHit;
  investigation: RagInvestigation;
}) {
  const observed = hitObservations(investigation, hit.key);
  return (
    <>
      <span className="evidence-item-head">
        <span className="agent-tag">Trecho</span>
        <span>{hit.rank !== null ? `Rank ${hit.rank}` : "Sem rank"}</span>
        {hit.score !== null && (
          <span className="rag-score">
            similaridade {formatScore(hit.score)}
          </span>
        )}
      </span>
      <span className="evidence-item-text identifier">
        {hit.chunkId ? shortId(hit.chunkId) : "identificador não informado"}
      </span>
      <span className="evidence-item-flags">
        {observed.size === 0 ? (
          <span>sem observação associada</span>
        ) : (
          [...observed].map(([agent, kinds]) => (
            <span key={agent}>
              <Link2 size={12} aria-hidden="true" /> {agentMeta(agent).code}:{" "}
              {[...kinds]
                .map((kind) =>
                  observationLabel(kind).split(" ")[0]!.toLowerCase(),
                )
                .join(" · ")}
            </span>
          ))
        )}
        {hit.status === "duplicate" && (
          <span className="flag-attention">
            <CircleAlert size={12} aria-hidden="true" /> identificador repetido
          </span>
        )}
      </span>
    </>
  );
}

function RefSummary({ ref }: { ref: RagRef }) {
  const meta = agentMeta(ref.agent);
  return (
    <>
      <span className="evidence-item-head">
        <span className="agent-tag">{meta.code}</span>
        <span>{observationLabel(ref.observation)}</span>
      </span>
      <span className="evidence-item-text identifier">
        {ref.identity.kind === "chunk"
          ? shortId(ref.identity.value)
          : ref.form === "string"
            ? "referência sem tipo"
            : "sem identidade"}
      </span>
      <span className="evidence-item-flags">
        <span className="flag-attention">
          <Unlink size={12} aria-hidden="true" />{" "}
          {describeRagLink(ref.link.status)}
        </span>
      </span>
    </>
  );
}

function Fact({
  label,
  children,
  wide = false,
}: {
  label: string;
  children: ReactNode;
  wide?: boolean;
}) {
  return (
    <div className={wide ? "fact-wide" : undefined}>
      <dt>{label}</dt>
      <dd>{children}</dd>
    </div>
  );
}

function HitInspector({
  hit,
  investigation,
  filterByAgent,
}: {
  hit: RagHit;
  investigation: RagInvestigation;
  filterByAgent: (agent: RagAgent) => void;
}) {
  const observed = hitObservations(investigation, hit.key);
  const notInformed = <span className="metadata">não informado</span>;
  return (
    <>
      <dl className="inspector-facts">
        <Fact label="Identificador do trecho (chunk_id)" wide>
          {hit.chunkId ? <code>{hit.chunkId}</code> : notInformed}
        </Fact>
        <Fact label="Rank">
          {hit.rank !== null ? (
            <span className="tabular">{hit.rank}</span>
          ) : (
            notInformed
          )}
        </Fact>
        <Fact label="Score de similaridade">
          {hit.score !== null ? (
            <>
              <span className="tabular">{formatScore(hit.score)}</span>
              <small>
                Métrica técnica da busca vetorial; não é confiança,
                probabilidade nem grau de veracidade.
              </small>
            </>
          ) : (
            notInformed
          )}
        </Fact>
        <Fact label="Documento preparado de origem (prepared_id)" wide>
          {hit.preparedId ? <code>{hit.preparedId}</code> : notInformed}
        </Fact>
        <Fact label="Hash do conteúdo (content_sha256)" wide>
          {hit.contentSha256 ? <code>{hit.contentSha256}</code> : notInformed}
        </Fact>
      </dl>
      <p className="inspector-quote is-empty">
        <Database size={16} aria-hidden="true" />O texto do trecho não é exposto
        pela projeção; hashes não autorizam acesso ao conteúdo.
      </p>
      {hit.status === "duplicate" && (
        <p className="stage-error">
          O mesmo chunk_id aparece em mais de um trecho recuperado; nenhuma
          observação é associada a eles.
        </p>
      )}
      <div className="inspector-relations">
        <h4>Observações associadas a este trecho</h4>
        {investigation.agents.every((agent) => !agent.observed) ? (
          <p className="metadata">Nenhum agente registrou observações RAG.</p>
        ) : (
          <table className="rag-hit-table">
            <caption className="sr-only">
              Observações por agente para este trecho
            </caption>
            <thead>
              <tr>
                <th scope="col">Agente</th>
                {observations.map((item) => (
                  <th key={item.name} scope="col">
                    {item.label.split(" ")[0]}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {investigation.agents
                .filter((agent) => agent.observed)
                .map((agent) => (
                  <tr key={agent.agent}>
                    <th scope="row">
                      <button
                        type="button"
                        className="text-button"
                        aria-label={`Filtrar referências de ${agentMeta(agent.agent).label}`}
                        onClick={() => filterByAgent(agent.agent)}
                      >
                        {agentMeta(agent.agent).code}
                      </button>
                    </th>
                    {observations.map(({ name, label }) => (
                      <td key={name} data-label={label.split(" ")[0]}>
                        {observed.get(agent.agent)?.has(name) ? (
                          <strong className="trace-yes">Registrada</strong>
                        ) : agent.lists[name].state === "absent" ? (
                          <span className="trace-muted">Não informado</span>
                        ) : (
                          <span className="trace-muted">Não registrada</span>
                        )}
                      </td>
                    ))}
                  </tr>
                ))}
            </tbody>
          </table>
        )}
        {observed.size === 0 &&
          investigation.agents.some((agent) => agent.observed) && (
            <p className="metadata">
              Nenhuma observação de agente foi associada explicitamente a este
              trecho.
            </p>
          )}
        <p className="metadata">
          Consumo é registrado por agente
          {investigation.agents
            .filter((agent) => agent.observed)
            .map(
              (agent) =>
                ` · ${agentMeta(agent.agent).code}: ${describeConsumption(agent.consumed).label.toLowerCase()}`,
            )
            .join("")}
          . Ele não é atribuído a trechos específicos.
        </p>
      </div>
    </>
  );
}

function RefInspector({ ref }: { ref: RagRef }) {
  const entries = Object.entries(ref.fields);
  return (
    <>
      <p className="inspector-quote is-empty">
        <Unlink size={16} aria-hidden="true" />
        Não foi possível estabelecer uma associação inequívoca com os trechos
        recuperados.
      </p>
      <dl className="inspector-facts">
        <Fact label="Motivo" wide>
          {describeRagLink(ref.link.status)}
          {ref.link.status === "incompatible" && ` (${ref.link.reason})`}
          {ref.link.status === "ambiguous" &&
            ` (${ref.link.hitKeys.length} trechos com a mesma identidade)`}
        </Fact>
        <Fact label="Agente">
          {agentMeta(ref.agent).label} ({agentMeta(ref.agent).code})
        </Fact>
        <Fact label="Observação">{observationLabel(ref.observation)}</Fact>
        <Fact label="Forma" wide>
          {ref.form === "string" ? (
            <>
              Texto sem tipo: <code>{ref.raw as string}</code>
              <small>
                Sem campo tipado, o valor não é comparado a identificadores de
                trecho.
              </small>
            </>
          ) : entries.length === 0 ? (
            "Objeto sem campos reconhecidos"
          ) : (
            "Objeto estruturado"
          )}
        </Fact>
        {entries.map(([key, value]) => (
          <Fact key={key} label={key} wide>
            <code>{String(value)}</code>
          </Fact>
        ))}
        {ref.duplicate && (
          <Fact label="Repetição" wide>
            A mesma identidade aparece mais de uma vez nesta lista; todas as
            ocorrências são mantidas.
          </Fact>
        )}
      </dl>
    </>
  );
}

/** UX-03 — seção RAG: panorama, observações por agente e explorador. */
export function S50RagSection({
  document: doc,
}: {
  document: S50Document["document"];
}) {
  const investigation = useMemo(
    () => buildRagInvestigation(doc.rag),
    [doc.rag],
  );
  const items = useMemo(() => ragItems(investigation), [investigation]);
  const [filters, setFilters] = useState<RagFilters>(emptyRagFilters);
  const [selected, setSelected] = useState<string | null>(
    items[0]?.key ?? null,
  );
  const [origin, setOrigin] = useState<Origin | null>(null);
  const [focusTick, setFocusTick] = useState(0);
  const listHeading = useRef<HTMLHeadingElement>(null);
  const inspectorHeading = useRef<HTMLHeadingElement>(null);
  const [focusTarget, setFocusTarget] = useState<"list" | "inspector">("list");
  const visible = filterRagItems(investigation, items, filters);
  // Seleção derivada: se o filtro ocultar o item, o primeiro visível assume.
  const current =
    visible.find((item) => item.key === selected) ?? visible[0] ?? null;
  const observedAgents = investigation.agents.filter((agent) => agent.observed);
  const observationOptions = observations.filter(({ name }) =>
    investigation.agents.some((agent) => agent.lists[name].refs.length > 0),
  );
  useEffect(() => {
    if (focusTick === 0) return;
    const target =
      focusTarget === "list" ? listHeading.current : inspectorHeading.current;
    target?.scrollIntoView?.({
      block: "start",
      behavior: reducedMotion() ? "auto" : "smooth",
    });
    target?.focus({ preventScroll: true });
  }, [focusTick, focusTarget]);
  function showAgent(agent: RagAgent, triggerId: string) {
    setFilters({ ...emptyRagFilters, agent });
    setOrigin({ triggerId, label: "Voltar às observações por agente" });
    setFocusTarget("list");
    setFocusTick((tick) => tick + 1);
  }
  function filterByAgent(agent: RagAgent) {
    setFilters((current) => ({ ...current, agent }));
  }
  function select(key: string) {
    setSelected(key);
    if (window.matchMedia?.("(max-width: 68.75em)").matches) {
      setFocusTarget("inspector");
      setFocusTick((tick) => tick + 1);
    }
  }
  function returnToOrigin() {
    if (!origin) return;
    document.getElementById(origin.triggerId)?.focus();
    setOrigin(null);
  }
  const active =
    filters.agent !== "all" ||
    filters.observation !== "all" ||
    filters.correlation !== "all";
  const empty = items.length === 0;
  return (
    <Panel
      title="Contexto recuperado (RAG)"
      description="Trechos indexados recuperados como contexto complementar e o que cada agente registrou sobre eles. Contexto recuperado não é evidência do documento."
      className="rag-panel"
    >
      <S50RagOverview
        investigation={investigation}
        provenance={doc.validity.provenance}
        redacted={doc.validity.content_redacted}
      />
      <S50RagTrace agents={investigation.agents} showAgent={showAgent} />
      <section className="rag-explorer" aria-labelledby="rag-explorer-h">
        <div className="rag-explorer-head">
          <h3
            id="rag-explorer-h"
            ref={listHeading}
            tabIndex={-1}
            className="rag-subtitle"
          >
            Referências
          </h3>
          {origin && (
            <button
              type="button"
              className="button ghost"
              onClick={returnToOrigin}
            >
              <CornerDownLeft size={15} aria-hidden="true" /> {origin.label}
            </button>
          )}
        </div>
        {empty ? (
          <p className="findings-empty">
            {investigation.retrievalStatus === "SUCCEEDED"
              ? "A recuperação foi concluída sem retornar trechos, e nenhum agente registrou referências."
              : investigation.retrievalStatus === undefined
                ? "Nenhum metadado de recuperação foi retornado para este documento."
                : "Nenhum trecho ou referência disponível para inspeção."}{" "}
            Ausência de contexto não indica ausência de resistência.
          </p>
        ) : (
          <>
            <div
              className="findings-toolbar rag-toolbar"
              role="group"
              aria-label="Filtros das referências"
            >
              {observedAgents.length > 0 && (
                <div
                  className="segmented"
                  role="group"
                  aria-label="Agente das observações"
                >
                  <button
                    type="button"
                    aria-pressed={filters.agent === "all"}
                    onClick={() => setFilters({ ...filters, agent: "all" })}
                  >
                    Todos
                  </button>
                  {observedAgents.map((agent) => (
                    <button
                      key={agent.agent}
                      type="button"
                      aria-pressed={filters.agent === agent.agent}
                      onClick={() =>
                        setFilters({ ...filters, agent: agent.agent })
                      }
                    >
                      {agentMeta(agent.agent).code}
                    </button>
                  ))}
                </div>
              )}
              {observationOptions.length > 0 && (
                <label className="compact-field">
                  Observação
                  <select
                    value={filters.observation}
                    onChange={(event) =>
                      setFilters({
                        ...filters,
                        observation: event.target
                          .value as RagFilters["observation"],
                      })
                    }
                  >
                    <option value="all">Todas</option>
                    {observationOptions.map((item) => (
                      <option key={item.name} value={item.name}>
                        {item.label}
                      </option>
                    ))}
                  </select>
                </label>
              )}
              <label className="compact-field">
                Associação
                <select
                  value={filters.correlation}
                  onChange={(event) =>
                    setFilters({
                      ...filters,
                      correlation: event.target
                        .value as RagFilters["correlation"],
                    })
                  }
                >
                  <option value="all">Todas</option>
                  <option value="linked">Associadas a observações</option>
                  <option value="unlinked">Sem associação</option>
                </select>
              </label>
            </div>
            <p className="results-caption" role="status">
              <span>
                Mostrando {visible.length} de {items.length}{" "}
                {items.length === 1 ? "item" : "itens"}
                {filters.agent !== "all" &&
                  ` · ${agentMeta(filters.agent).label}`}
              </span>
              {active && (
                <button
                  type="button"
                  className="text-button"
                  onClick={() => setFilters(emptyRagFilters)}
                >
                  Limpar filtros
                </button>
              )}
            </p>
            {visible.length === 0 ? (
              <p className="findings-empty">
                Nenhum item corresponde aos filtros selecionados.
              </p>
            ) : (
              <div className="explorer-grid">
                <ol
                  className="evidence-index"
                  aria-label="Lista de referências RAG"
                >
                  {visible.map((item) => {
                    const isActive = item.key === current?.key;
                    return (
                      <li key={item.key}>
                        <button
                          type="button"
                          id={`rag-item-${item.key}`}
                          className={`evidence-item ${isActive ? "is-active" : ""} ${item.kind === "ref" ? "is-unmatched" : ""}`}
                          aria-pressed={isActive}
                          onClick={() => select(item.key)}
                        >
                          {item.kind === "hit" ? (
                            <HitSummary
                              hit={item.hit}
                              investigation={investigation}
                            />
                          ) : (
                            <RefSummary ref={item.ref} />
                          )}
                          {isActive && (
                            <span className="sr-only">, selecionado</span>
                          )}
                        </button>
                      </li>
                    );
                  })}
                </ol>
                <section
                  className="inspector-region"
                  aria-label="Inspetor de referência RAG"
                >
                  {current && (
                    <RagInspector
                      item={current}
                      investigation={investigation}
                      headingRef={inspectorHeading}
                      filterByAgent={filterByAgent}
                    />
                  )}
                </section>
              </div>
            )}
          </>
        )}
      </section>
    </Panel>
  );
}

function RagInspector({
  item,
  investigation,
  headingRef,
  filterByAgent,
}: {
  item: RagItem;
  investigation: RagInvestigation;
  headingRef: RefObject<HTMLHeadingElement | null>;
  filterByAgent: (agent: RagAgent) => void;
}) {
  return (
    <div className="inspector rag-inspector">
      <p className="eyebrow">
        {item.kind === "hit" ? "TRECHO RECUPERADO" : "REFERÊNCIA DE AGENTE"}
      </p>
      <h3 ref={headingRef} tabIndex={-1}>
        {item.kind === "hit" ? (
          <>
            <Gauge size={17} aria-hidden="true" />{" "}
            {item.hit.rank !== null
              ? `Trecho no rank ${item.hit.rank}`
              : "Trecho sem rank informado"}
          </>
        ) : (
          `${agentMeta(item.ref.agent).label} · ${observationLabel(item.ref.observation)}`
        )}
      </h3>
      {item.kind === "hit" ? (
        <HitInspector
          hit={item.hit}
          investigation={investigation}
          filterByAgent={filterByAgent}
        />
      ) : (
        <RefInspector ref={item.ref} />
      )}
      <p className="interpretation-note">
        Contexto recuperado é material complementar não confiável por padrão;
        não confirma eventos nem substitui as evidências do documento.
      </p>
      <details className="technical-details">
        <summary>Identificação técnica</summary>
        <pre className="raw-json">
          {JSON.stringify(
            item.kind === "hit" ? item.hit.raw : item.ref.raw,
            null,
            2,
          )}
        </pre>
      </details>
    </div>
  );
}

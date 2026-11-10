import { useEffect, useRef, useState, type RefObject } from "react";
import {
  CircleAlert,
  CornerDownLeft,
  Crosshair,
  Link2,
  MapPin,
  SearchCheck,
  TextQuote,
} from "lucide-react";
import { Panel, StatusPill } from "../components/ui";
import type {
  Evidence,
  Finding,
  Investigation,
} from "../services/s50-investigation";
import {
  describeCategory,
  describeEventState,
  describeEventType,
  describeEvidenceKind,
  describeQualifier,
  describeSpanField,
  stageNames,
} from "../services/s50-presentation";

type Stage = Evidence["stage"];
const stageOrder: Stage[] = ["classification", "extraction", "summarization"];
const stageShort: Record<Stage, string> = {
  classification: "Classificação",
  extraction: "Extração",
  summarization: "Sumarização",
};
/** O que a evidência permite e não permite afirmar, por etapa. */
const stageCaveat: Record<Stage, string> = {
  classification:
    "Trecho associado ao resultado de classificação; sozinho, não comprova a relevância do documento.",
  extraction:
    "Ocorrência textual registrada pela extração; não confirma evento epidemiológico.",
  summarization:
    "Trecho-fonte selecionado para o resumo; não comprova cada frase do resumo isoladamente.",
};

export interface Origin {
  triggerId: string;
  label: string;
  /** Achado de origem; permite revelá-lo se filtros ou limite o ocultarem. */
  findingKey?: string;
}

function preview(entry: Evidence) {
  if (entry.text) return entry.text;
  if (entry.span)
    return `Somente posição: ${describeSpanField(entry.span.field)}, ${entry.span.start}–${entry.span.end}`;
  return "Trecho e posição não disponibilizados";
}

function Inspector({
  entry,
  findings,
  referencedByA09,
  origin,
  returnToOrigin,
  goToFinding,
  headingRef,
}: {
  entry: Evidence | null;
  findings: Finding[];
  referencedByA09: boolean;
  origin: Origin | null;
  returnToOrigin: () => void;
  goToFinding: (key: string) => void;
  headingRef: RefObject<HTMLHeadingElement | null>;
}) {
  if (!entry)
    return (
      <div className="inspector is-empty">
        <h3 ref={headingRef} tabIndex={-1}>
          Nenhuma evidência selecionada
        </h3>
        <p className="metadata">
          Escolha uma evidência na lista para inspecionar trecho, posição e
          relações explícitas.
        </p>
      </div>
    );
  const negation = describeQualifier("negation", entry.negation);
  const uncertainty = describeQualifier("uncertainty", entry.uncertainty);
  const category = entry.category ? describeCategory(entry.category) : null;
  const eventType = describeEventType(entry.event_type ?? null);
  const state = describeEventState(entry.state ?? null);
  const technical: [string, string | undefined][] = [
    ["evidence_id", entry.evidence_id],
    ["stage", entry.stage],
    ["kind", entry.kind],
    ["mention_id", entry.mention_id],
    ["event_id", entry.event_id],
    ["rule_id", entry.rule_id],
    ["category", entry.category],
    ["event_type", entry.event_type],
    ["negation", entry.negation],
    ["uncertainty", entry.uncertainty],
    ["state", entry.state],
  ];
  return (
    <div className="inspector">
      {origin && (
        <button
          type="button"
          className="button ghost inspector-return"
          onClick={returnToOrigin}
        >
          <CornerDownLeft size={15} aria-hidden="true" /> {origin.label}
        </button>
      )}
      <p className="eyebrow">EVIDÊNCIA EM INSPEÇÃO</p>
      <h3 ref={headingRef} tabIndex={-1}>
        {describeEvidenceKind(entry.kind)}
      </h3>
      <div className="pill-row">
        <span className="agent-tag">
          {stageNames[entry.stage] ?? entry.stage}
        </span>
        {referencedByA09 && (
          <StatusPill
            value={{
              label: "Referenciada pela explicação A09",
              tone: "info",
              code: null,
            }}
          />
        )}
      </div>
      {entry.text ? (
        <blockquote className="inspector-quote">{entry.text}</blockquote>
      ) : (
        <p className="inspector-quote is-empty">
          <TextQuote size={16} aria-hidden="true" />
          {entry.span
            ? "Trecho literal não disponibilizado pela projeção; apenas a posição está disponível."
            : "Trecho literal e posição não disponibilizados pela projeção."}
        </p>
      )}
      <dl className="inspector-facts">
        <div>
          <dt>
            <MapPin size={13} aria-hidden="true" /> Posição
          </dt>
          <dd>
            {entry.span ? (
              <>
                {describeSpanField(entry.span.field)}, caracteres{" "}
                <span className="tabular">
                  {entry.span.start}–{entry.span.end}
                </span>
                <small>
                  Coordenadas do texto preparado; não equivalem a posições no
                  documento original.
                </small>
              </>
            ) : (
              "não informada"
            )}
          </dd>
        </div>
        {(category || entry.category) && (
          <div>
            <dt>Categoria</dt>
            <dd>{category ?? <code>{entry.category}</code>}</dd>
          </div>
        )}
        {entry.event_type && (
          <div>
            <dt>Tipo de evento</dt>
            <dd>{eventType ?? <code>{entry.event_type}</code>}</dd>
          </div>
        )}
        {entry.state && (
          <div>
            <dt>Estado</dt>
            <dd>{state ?? <code>{entry.state}</code>}</dd>
          </div>
        )}
        {(negation || uncertainty) && (
          <div className="fact-wide">
            <dt>Qualificadores</dt>
            <dd className="qualifier-line-pills">
              {negation && (
                <span>
                  Negação: {negation.label} <code>{negation.code}</code>
                </span>
              )}
              {uncertainty && (
                <span>
                  Incerteza: {uncertainty.label} <code>{uncertainty.code}</code>
                </span>
              )}
            </dd>
          </div>
        )}
      </dl>
      <div className="inspector-relations">
        <h4>Relações explícitas</h4>
        {findings.length === 0 ? (
          <p className="metadata">
            Nenhum achado vinculado explicitamente a esta evidência.
          </p>
        ) : (
          <ul>
            {findings.map((finding) => (
              <li key={finding.key}>
                <button
                  type="button"
                  className="text-button"
                  onClick={() => goToFinding(finding.key)}
                >
                  Ir {finding.kind === "event" ? "ao evento" : "à menção"}
                  {finding.text ? ` “${finding.text}”` : ""}
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
      <p className="interpretation-note">{stageCaveat[entry.stage]}</p>
      {entry.limitations && entry.limitations.length > 0 && (
        <p className="metadata">
          Limitações declaradas: {entry.limitations.join(" · ")}
        </p>
      )}
      <details className="technical-details">
        <summary>Identificação técnica</summary>
        <dl className="code-list">
          {technical
            .filter(([, value]) => value !== undefined)
            .map(([key, value]) => (
              <div key={key}>
                <dt>{key}</dt>
                <dd>
                  <code>{value}</code>
                </dd>
              </div>
            ))}
          {entry.span && (
            <div>
              <dt>span</dt>
              <dd>
                <code>
                  {entry.span.field}:{entry.span.start}–{entry.span.end}
                </code>
              </dd>
            </div>
          )}
        </dl>
      </details>
    </div>
  );
}

/** UX-02C — lista de evidências permitidas com inspetor contextual. */
export function S50EvidenceExplorer({
  investigation,
  findings,
  a09Ids,
  selected,
  select,
  origin,
  returnToOrigin,
  goToFinding,
  headingRef,
}: {
  investigation: Investigation;
  findings: ReadonlyMap<string, Finding>;
  a09Ids: ReadonlySet<string>;
  selected: string | null;
  select: (evidenceId: string) => void;
  origin: Origin | null;
  returnToOrigin: () => void;
  goToFinding: (key: string) => void;
  headingRef: RefObject<HTMLHeadingElement | null>;
}) {
  const [stage, setStage] = useState<Stage | "all">("all");
  const evidence = investigation.evidence;
  const stages = stageOrder.filter((name) =>
    evidence.some((entry) => entry.stage === name),
  );
  const visible =
    stage === "all"
      ? evidence
      : evidence.filter((entry) => entry.stage === stage);
  const current =
    selected && !investigation.duplicateEvidenceIds.has(selected)
      ? (evidence.find((entry) => entry.evidence_id === selected) ?? null)
      : null;
  const listRef = useRef<HTMLOListElement>(null);
  const currentId = current?.evidence_id;
  const currentStage = current?.stage;
  useEffect(() => {
    // Seleção vinda de um achado ou do A09 não pode ficar oculta pelo filtro.
    if (currentStage && stage !== "all" && currentStage !== stage)
      setStage("all");
  }, [currentStage, stage]);
  useEffect(() => {
    // Mantém o item selecionado visível dentro da lista, sem rolar a página.
    const list = listRef.current;
    const item = list?.querySelector<HTMLElement>(".evidence-item.is-active");
    if (!list || !item) return;
    const delta =
      item.getBoundingClientRect().top - list.getBoundingClientRect().top;
    if (delta < 0 || delta + item.offsetHeight > list.clientHeight)
      list.scrollTop += delta - 8;
  }, [currentId, stage]);
  const linkedFindings = current
    ? (investigation.findingsByEvidence.get(current.evidence_id) ?? []).flatMap(
        (key) => {
          const finding = findings.get(key);
          return finding ? [finding] : [];
        },
      )
    : [];
  return (
    <Panel
      title="Evidências permitidas"
      description="Trechos e posições liberados pela projeção de origem. Selecione uma evidência para inspecionar suas relações explícitas."
      className="evidence-explorer"
    >
      {evidence.length === 0 ? (
        <p className="findings-empty">
          {investigation.redacted
            ? "Evidências redigidas pelos direitos de exibição."
            : "Nenhuma evidência exibível para este documento."}
        </p>
      ) : (
        <>
          {stages.length > 1 && (
            <div
              className="segmented"
              role="group"
              aria-label="Etapa das evidências exibidas"
            >
              <button
                type="button"
                aria-pressed={stage === "all"}
                onClick={() => setStage("all")}
              >
                Todas <span className="count">{evidence.length}</span>
              </button>
              {stages.map((name) => (
                <button
                  key={name}
                  type="button"
                  aria-pressed={stage === name}
                  onClick={() => setStage(name)}
                >
                  {stageShort[name]}{" "}
                  <span className="count">
                    {evidence.filter((entry) => entry.stage === name).length}
                  </span>
                </button>
              ))}
            </div>
          )}
          <div className="explorer-grid">
            <ol
              ref={listRef}
              className="evidence-index"
              aria-label="Lista de evidências"
            >
              {visible.map((entry, index) => {
                const active = entry.evidence_id === current?.evidence_id;
                const linked = investigation.findingsByEvidence.has(
                  entry.evidence_id,
                );
                const qualified =
                  entry.negation === "explicit" ||
                  entry.uncertainty === "explicit";
                return (
                  <li
                    key={`${entry.evidence_id}-${index}`}
                    id={`evidence-${entry.evidence_id}`}
                  >
                    <button
                      type="button"
                      id={`evidence-item-${entry.evidence_id}`}
                      className={`evidence-item ${active ? "is-active" : ""}`}
                      aria-pressed={active}
                      onClick={() => select(entry.evidence_id)}
                    >
                      <span className="evidence-item-head">
                        <span className="agent-tag">
                          {stageShort[entry.stage]}
                        </span>
                        <span>{describeEvidenceKind(entry.kind)}</span>
                      </span>
                      <span
                        className={`evidence-item-text ${entry.text ? "" : "is-empty"}`}
                      >
                        {preview(entry)}
                      </span>
                      {(linked ||
                        qualified ||
                        a09Ids.has(entry.evidence_id)) && (
                        <span className="evidence-item-flags">
                          {linked && (
                            <span>
                              <Link2 size={12} aria-hidden="true" /> achado
                              vinculado
                            </span>
                          )}
                          {qualified && (
                            <span className="flag-attention">
                              <CircleAlert size={12} aria-hidden="true" />{" "}
                              qualificador explícito
                            </span>
                          )}
                          {a09Ids.has(entry.evidence_id) && (
                            <span className="flag-info">
                              <SearchCheck size={12} aria-hidden="true" /> A09
                            </span>
                          )}
                        </span>
                      )}
                      {active && <span className="sr-only">, selecionada</span>}
                    </button>
                  </li>
                );
              })}
            </ol>
            <section
              className="inspector-region"
              aria-label="Inspetor de evidência"
            >
              <Inspector
                entry={current}
                findings={linkedFindings}
                referencedByA09={
                  current ? a09Ids.has(current.evidence_id) : false
                }
                origin={origin}
                returnToOrigin={returnToOrigin}
                goToFinding={goToFinding}
                headingRef={headingRef}
              />
            </section>
          </div>
          {investigation.duplicateEvidenceIds.size > 0 && (
            <p className="metadata">
              <Crosshair size={13} aria-hidden="true" /> Há identificadores de
              evidência repetidos nesta projeção; essas evidências não podem ser
              selecionadas com segurança.
            </p>
          )}
        </>
      )}
    </Panel>
  );
}

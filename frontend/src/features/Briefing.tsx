import { useEffect, useMemo, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { BookOpenCheck, FileSearch, Link2, ShieldAlert } from "lucide-react";
import {
  Badge,
  ErrorState,
  labelText,
  LoadingState,
  PageHeader,
  Panel,
  StatCard,
} from "../components/ui";
import { SafeText } from "../components/SafeText";
import { briefingApi } from "../services/api";
import type {
  BriefingDocument,
  BriefingFinding,
  BriefingOverview,
  BriefingPeriodSummary,
  BriefingProvenance,
  BriefingSource,
  VerificationClass,
} from "../services/briefing-contracts";
import { S51Pane, type Reading } from "./A09Queue";
import { BriefingAnalysis } from "./BriefingAnalysis";
import { PilotAnalysis, PilotTab } from "./BriefingPilot";

/**
 * Briefing ARIES (E2): reúne o acervo ChatGPT (material externo, nunca
 * evidência nem gold), o E23 e os resultados ARIES já selados. A página só
 * exibe o registro selado; nada é processado, classificado ou resumido aqui.
 */
type Tab = "reports" | "documents" | "pilot" | "archive";
type Processing = "" | "processed" | "pilot" | "not-processed";
type Filters = {
  provenance: "" | BriefingProvenance;
  verification: "" | VerificationClass;
  processing: Processing;
};
const emptyFilters: Filters = {
  provenance: "",
  verification: "",
  processing: "",
};

export const provenanceText: Record<
  BriefingProvenance,
  { label: string; tone: "teal" | "warning" | "neutral" | "error" }
> = {
  AUTOMATED_EXECUTION_CONFIRMED: {
    label: "Execução automática comprovada",
    tone: "teal",
  },
  RETROSPECTIVE_RECONSTRUCTION: {
    label: "Reconstrução retrospectiva",
    tone: "warning",
  },
  REPORT_WITHOUT_EXECUTION_EVIDENCE: {
    label: "Reporte sem evidência de execução",
    tone: "neutral",
  },
  NO_TEXT_RECOVERED: { label: "Sem texto recuperado", tone: "error" },
};
const completenessText: Record<string, string> = {
  FULL: "texto completo",
  PARTIAL: "texto parcial",
  SUMMARY_ONLY: "apenas síntese",
  MENTION_ONLY: "apenas menção",
};
export const verificationText: Record<
  VerificationClass,
  { label: string; tone: "teal" | "warning" | "error" }
> = {
  VERIFIED: { label: "Metadados verificados", tone: "teal" },
  PENDING: { label: "Verificação pendente", tone: "warning" },
  FAILED: { label: "Acesso falhou", tone: "error" },
};
const findingProvenanceText: Record<string, string> = {
  EXTERNAL_SYNTHESIS: "síntese do ChatGPT",
  EXTERNAL_RESEARCH_RECORD: "registro de pesquisa externo",
  PRIMARY_DOCUMENT_EXCERPT_RECORDED:
    "trecho de documento registrado na exportação",
};
const humanize = (code: string) =>
  code.charAt(0) + code.slice(1).toLowerCase().replaceAll("_", " ");
const date = (value: string | null) =>
  value ? value.slice(0, 10).split("-").reverse().join("/") : "não registrada";

export function Briefing() {
  const client = useQueryClient();
  useEffect(
    () => () => {
      void client.cancelQueries({ queryKey: ["briefing"] });
      void client.cancelQueries({ queryKey: ["briefing-pilot"] });
    },
    [client],
  );
  const overview = useQuery({
    queryKey: ["briefing", "overview"],
    queryFn: ({ signal }) => briefingApi.overview(signal),
  });
  return (
    <div className="s50-page briefing-page">
      <PageHeader eyebrow="VIGILÂNCIA · E2" title="Briefing ARIES">
        Reúne os reportes semanais e achados recuperados do ChatGPT, as fontes
        que eles citam e os documentos do E23 já analisados pelos agentes ARIES.
        O conteúdo do ChatGPT é material externo: não é evidência primária nem
        referência de qualidade. Nada é processado de novo nesta página.
      </PageHeader>
      {overview.isPending ? (
        <LoadingState />
      ) : overview.isError ? (
        <ErrorState
          error={overview.error}
          retry={() => void overview.refetch()}
        />
      ) : (
        <Workspace overview={overview.data} />
      )}
    </div>
  );
}

function Workspace({ overview }: { overview: BriefingOverview }) {
  const [tab, setTab] = useState<Tab>("reports");
  const [period, setPeriod] = useState<string | null>(null);
  const [filters, setFilters] = useState<Filters>(emptyFilters);
  const [reading, setReading] = useState<Reading | null>(null);
  const [analysis, setAnalysis] = useState<{
    example: string;
    trigger: string;
  } | null>(null);
  const [pilot, setPilot] = useState<{ id: string; trigger: string } | null>(
    null,
  );
  const restore = useRef<string | null>(null);
  useEffect(() => {
    if (reading !== null || restore.current === null) return;
    document.getElementById(restore.current)?.focus();
    restore.current = null;
  }, [reading]);
  const documents = useMemo(
    () => new Map(overview.documents.map((d) => [d.example_id, d])),
    [overview.documents],
  );
  function openDocument(
    example: string,
    condition: "C0" | "C1-v2",
    trigger: string,
  ) {
    const view = documents.get(example)?.conditions[condition];
    if (!view) return;
    setReading({ condition, id: view.query_identity, evidence: null, trigger });
  }
  function closeDocument() {
    restore.current = reading?.trigger ?? null;
    setReading(null);
  }
  function openAnalysis(example: string, trigger: string) {
    setReading(null);
    setPilot(null);
    setAnalysis({ example, trigger });
  }
  function openPilot(id: string, trigger: string) {
    setReading(null);
    setAnalysis(null);
    setPilot({ id, trigger });
  }
  function closePilot() {
    const trigger = pilot?.trigger ?? null;
    setPilot(null);
    if (trigger) setTimeout(() => document.getElementById(trigger)?.focus());
  }
  function closeAnalysis() {
    const trigger = analysis?.trigger ?? null;
    setAnalysis(null);
    if (trigger) setTimeout(() => document.getElementById(trigger)?.focus());
  }
  const analysed = analysis ? documents.get(analysis.example) : undefined;
  const tabs: [Tab, string, string][] = [
    [
      "reports",
      "Reportes semanais",
      `${overview.periods.length} períodos recuperados`,
    ],
    [
      "documents",
      "Documentos E23",
      `${overview.documents.length} analisados pelo ARIES`,
    ],
    [
      "pilot",
      "Piloto E3-B",
      overview.stats.pilot === null
        ? "não configurado"
        : `${overview.stats.pilot.displayable} documentos reais exibíveis`,
    ],
    [
      "archive",
      "Acervo complementar",
      `${overview.archive.findings} achados fora dos reportes`,
    ],
  ];
  return (
    <>
      <Context overview={overview} />
      <fieldset className="source-picker briefing-tabs">
        <legend>Visão do Briefing</legend>
        <div className="source-options">
          {tabs.map(([value, name, description]) => (
            <label
              key={value}
              className={`source-option ${tab === value ? "is-selected" : ""}`}
            >
              <input
                type="radio"
                name="briefing-tab"
                value={value}
                checked={tab === value}
                onChange={() => {
                  setTab(value);
                  setReading(null);
                  setAnalysis(null);
                  setPilot(null);
                }}
              />
              <span>
                <strong>{name}</strong>
                <small>{description}</small>
              </span>
            </label>
          ))}
        </div>
      </fieldset>
      {tab === "reports" && (
        <>
          <FilterBar filters={filters} change={setFilters} withProvenance />
          <PeriodList
            periods={overview.periods.filter(
              (p) =>
                !filters.provenance ||
                p.provenance_class === filters.provenance,
            )}
            selected={period}
            open={setPeriod}
          />
          <ThemesPanel
            periods={overview.periods.filter(
              (p) =>
                !filters.provenance ||
                p.provenance_class === filters.provenance,
            )}
          />
          {period && (
            <PeriodDetail
              key={period}
              period={period}
              binding={overview.briefing_sha256}
              filters={filters}
              documents={documents}
              openAnalysis={openAnalysis}
              openPilot={openPilot}
              close={() => setPeriod(null)}
            />
          )}
        </>
      )}
      {tab === "documents" && (
        <DocumentTable
          documents={overview.documents}
          openDocument={openDocument}
          openAnalysis={openAnalysis}
        />
      )}
      {tab === "archive" && (
        <>
          <FilterBar filters={filters} change={setFilters} />
          <PeriodDetail
            period="archive"
            binding={overview.briefing_sha256}
            filters={filters}
            documents={documents}
            openAnalysis={openAnalysis}
            openPilot={openPilot}
          />
        </>
      )}
      {tab === "pilot" && (
        <PilotTab binding={overview.briefing_sha256} openAnalysis={openPilot} />
      )}
      {pilot && (
        <PilotAnalysis
          key={pilot.id}
          id={pilot.id}
          binding={overview.briefing_sha256}
          close={closePilot}
        />
      )}
      {analysis && analysed && (
        <BriefingAnalysis
          key={analysis.example}
          document={analysed}
          close={closeAnalysis}
          openDocument={(condition, trigger) =>
            openDocument(analysis.example, condition, trigger)
          }
        />
      )}
      {reading && (
        <S51Pane
          key={`${reading.condition}:${reading.id}`}
          reading={reading}
          close={closeDocument}
        />
      )}
    </>
  );
}

function Context({ overview }: { overview: BriefingOverview }) {
  const { stats } = overview;
  const verification = stats.sources.verification;
  return (
    <Panel
      title="Panorama do acervo"
      description={`Registro selado gerado em ${date(overview.generated_at)}. Contagens de registros, não de resultados científicos confirmados.`}
    >
      <div className="stats-grid s50-stats">
        <StatCard
          label="Achados nos reportes"
          value={stats.findings_in_reports}
          note={`${stats.periods} períodos; ${stats.findings_outside_reports} achados fora dos reportes`}
          icon={<BookOpenCheck size={18} aria-hidden="true" />}
        />
        <StatCard
          label="Fontes citadas"
          value={stats.sources.sources}
          note={`${verification.VERIFIED ?? 0} verificadas, ${verification.PENDING ?? 0} pendentes, ${verification.FAILED ?? 0} com acesso falho`}
          icon={<Link2 size={18} aria-hidden="true" />}
        />
        <StatCard
          label="Documentos analisados pelo ARIES"
          value={stats.e23_documents}
          note={`E23; ${stats.e23_in_weekly_reports} citados em reportes semanais`}
          icon={<FileSearch size={18} aria-hidden="true" />}
        />
        <StatCard
          label="Citadas sem documento ARIES exibível"
          value={stats.sources_in_reports_not_processed}
          note={`De ${stats.report_coverage.cited_in_reports} fontes citadas nos reportes (diretamente ou por achado), ${stats.report_coverage.processed} correspondem a documento E23 analisado e exibível agora`}
          icon={<ShieldAlert size={18} aria-hidden="true" />}
        />
        {stats.pilot && (
          <StatCard
            label="Documentos do piloto E3-B"
            value={stats.pilot.displayable}
            note={`População separada do E23: ${stats.pilot.admitted ?? "—"} admitidos, ${stats.pilot.not_displayable ?? "—"} não exibíveis por direitos agora, ${stats.pilot.linked_sources} fontes ChatGPT vinculadas; pipeline determinístico, sem validação científica independente`}
            icon={<FileSearch size={18} aria-hidden="true" />}
          />
        )}
      </div>
      {!overview.display_revalidated && (
        <p className="notice redaction-notice">
          Direitos de exibição do E23 não puderam ser revalidados agora;
          títulos, datas e resultados por documento estão ocultos.
        </p>
      )}
      <details className="technical-details briefing-limitations">
        <summary>Limitações do Briefing</summary>
        <ul className="plain-list">
          {overview.limitations.map((text) => (
            <li key={text}>{text}</li>
          ))}
        </ul>
        <p className="metadata">
          Sem alertas, sem avaliação científica e sem chamadas a modelos de
          linguagem.
        </p>
      </details>
    </Panel>
  );
}

function FilterBar({
  filters,
  change,
  withProvenance = false,
}: {
  filters: Filters;
  change: (next: Filters) => void;
  withProvenance?: boolean;
}) {
  return (
    <div className="s50-toolbar briefing-filters">
      {withProvenance && (
        <label>
          Proveniência do reporte
          <select
            value={filters.provenance}
            onChange={(event) =>
              change({
                ...filters,
                provenance: event.target.value as Filters["provenance"],
              })
            }
          >
            <option value="">Todas</option>
            {Object.entries(provenanceText).map(([code, info]) => (
              <option key={code} value={code}>
                {info.label}
              </option>
            ))}
          </select>
        </label>
      )}
      <label>
        Verificação da fonte
        <select
          value={filters.verification}
          onChange={(event) =>
            change({
              ...filters,
              verification: event.target.value as Filters["verification"],
            })
          }
        >
          <option value="">Todas</option>
          {Object.entries(verificationText).map(([code, info]) => (
            <option key={code} value={code}>
              {info.label}
            </option>
          ))}
        </select>
      </label>
      <label>
        Processamento ARIES
        <select
          value={filters.processing}
          onChange={(event) =>
            change({ ...filters, processing: event.target.value as Processing })
          }
        >
          <option value="">Todos</option>
          <option value="processed">Com documento ARIES exibível</option>
          <option value="pilot">Com documento do piloto E3-B exibível</option>
          <option value="not-processed">Sem documento ARIES exibível</option>
        </select>
      </label>
    </div>
  );
}

function PeriodList({
  periods,
  selected,
  open,
}: {
  periods: BriefingPeriodSummary[];
  selected: string | null;
  open: (id: string) => void;
}) {
  if (periods.length === 0)
    return (
      <Panel title="Reportes semanais">
        <p className="metadata">Nenhum reporte com essa proveniência.</p>
      </Panel>
    );
  return (
    <Panel
      title="Reportes semanais"
      description="Um período por reporte recuperado. A proveniência vem do que foi efetivamente registrado na exportação."
    >
      <div className="table-scroll">
        <table className="data-table s50-table briefing-periods">
          <caption className="sr-only">Reportes semanais do ChatGPT</caption>
          <thead>
            <tr>
              <th scope="col">Data do reporte</th>
              <th scope="col">Proveniência</th>
              <th scope="col">Achados</th>
              <th scope="col">Fontes</th>
              <th scope="col">Analisadas pelo ARIES</th>
              <th scope="col">
                <span className="sr-only">Ação</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {periods.map((p) => {
              const info = provenanceText[p.provenance_class];
              return (
                <tr key={p.period_id}>
                  <td data-label="Data do reporte">
                    <strong>{date(p.report_date)}</strong>
                    <span className="metadata">
                      {" "}
                      · {completenessText[p.completeness]}
                    </span>
                  </td>
                  <td data-label="Proveniência">
                    <Badge tone={info.tone}>{info.label}</Badge>
                  </td>
                  <td data-label="Achados">{p.stats.findings}</td>
                  <td data-label="Fontes">{p.stats.sources}</td>
                  <td data-label="Analisadas pelo ARIES">
                    {p.stats.aries_processed}
                  </td>
                  <td className="action-cell">
                    <button
                      id={`briefing-open-${p.period_id}`}
                      className={`button ${selected === p.period_id ? "" : "primary"}`}
                      onClick={() => open(p.period_id)}
                      aria-label={`Abrir o reporte de ${date(p.report_date)}`}
                    >
                      {selected === p.period_id ? "Aberto" : "Abrir"}
                    </button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </Panel>
  );
}

function matches(
  finding: BriefingFinding,
  sources: Map<string, BriefingSource>,
  filters: Filters,
) {
  const cited = finding.sources
    .map((s) => sources.get(s))
    .filter((s) => s !== undefined);
  if (
    filters.verification &&
    !cited.some((s) => s.verification_class === filters.verification)
  )
    return false;
  if (
    filters.processing === "processed" &&
    finding.aries_documents.length === 0
  )
    return false;
  if (filters.processing === "pilot" && finding.pilot_documents.length === 0)
    return false;
  if (
    filters.processing === "not-processed" &&
    (finding.aries_documents.length > 0 || finding.pilot_documents.length > 0)
  )
    return false;
  return true;
}

function PeriodDetail({
  period,
  binding,
  filters,
  documents,
  openAnalysis,
  openPilot,
  close,
}: {
  period: string;
  binding: string;
  filters: Filters;
  documents: Map<string, BriefingDocument>;
  openAnalysis: (example: string, trigger: string) => void;
  openPilot: (id: string, trigger: string) => void;
  close?: () => void;
}) {
  const detail = useQuery({
    queryKey: ["briefing", binding, "period", period],
    queryFn: ({ signal }) => briefingApi.period(period, binding, signal),
  });
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    if (detail.data && close) heading.current?.focus();
  }, [detail.data, close]);
  if (detail.isPending) return <LoadingState />;
  if (detail.isError)
    return (
      <ErrorState error={detail.error} retry={() => void detail.refetch()} />
    );
  const value = detail.data.period;
  const sources = new Map(detail.data.sources.map((s) => [s.source_id, s]));
  const findings = value.findings.filter((f) => matches(f, sources, filters));
  const isReport = "provenance_class" in value;
  return (
    <section
      className="s50-detail briefing-detail"
      aria-labelledby="briefing-detail-title"
    >
      <div className="detail-hero">
        <div className="detail-hero-top">
          <div>
            <p className="eyebrow">
              {isReport ? "REPORTE CHATGPT" : "ACERVO COMPLEMENTAR"}
            </p>
            <h2 id="briefing-detail-title" ref={heading} tabIndex={-1}>
              {isReport ? value.title : "Achados fora dos reportes semanais"}
            </h2>
          </div>
          {close && (
            <button className="button ghost" onClick={close}>
              Fechar
            </button>
          )}
        </div>
        {isReport && (
          <div className="pill-row">
            <Badge tone={provenanceText[value.provenance_class].tone}>
              {provenanceText[value.provenance_class].label}
            </Badge>
            <Badge>{completenessText[value.completeness]}</Badge>
          </div>
        )}
        {isReport && (
          <dl className="s51-fact-list">
            <div>
              <dt>Data do reporte</dt>
              <dd>{date(value.report_date)}</dd>
            </div>
            <div>
              <dt>Geração</dt>
              <dd>
                {value.generated_at
                  ? `${date(value.generated_at)} (registrada na exportação)`
                  : "sem data de geração comprovada"}
              </dd>
            </div>
            <div>
              <dt>Recuperação</dt>
              <dd>{date(value.recovered_at)}</dd>
            </div>
          </dl>
        )}
        <p className="metadata">
          {findings.length} de {value.findings.length} achados exibidos ·{" "}
          {value.stats.sources} fontes citadas, {value.stats.aries_processed}{" "}
          com documento E23 analisado pelo ARIES
          {value.stats.pilot_processed > 0 &&
            `, ${value.stats.pilot_processed} com documento do piloto E3-B`}
          .
        </p>
      </div>
      {isReport && completenessNotice[value.completeness] && (
        <p className="notice">{completenessNotice[value.completeness]}</p>
      )}
      {isReport && value.limitations.length > 0 && (
        <Panel title="Limitações registradas na exportação">
          <ul className="plain-list">
            {value.limitations.map((text) => (
              <li key={text}>{text}</li>
            ))}
          </ul>
        </Panel>
      )}
      {isReport && value.original_text && (
        <details className="technical-details briefing-original">
          <summary>
            Texto original do reporte (síntese externa do ChatGPT)
          </summary>
          <SafeText text={value.original_text} className="summary-text" />
        </details>
      )}
      <ul className="plain-list briefing-findings">
        {findings.map((finding) => (
          <FindingItem
            key={finding.finding_id}
            finding={finding}
            sources={sources}
            documents={documents}
            openAnalysis={openAnalysis}
            openPilot={openPilot}
          />
        ))}
      </ul>
      {findings.length === 0 && (
        <p className="metadata">Nenhum achado corresponde aos filtros.</p>
      )}
    </section>
  );
}

const completenessNotice: Record<string, string | null> = {
  FULL: null,
  PARTIAL:
    "Texto recuperado parcialmente: o início do reporte não foi recuperado.",
  SUMMARY_ONLY:
    "O texto original não foi recuperado; os achados vêm de síntese posterior.",
  MENTION_ONLY:
    "O reporte só é mencionado em outro registro; nenhum texto foi recuperado.",
};

/**
 * Escopos distintos, sem novo rótulo: o A05 julga pertinência para
 * resistência antimicrobiana; o reporte do ChatGPT acompanha Saúde Única de
 * forma mais ampla. A diferença é descrita, não tratada como erro.
 */
function ScopeNote({ document }: { document: BriefingDocument }) {
  const c0 = a05Text(document.conditions.C0?.stages);
  const c1 = a05Text(document.conditions["C1-v2"]?.stages);
  const outOfScope = [c0, c1].includes("Irrelevante");
  return (
    <p className="metadata briefing-scope">
      Pertinência AMR atribuída pelo A05: C0 {c0} · C1-v2 {c1}.
      {outOfScope &&
        " O A05 avalia relação com resistência antimicrobiana; o destaque de Saúde Única no reporte tem outro escopo e não indica erro de classificação."}
    </p>
  );
}

function FindingItem({
  finding,
  sources,
  documents,
  openAnalysis,
  openPilot,
}: {
  finding: BriefingFinding;
  sources: Map<string, BriefingSource>;
  documents: Map<string, BriefingDocument>;
  openAnalysis: (example: string, trigger: string) => void;
  openPilot: (id: string, trigger: string) => void;
}) {
  return (
    <li className="briefing-finding">
      <p className="eyebrow">
        {humanize(finding.type)} ·{" "}
        {findingProvenanceText[finding.provenance_class]}
      </p>
      <h3>{finding.title}</h3>
      <p className="metadata">
        Publicação: {date(finding.publication_date)} · identificado em{" "}
        {date(finding.identified_at)}
      </p>
      {finding.one_health_dimensions.length > 0 && (
        <p className="metadata">
          Dimensões de Saúde Única registradas pelo ChatGPT:{" "}
          {finding.one_health_dimensions.join(", ")}
        </p>
      )}
      <SafeText text={finding.description} />
      {finding.limitations_uncertainties && (
        <div className="metadata">
          <strong>Limitações registradas:</strong>
          <SafeText text={finding.limitations_uncertainties} />
        </div>
      )}
      <ul className="plain-list briefing-sources">
        {finding.sources.map((id) => {
          const source = sources.get(id);
          if (!source) return null;
          const info = verificationText[source.verification_class];
          const document = source.e23 ? documents.get(source.e23) : undefined;
          const trigger = `briefing-doc-${finding.finding_id}-${id}`;
          return (
            <li key={id}>
              <Badge tone={info.tone}>{info.label}</Badge>{" "}
              {source.url ? (
                <a
                  className="text-link"
                  href={source.url}
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  {source.title ?? source.url}
                </a>
              ) : (
                <span>{source.title ?? "Fonte sem título registrado"}</span>
              )}
              {source.doi && (
                <span className="metadata"> · DOI {source.doi}</span>
              )}
              {document?.conditions.C0 ? (
                <button
                  id={trigger}
                  className="text-button"
                  onClick={() => openAnalysis(document.example_id, trigger)}
                >
                  Analisado pelo ARIES · ver análise
                </button>
              ) : null}
              {source.pilot_document && (
                <button
                  id={`${trigger}-pilot`}
                  className="text-button"
                  onClick={() =>
                    openPilot(source.pilot_document!, `${trigger}-pilot`)
                  }
                >
                  Processado no piloto E3-B · ver análise
                </button>
              )}
              {document?.conditions.C0 ? (
                <ScopeNote document={document} />
              ) : source.pilot_document ? null : (
                <span className="metadata">
                  {" "}
                  · sem documento ARIES exibível
                </span>
              )}
            </li>
          );
        })}
      </ul>
    </li>
  );
}

const stageValue = (
  stages: Record<string, Record<string, unknown>> | undefined,
  name: string,
  key: string,
) => {
  const value = stages?.[name]?.[key];
  return typeof value === "string" || typeof value === "number"
    ? String(value)
    : "—";
};
/** Rótulo A05 legível; sem rótulo, mostra abstenção ou o estado da etapa. */
const a05Text = (
  stages: Record<string, Record<string, unknown>> | undefined,
) => {
  const stage = stages?.A05;
  if (!stage) return "—";
  const decision = typeof stage.decision === "string" ? stage.decision : null;
  const label = typeof stage.label === "string" ? stage.label : null;
  if (decision === "abstained" || label !== null)
    return labelText(decision, label);
  // Documento redigido: a etapa concluiu, mas o rótulo não é exibível agora.
  if (stage.status === "SUCCEEDED") return "não exibível";
  return typeof stage.status === "string" ? humanize(stage.status) : "—";
};

const a05Names: Record<string, string> = {
  relevant: "relevante",
  irrelevant: "irrelevante",
  abstained: "abstenção",
  unavailable: "indisponível",
};
const listCounts = (
  values: Record<string, number>,
  name: (key: string) => string = (key) => key,
) =>
  Object.entries(values)
    .map(([key, value]) => `${name(key)} ${value}`)
    .join(", ") || "—";

/**
 * AMR × Saúde Única por período, em três colunas que não se misturam:
 * dimensões registradas pelo ChatGPT, destaque editorial do reporte (tipos de
 * achado) e pertinência AMR atribuída pelo A05 aos documentos exibíveis.
 */
function ThemesPanel({ periods }: { periods: BriefingPeriodSummary[] }) {
  if (periods.length === 0) return null;
  return (
    <Panel
      title="AMR × Saúde Única por período"
      description="Três dimensões distintas, sem rótulo novo: o que o ChatGPT registrou, o que o reporte destacou e o que o A05 atribuiu aos documentos ARIES exibíveis. Divergência entre elas é diferença de escopo, não erro."
    >
      <div className="table-scroll">
        <table className="data-table s50-table briefing-themes">
          <caption className="sr-only">AMR e Saúde Única por período</caption>
          <thead>
            <tr>
              <th scope="col">Reporte</th>
              <th scope="col">Saúde Única (registro do ChatGPT)</th>
              <th scope="col">Destaque editorial (tipos de achado)</th>
              <th scope="col">Pertinência AMR (A05) C0 / C1-v2</th>
            </tr>
          </thead>
          <tbody>
            {periods.map((p) => (
              <tr key={p.period_id}>
                <td data-label="Reporte">{date(p.report_date)}</td>
                <td data-label="Saúde Única (registro do ChatGPT)">
                  {listCounts(p.themes.one_health_dimensions)}
                  <span className="metadata">
                    {" "}
                    · {p.themes.findings_with_dimensions} de {p.stats.findings}{" "}
                    achados com dimensão registrada
                  </span>
                </td>
                <td data-label="Destaque editorial (tipos de achado)">
                  {listCounts(p.stats.finding_types, humanize)}
                </td>
                <td data-label="Pertinência AMR (A05) C0 / C1-v2">
                  {p.themes.aries_documents === 0
                    ? "sem documento ARIES exibível"
                    : `${listCounts(p.themes.a05_pertinence.C0, (k) => a05Names[k] ?? k)} / ${listCounts(p.themes.a05_pertinence["C1-v2"], (k) => a05Names[k] ?? k)}`}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Panel>
  );
}

function DocumentTable({
  documents,
  openDocument,
  openAnalysis,
}: {
  documents: BriefingDocument[];
  openDocument: (
    example: string,
    condition: "C0" | "C1-v2",
    trigger: string,
  ) => void;
  openAnalysis: (example: string, trigger: string) => void;
}) {
  return (
    <Panel
      title="Documentos E23 analisados pelo ARIES"
      description="Seleção histórica S51-A, não coleta dos agentes. Resultados C0 e C1-v2 selados e encaminhamento consultivo A09 (sem alerta, sem risco calibrado)."
    >
      <div className="table-scroll">
        <table className="data-table s50-table s51-table briefing-documents">
          <caption className="sr-only">
            Documentos E23 e menções no acervo ChatGPT
          </caption>
          <thead>
            <tr>
              <th scope="col">Documento</th>
              <th scope="col">Pertinência AMR (A05) C0 / C1-v2</th>
              <th scope="col">A06 menções C0</th>
              <th scope="col">A08 trechos C0</th>
              <th scope="col">A09 consultiva C0</th>
              <th scope="col">Acervo ChatGPT</th>
              <th scope="col">
                <span className="sr-only">Ação</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {documents.map((doc) => {
              const c0 = doc.conditions.C0?.stages;
              const c1 = doc.conditions["C1-v2"]?.stages;
              const a09 = doc.a09.C0;
              return (
                <tr key={doc.example_id}>
                  <td data-label="Documento">
                    <strong>{doc.title ?? "Título não exibível"}</strong>
                    <span className="metadata">
                      {" "}
                      · posição {doc.rank ?? "—"} · {humanize(doc.category)}
                    </span>
                  </td>
                  <td data-label="Pertinência AMR (A05) C0 / C1-v2">
                    {a05Text(c0)} / {a05Text(c1)}
                  </td>
                  <td data-label="A06 menções C0">
                    {stageValue(c0, "A06", "mentions")}
                  </td>
                  <td data-label="A08 trechos C0">
                    {stageValue(c0, "A08", "summary_spans")}
                  </td>
                  <td data-label="A09 consultiva C0">
                    {a09
                      ? `${humanize(a09.routing)}${a09.score === null ? "" : ` · S34 ${a09.score}`}`
                      : "—"}
                  </td>
                  <td data-label="Acervo ChatGPT">
                    {doc.chatgpt.findings.length} achados
                    {doc.chatgpt.periods.length > 0 &&
                      ` · reportes ${doc.chatgpt.periods.map(date).join(", ")}`}
                  </td>
                  <td className="action-cell">
                    <button
                      id={`briefing-analysis-${doc.example_id}`}
                      className="button primary"
                      onClick={() =>
                        openAnalysis(
                          doc.example_id,
                          `briefing-analysis-${doc.example_id}`,
                        )
                      }
                      aria-label={`Ver a análise ARIES da posição ${doc.rank ?? ""}`}
                    >
                      Análise
                    </button>
                    {doc.conditions.C0 && (
                      <button
                        id={`briefing-e23-${doc.example_id}`}
                        className="button ghost"
                        onClick={() =>
                          openDocument(
                            doc.example_id,
                            "C0",
                            `briefing-e23-${doc.example_id}`,
                          )
                        }
                        aria-label={`Abrir o documento da posição ${doc.rank ?? ""} na condição C0`}
                      >
                        Documento
                      </button>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </Panel>
  );
}

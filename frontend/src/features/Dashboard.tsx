import { ArrowRight, BookOpen, FileText, Layers3, Network } from "lucide-react";
import { Link } from "react-router-dom";
import { useOverview, useSource, kindNames } from "../app/context";
import {
  Badge,
  DocumentLink,
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  Panel,
  StatCard,
  labelText,
  stageText,
} from "../components/ui";
import { CountDistribution } from "../components/CountDistribution";
import { stageNames } from "../services/contracts";

export function Dashboard() {
  const query = useOverview();
  const { kind } = useSource();
  return (
    <>
      <PageHeader
        eyebrow="CONSULTA DOCUMENTAL · VISÃO GERAL"
        title="Panorama da origem consultada"
        action={
          <Link className="button primary" to="/documents">
            Explorar documentos <ArrowRight size={17} />
          </Link>
        }
      >
        Contagens e estados da origem selecionada ({kindNames[kind]}). Os lotes
        persistidos S50 têm panorama próprio em{" "}
        <Link className="text-link" to="/s50">
          Lotes e revisão
        </Link>{" "}
        e não entram nestes números.
      </PageHeader>
      {query.isError ? (
        <ErrorState error={query.error} retry={() => void query.refetch()} />
      ) : query.isFetching || !query.data ? (
        <LoadingState />
      ) : (
        <>
          <div className="origin-caption">
            <span className="status-dot" />
            {kindNames[kind]}
            <span>Consulta verificada pelo backend</span>
            <button
              className="text-button"
              onClick={() => void query.refetch()}
            >
              Atualizar consulta
            </button>
          </div>
          <div className="stats-grid">
            <StatCard
              label="Documentos"
              value={query.data.summary.documents}
              note="No conjunto consultado"
              icon={<FileText />}
            />
            <StatCard
              label="Menções extraídas"
              value={query.data.summary.mentions}
              note="Extração lexical experimental"
              icon={<Network />}
            />
            <StatCard
              label="Trechos de resumo"
              value={query.data.summary.evidence_spans}
              note="Evidências literais"
              icon={<BookOpen />}
            />
            <StatCard
              label="Candidatos à revisão"
              value={query.data.summary.review_candidates}
              note="Triagem experimental"
              icon={<Layers3 />}
            />
          </div>
          <div className="dashboard-grid">
            <Panel
              title="Panorama da classificação"
              description="Distribuição observada · baseline de engenharia"
            >
              <CountDistribution
                label="Classificações experimentais"
                total={query.data.summary.documents}
                rows={[
                  {
                    label: "Relevantes",
                    count: query.data.summary.labels.relevant,
                  },
                  {
                    label: "Irrelevantes",
                    count: query.data.summary.labels.irrelevant,
                  },
                  {
                    label: "Abstenções",
                    count: query.data.summary.labels.abstained,
                  },
                ]}
              />
              <p className="panel-footnote">
                Rótulos experimentais descrevem a execução. Esta distribuição
                não mede desempenho científico.
              </p>
            </Panel>
            <Panel
              title="Da fonte ao resultado"
              description="Estados observados no conjunto consultado"
            >
              <div className="table-wrap">
                <table className="stage-counts">
                  <caption>
                    Documentos por estado em cada etapa · mesma origem
                  </caption>
                  <thead>
                    <tr>
                      <th scope="col">Etapa</th>
                      <th scope="col">Concluída</th>
                      <th scope="col">Falhou</th>
                      <th scope="col">Não executada</th>
                    </tr>
                  </thead>
                  <tbody>
                    {stageNames.map((stage) => (
                      <tr key={stage}>
                        <th scope="row">{stageText[stage]}</th>
                        {(["SUCCEEDED", "FAILED", "SKIPPED"] as const).map(
                          (status) => (
                            <td key={status} data-label={stageText[status]}>
                              {
                                query.data.items.filter(
                                  (i) => i.stages[stage] === status,
                                ).length
                              }
                            </td>
                          ),
                        )}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="panel-footnote">
                Estados de engenharia, sem medida de qualidade científica. Uma
                abstenção válida pode ter etapa concluída.
              </p>
            </Panel>
          </div>
          <div className="dashboard-grid">
            <Panel
              title="Scores experimentais"
              description="Contagens documentais; 0/1/2 não são níveis de risco epidemiológico."
            >
              <CountDistribution
                label="Prioridades ordinais"
                total={query.data.summary.documents}
                rows={[0, 1, 2].map((score) => ({
                  label: `Score ${score}`,
                  count: query.data.summary.scores[String(score)],
                }))}
              />
              <p className="metadata">
                Score indisponível em{" "}
                {query.data.items.filter((i) => i.score === null).length}{" "}
                documentos (campo nulo).
              </p>
            </Panel>
            <Panel
              title="Fontes consultadas"
              description="Origem documental, sem inferência de confirmação independente."
            >
              <CountDistribution
                label="Distribuição por fonte"
                total={query.data.summary.documents}
                rows={Object.entries(query.data.summary.sources).map(
                  ([label, count]) => ({ label, count }),
                )}
              />
            </Panel>
          </div>
          <Panel
            title="Resultados e limites"
            description="Contagens do contrato consultivo; eventos continuam candidatos textuais."
          >
            <dl className="analytical-facts">
              <div>
                <dt>Eventos candidatos</dt>
                <dd>{query.data.summary.candidate_events ?? "Indisponível"}</dd>
              </div>
              <div>
                <dt>Falhas operacionais registradas</dt>
                <dd>{query.data.summary.error_count ?? "Indisponível"}</dd>
              </div>
              <div>
                <dt>Avaliação científica</dt>
                <dd>Não realizada nesta interface</dd>
              </div>
            </dl>
          </Panel>
          <Panel
            title="Explore o conjunto"
            description="Uma porta de entrada para documentos, contexto e proveniência"
          >
            {query.data.items.length ? (
              <div className="preview-list">
                {query.data.items.slice(0, 3).map((item) => (
                  <article key={item.query_identity}>
                    <div className="document-symbol">
                      <FileText size={20} />
                    </div>
                    <div>
                      <p className="metadata">{item.source.source_name}</p>
                      <DocumentLink identity={item.query_identity}>
                        {item.description || item.document_id}
                      </DocumentLink>
                      <p className="metadata">Versão {item.document_version}</p>
                    </div>
                    <Badge
                      tone={item.label === "relevant" ? "teal" : "neutral"}
                    >
                      {labelText(item.classification_decision, item.label)}
                    </Badge>
                  </article>
                ))}
              </div>
            ) : (
              <EmptyState />
            )}
            <Link className="text-link" to="/documents">
              Ver todos os documentos <ArrowRight size={16} />
            </Link>
          </Panel>
          <div className="notice">
            <ShieldNotice />
            <p>
              <strong>Informação para apoiar a investigação.</strong>{" "}
              {query.data.summary.alert_authorized === false
                ? "Nenhum alerta autorizado. "
                : "Autorização de alertas indisponível. "}
              Scores e candidatos não confirmam eventos epidemiológicos.
            </p>
          </div>
        </>
      )}
    </>
  );
}
function ShieldNotice() {
  return <BookOpen size={22} aria-hidden="true" />;
}

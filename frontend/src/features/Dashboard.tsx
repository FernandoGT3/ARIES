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
import { stageNames } from "../services/contracts";

export function Dashboard() {
  const query = useOverview();
  const { kind } = useSource();
  return (
    <>
      <PageHeader
        eyebrow="OBSERVATÓRIO DE EVIDÊNCIAS"
        title="Uma visão conectada da informação."
        action={
          <Link className="button primary" to="/documents">
            Explorar documentos <ArrowRight size={17} />
          </Link>
        }
      >
        Acompanhe resultados disponíveis e siga o caminho até suas fontes.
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
              <div className="distribution">
                {(["relevant", "irrelevant", "abstained"] as const).map(
                  (key, index) => (
                    <div key={key} className="distribution-row">
                      <span className={`legend-dot legend-${index}`} />
                      <span>
                        {key === "abstained"
                          ? "Abstenções"
                          : key === "relevant"
                            ? "Relevantes"
                            : "Irrelevantes"}
                      </span>
                      <strong>{query.data.summary.labels[key] ?? "—"}</strong>
                      <div className="bar-track">
                        <div
                          className={`bar bar-${index}`}
                          style={{
                            width: `${query.data.summary.documents ? ((query.data.summary.labels[key] ?? 0) / query.data.summary.documents) * 100 : 0}%`,
                          }}
                        />
                      </div>
                    </div>
                  ),
                )}
              </div>
              <p className="panel-footnote">
                Rótulos experimentais descrevem a execução. Esta distribuição
                não mede desempenho científico.
              </p>
            </Panel>
            <Panel
              title="Da fonte ao resultado"
              description="Etapas concluídas no conjunto consultado"
            >
              <ol className="pipeline">
                {stageNames.map((stage) => (
                  <li key={stage}>
                    <span className="pipeline-dot" />
                    <span>{stageText[stage]}</span>
                    <strong>
                      {
                        query.data.items.filter(
                          (i) => i.stages[stage] === "SUCCEEDED",
                        ).length
                      }
                      <small> / {query.data.summary.documents}</small>
                    </strong>
                  </li>
                ))}
              </ol>
            </Panel>
          </div>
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

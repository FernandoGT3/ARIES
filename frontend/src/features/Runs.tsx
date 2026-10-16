import { useOverview } from "../app/context";
import { ErrorState, LoadingState, PageHeader, Panel } from "../components/ui";
export function Runs() {
  const query = useOverview();
  const data = query.data;
  return (
    <>
      <PageHeader eyebrow="PROVENIÊNCIA E INTEGRIDADE" title="Execuções">
        Metadados expostos pelo contrato consultivo. Hashes e timestamps não
        comprovam qualidade científica.
      </PageHeader>
      {query.isError ? (
        <ErrorState error={query.error} retry={() => void query.refetch()} />
      ) : query.isFetching || !data ? (
        <LoadingState />
      ) : (
        <>
          <Panel title="Bundle consultado">
            <dl className="provenance">
              <dt>Origem</dt>
              <dd>{data.bundle_kind}</dd>
              <dt>Contrato de apresentação</dt>
              <dd>{data.presentation_version}</dd>
              <dt>Modo</dt>
              <dd>{data.mode ?? "Indisponível no overview S38"}</dd>
              <dt>Identificador da execução</dt>
              <dd>{data.execution_id ?? "Indisponível no overview S38"}</dd>
              <dt>
                {data.mode === "EXISTING_RESULTS_CONSOLIDATION"
                  ? "Duração da consolidação (s)"
                  : data.mode === "OFFLINE_PIPELINE_EXECUTION"
                    ? "Duração da execução (s)"
                    : "Duração registrada (s)"}
              </dt>
              <dd>{data.duration_seconds ?? "Indisponível"}</dd>
              <dt>Documentos</dt>
              <dd>{data.summary.documents}</dd>
              <dt>Falhas operacionais</dt>
              <dd>{data.summary.error_count ?? "Indisponível"}</dd>
              <dt>Hash lógico</dt>
              <dd>{data.summary.logical_sha256 ?? "Indisponível"}</dd>
              <dt>Avaliação científica</dt>
              <dd>{data.summary.scientific_evaluation ?? "Indisponível"}</dd>
            </dl>
          </Panel>
          <div className="detail-grid">
            {[
              ["Classificação", data.summary.labels],
              ["Prioridades ordinais", data.summary.scores],
              ["Extração", data.summary.extractions],
              ["Sumarização", data.summary.summaries],
            ].map(([title, values]) => (
              <Panel
                key={String(title)}
                title={String(title)}
                description="Distribuição observada; não é desempenho científico."
              >
                <dl className="provenance">
                  {typeof values === "object" ? (
                    Object.entries(values).map(([key, count]) => (
                      <div className="metadata-pair" key={key}>
                        <dt>{key}</dt>
                        <dd>{count}</dd>
                      </div>
                    ))
                  ) : (
                    <>
                      <dt>Distribuição</dt>
                      <dd>Indisponível</dd>
                    </>
                  )}
                </dl>
              </Panel>
            ))}
          </div>
          <Panel title="Limites dos metadados disponíveis">
            <p>
              Software, início/fim da execução, tempos por etapa e comprovantes
              de replay não são expostos pelo overview S38. Permanecem
              indisponíveis aqui. Métodos, versões e timestamp de classificação,
              quando presentes, podem ser consultados no detalhe de cada
              documento.
            </p>
            <p>
              Não se acessam recibos privados diretamente. O modo de
              consolidação não mede uma nova execução analítica; as durações não
              são comparadas. Esta tela não reexecuta pipelines.
            </p>
          </Panel>
        </>
      )}
    </>
  );
}

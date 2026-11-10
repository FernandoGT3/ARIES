import { CountDistribution } from "../components/CountDistribution";
import { kindNames, useOverview } from "../app/context";
import { describeScientificEvaluation } from "../services/s50-presentation";
import {
  ErrorState,
  LoadingState,
  PageHeader,
  Panel,
  stateLabel,
} from "../components/ui";

const modes: Record<string, string> = {
  EXISTING_RESULTS_CONSOLIDATION: "Consolidação de resultados existentes",
  OFFLINE_PIPELINE_EXECUTION: "Execução offline do pipeline",
};
/** Rótulo legível seguido do código original, para auditoria. */
function Coded({ label, code }: { label: string; code: string }) {
  return (
    <>
      {label} <code className="inline-code">{code}</code>
    </>
  );
}

const classificationLabels: Record<string, string> = {
  relevant: "Relevante",
  irrelevant: "Irrelevante",
  abstained: "Abstenção",
  unavailable: "Indisponível",
};
/** Rótulo legível do valor agregado; o código segue ao lado. */
function distributionLabel(code: string) {
  if (/^[0-2]$/.test(code)) return `Prioridade ${code}`;
  if (code === "null") return "Não calculada";
  return classificationLabels[code] ?? stateLabel(code) ?? code;
}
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
          <p className="notice">
            Uma origem por consulta. Esta tela apresenta o bundle disponível;
            não é um catálogo completo de execuções ou comparação de métodos.
          </p>
          <Panel title="Bundle consultado">
            <dl className="provenance">
              <dt>Origem</dt>
              <dd>
                <Coded
                  label={kindNames[data.bundle_kind]}
                  code={data.bundle_kind}
                />
              </dd>
              <dt>Contrato de apresentação</dt>
              <dd>
                <code className="inline-code">{data.presentation_version}</code>
              </dd>
              <dt>Modo</dt>
              <dd>
                {data.mode ? (
                  <Coded
                    label={modes[data.mode] ?? "Modo não traduzido"}
                    code={data.mode}
                  />
                ) : (
                  "Indisponível no overview S38"
                )}
              </dd>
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
              <dd className="identifier">
                {data.summary.logical_sha256 ?? "Indisponível"}
              </dd>
              <dt>Avaliação científica</dt>
              <dd>
                {data.summary.scientific_evaluation ? (
                  <Coded
                    label={
                      describeScientificEvaluation(
                        data.summary.scientific_evaluation,
                      ).label
                    }
                    code={data.summary.scientific_evaluation}
                  />
                ) : (
                  "Indisponível"
                )}
              </dd>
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
                <CountDistribution
                  label={String(title)}
                  total={data.summary.documents}
                  rows={
                    typeof values === "object"
                      ? Object.entries(values).map(([code, count]) => ({
                          label: distributionLabel(code),
                          code,
                          count,
                        }))
                      : []
                  }
                />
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

import type { DocumentResponse } from "../services/contracts";
import { stageNames } from "../services/contracts";
import { Panel, stageText } from "./ui";
const fields = [
  "prepared_id",
  "snapshot_sha256",
  "transformation_version",
  "configuration_version",
  "classifier_id",
  "classifier_version",
  "task_version",
  "label_guide_version",
  "method",
  "version",
  "reason_code",
  "state",
  "status",
  "schema_version",
  "created_at",
  "result_id",
  "result_sha256",
  "classification_sha256",
  "extraction_sha256",
  "summary_sha256",
];
export function StageDetails({ data }: { data: DocumentResponse }) {
  return (
    <Panel
      title="Cinco etapas e referências"
      description="Metadados recebidos, sem reconstrução de resultados. created_at é da classificação, não o início desta consulta."
    >
      {stageNames.map((name) => {
        const stage = data.analysis.stages[name];
        const values = stage.result as Record<string, unknown> | null;
        const prepared = values?.prepared as
          Record<string, unknown> | undefined;
        return (
          <details className="stage-metadata" key={name} id={`stage-${name}`}>
            <summary>
              {stageText[name]} · {stage.status}
              {stage.error_code ? ` · ${stage.error_code}` : ""}
            </summary>
            {!values ? (
              <p>
                Resultado indisponível: {stage.status}. Não é um resultado
                negativo científico.
              </p>
            ) : (
              <dl className="provenance">
                {fields
                  .filter((key) => typeof values[key] === "string")
                  .map((key) => (
                    <div className="metadata-pair" key={key}>
                      <dt>{key}</dt>
                      <dd>{String(values[key])}</dd>
                    </div>
                  ))}
                {prepared && (
                  <>
                    <dt>Snapshot preparado de entrada</dt>
                    <dd>{String(prepared.snapshot_sha256)}</dd>
                  </>
                )}
              </dl>
            )}
          </details>
        );
      })}
    </Panel>
  );
}

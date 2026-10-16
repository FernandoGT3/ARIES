import { DocumentLink } from "./ui";
import type { EvidenceResponse } from "../services/contracts";
export function EvidenceView({ data }: { data: EvidenceResponse }) {
  return (
    <div
      className="evidence-result"
      role="region"
      aria-label="Evidência literal"
    >
      <p className="eyebrow">TRECHO LITERAL · {data.evidence.field}</p>
      <blockquote>{data.text}</blockquote>
      <p className="metadata">
        Intervalo Unicode semiaberto [{data.evidence.start}, {data.evidence.end}
        ) no texto preparado · Versão {data.document_version}
      </p>
      <p className="metadata">
        Origem: {data.bundle_kind} · Consulta revalidada pelo backend
      </p>
      <DocumentLink
        identity={data.query_identity}
        stage={
          data.stage === "mentions" || data.stage === "events"
            ? "extraction"
            : data.stage
        }
      >
        Abrir documento e etapas
      </DocumentLink>
      {data.context ? (
        <p className="evidence-context">
          {data.context.before}
          <mark>{data.context.selected}</mark>
          {data.context.after}
        </p>
      ) : (
        <p className="metadata">
          Contexto adicional não exposto nesta consulta.
        </p>
      )}
      <dl className="provenance">
        <dt>Etapa / documento</dt>
        <dd>
          {data.stage} · {data.document_id}
        </dd>
        <dt>Identidade de consulta</dt>
        <dd>{data.query_identity}</dd>
        <dt>Prepared ID</dt>
        <dd>{data.prepared_id}</dd>
        <dt>Direitos (referência)</dt>
        <dd>{data.rights_reference ?? "Indisponível"}</dd>
        {Object.entries(data.qualifiers ?? {}).map(([name, value]) => (
          <div className="metadata-pair" key={name}>
            <dt>{name}</dt>
            <dd>{value}</dd>
          </div>
        ))}
        <dt>Motivo de prioridade</dt>
        <dd>{data.priority?.decision.reason_code ?? "Indisponível"}</dd>
        <dt>Vínculo com a prioridade</dt>
        <dd>
          {data.used_by_priority === undefined
            ? "Não exposto pelo endpoint"
            : String(data.used_by_priority)}
        </dd>
      </dl>
    </div>
  );
}

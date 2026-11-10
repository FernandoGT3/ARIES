import { DocumentLink } from "./ui";
import { kindNames } from "../app/context";
import type { EvidenceResponse } from "../services/contracts";
import {
  describeQualifier,
  describeSpanField,
} from "../services/s50-presentation";

/** Rótulos legíveis; os códigos originais seguem visíveis ao lado. */
const stageLabels: Record<string, string> = {
  classification: "Classificação",
  mentions: "Menção",
  events: "Evento candidato",
  summarization: "Resumo extrativo",
};
const qualifierNames: Record<string, string> = {
  negation: "Negação",
  uncertainty: "Incerteza",
  state: "Estado",
  rule_id: "Regra",
  mention_id: "Menção (id)",
  event_id: "Evento (id)",
};
function Code({ children }: { children: string }) {
  return <code className="inline-code">{children}</code>;
}
export function EvidenceView({ data }: { data: EvidenceResponse }) {
  return (
    <div
      className="evidence-result"
      role="region"
      aria-label="Evidência literal"
    >
      <p className="eyebrow">
        TRECHO LITERAL · {describeSpanField(data.evidence.field)}
      </p>
      <blockquote>{data.text}</blockquote>
      <p className="metadata">
        Intervalo Unicode semiaberto [{data.evidence.start}, {data.evidence.end}
        ) no texto preparado · Versão {data.document_version}
      </p>
      <p className="metadata">
        Origem: {kindNames[data.bundle_kind]} · Consulta revalidada pelo backend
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
          {stageLabels[data.stage] ?? data.stage} <Code>{data.stage}</Code> ·{" "}
          {data.document_id}
        </dd>
        <dt>Identidade de consulta</dt>
        <dd>{data.query_identity}</dd>
        <dt>Identificador da preparação</dt>
        <dd>{data.prepared_id}</dd>
        <dt>Direitos (referência)</dt>
        <dd>{data.rights_reference ?? "Indisponível"}</dd>
        {Object.entries(data.qualifiers ?? {}).map(([name, value]) => (
          <div className="metadata-pair" key={name}>
            <dt>{qualifierNames[name] ?? name}</dt>
            <dd>
              {name === "negation" || name === "uncertainty" ? (
                <>
                  {describeQualifier(name, value)?.label} <Code>{value}</Code>
                </>
              ) : (
                value
              )}
            </dd>
          </div>
        ))}
        <dt>Motivo de prioridade</dt>
        <dd>
          {data.priority?.decision.reason_code ? (
            <Code>{data.priority.decision.reason_code}</Code>
          ) : (
            "Indisponível"
          )}
        </dd>
        <dt>Vínculo com a prioridade</dt>
        <dd>
          {data.used_by_priority === undefined
            ? "Não exposto pelo endpoint"
            : data.used_by_priority
              ? "Sim, usado pela prioridade"
              : "Não usado pela prioridade"}
        </dd>
      </dl>
    </div>
  );
}

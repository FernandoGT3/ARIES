import {
  Database,
  EyeOff,
  FileInput,
  Layers,
  Quote,
  Send,
  Unlink,
  Users,
} from "lucide-react";
import { StatusPill } from "../components/ui";
import type { RagInvestigation } from "../services/s50-rag-investigation";
import {
  describeProvenance,
  describeRetrieval,
} from "../services/s50-presentation";

/** Glossário das observações: independentes, sem cadeia causal implícita. */
const glossary = [
  {
    icon: Database,
    term: "Recuperado",
    text: "Trecho indexado devolvido pela busca semântica para este documento.",
  },
  {
    icon: Layers,
    term: "Incluído",
    text: "Trecho colocado no contexto preparado para o agente. Não comprova envio.",
  },
  {
    icon: Send,
    term: "Enviado",
    text: "Trecho registrado como transmitido ao endpoint do modelo. Não comprova influência.",
  },
  {
    icon: FileInput,
    term: "Consumo",
    text: "Registro do agente como um todo; não identifica quais trechos influíram.",
  },
  {
    icon: Quote,
    term: "Citado",
    text: "Referência declarada na resposta e aceita pelo validador. Não é suporte factual verificado.",
  },
];

/** UX-03B — panorama da recuperação, derivado apenas dos campos retornados. */
export function S50RagOverview({
  investigation,
  provenance,
  redacted,
}: {
  investigation: RagInvestigation;
  provenance: string;
  redacted: boolean;
}) {
  const retrieval = describeRetrieval(investigation.retrievalStatus);
  const observed = investigation.agents.filter((agent) => agent.observed);
  const linkedHits = investigation.hits.filter((hit) =>
    investigation.refsByHit.has(hit.key),
  ).length;
  return (
    <div className="rag-overview">
      <dl className="findings-summary rag-facts">
        <div>
          <dt className="sr-only">Estado da recuperação</dt>
          <dd>
            <StatusPill value={retrieval} />
          </dd>
        </div>
        <div>
          <dt>
            <Database size={13} aria-hidden="true" />
            {investigation.hits.length === 1
              ? "trecho recuperado"
              : "trechos recuperados"}
          </dt>
          <dd>{investigation.hits.length}</dd>
        </div>
        <div>
          <dt>trechos com observação de agente</dt>
          <dd>{linkedHits}</dd>
        </div>
        <div>
          <dt>
            <Users size={13} aria-hidden="true" /> de 3 agentes com observação
          </dt>
          <dd>{observed.length}</dd>
        </div>
        {investigation.unmatched.length > 0 && (
          <div className="fact-attention">
            <dt>
              <Unlink size={13} aria-hidden="true" />
              {investigation.unmatched.length === 1
                ? "referência sem associação"
                : "referências sem associação"}
            </dt>
            <dd>{investigation.unmatched.length}</dd>
          </div>
        )}
      </dl>
      <p className="rag-note">
        {retrieval.description} Trechos são fragmentos indexados, não documentos
        científicos independentes. Execução:{" "}
        <strong>{describeProvenance(provenance).label.toLowerCase()}</strong>.
      </p>
      {redacted && (
        <p className="notice redaction-notice" role="note">
          <EyeOff size={16} aria-hidden="true" />
          <span>
            Documento redigido: estes metadados não permitem reconstruir o
            conteúdo, e o texto dos trechos não é exibido.
          </span>
        </p>
      )}
      <details className="rag-glossary">
        <summary>O que significa cada observação?</summary>
        <p className="metadata">
          Cada observação é registrada de forma independente. A interface não as
          encadeia como prova de influência sobre a resposta.
        </p>
        <dl>
          {glossary.map(({ icon: Icon, term, text }) => (
            <div key={term}>
              <dt>
                <Icon size={15} aria-hidden="true" /> {term}
              </dt>
              <dd>{text}</dd>
            </div>
          ))}
        </dl>
      </details>
    </div>
  );
}

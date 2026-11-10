import { ListFilter } from "lucide-react";
import { StatusPill } from "../components/ui";
import {
  observations,
  ragAgents,
  type AgentTrace,
  type RagAgent,
} from "../services/s50-rag-investigation";
import {
  describeAccess,
  describeConsumption,
  describeContractValidation,
  describeProvenance,
} from "../services/s50-presentation";

function ListCell({ list }: { list: AgentTrace["lists"]["included"] }) {
  if (list.state === "absent")
    return <span className="trace-muted">Não informado</span>;
  if (list.state === "empty")
    return <span className="trace-muted">Nenhuma (lista vazia)</span>;
  const linked = list.refs.filter((ref) => ref.link.status === "linked").length;
  return (
    <>
      <span className="trace-count">
        {list.refs.length}{" "}
        {list.refs.length === 1 ? "referência" : "referências"}
      </span>
      <small>
        {linked === list.refs.length
          ? "todas associadas a trechos"
          : `${linked} associada${linked === 1 ? "" : "s"} a trechos`}
      </small>
    </>
  );
}

/**
 * UX-03B — observações por agente. Cartões alinhados por subgrid formam a
 * matriz no desktop e empilham no mobile, sem duplicar conteúdo no DOM.
 */
export function S50RagTrace({
  agents,
  showAgent,
}: {
  agents: AgentTrace[];
  showAgent: (agent: RagAgent, triggerId: string) => void;
}) {
  return (
    <section className="rag-trace-wrap" aria-labelledby="rag-trace-h">
      <h3 id="rag-trace-h" className="rag-subtitle">
        Observações por agente
      </h3>
      <p className="metadata">
        Cada linha é uma observação registrada pelo agente; ausência de campo é
        “não informado”, nunca zero.
      </p>
      <div className="rag-trace">
        {agents.map((agent) => {
          const meta = ragAgents.find((item) => item.name === agent.agent)!;
          const triggerId = `rag-agent-${agent.agent}`;
          return (
            <article
              key={agent.agent}
              className={`trace-card ${agent.observed ? "" : "is-unobserved"}`}
              aria-labelledby={`${triggerId}-h`}
            >
              <header>
                <h4 id={`${triggerId}-h`}>
                  {meta.label} <span className="agent-tag">{meta.code}</span>
                </h4>
                {agent.observed ? (
                  <button
                    id={triggerId}
                    type="button"
                    className="finding-link-button"
                    onClick={() => showAgent(agent.agent, triggerId)}
                  >
                    <ListFilter size={14} aria-hidden="true" />
                    Ver referências
                  </button>
                ) : (
                  <span className="trace-muted">Sem observação registrada</span>
                )}
              </header>
              <dl>
                {observations.map(({ name, label }) => (
                  <div key={name}>
                    <dt>{label}</dt>
                    <dd>
                      {agent.observed ? (
                        <ListCell list={agent.lists[name]} />
                      ) : (
                        <span className="trace-muted">Não observado</span>
                      )}
                    </dd>
                  </div>
                ))}
                <div>
                  <dt>Consumo do contexto</dt>
                  <dd>
                    {agent.observed ? (
                      <StatusPill value={describeConsumption(agent.consumed)} />
                    ) : (
                      <span className="trace-muted">Não observado</span>
                    )}
                  </dd>
                </div>
                <div>
                  <dt>Acesso ao texto</dt>
                  <dd>
                    {agent.observed ? (
                      describeAccess(agent.accessed).label
                    ) : (
                      <span className="trace-muted">Não observado</span>
                    )}
                  </dd>
                </div>
                <div>
                  <dt>Proveniência da citação</dt>
                  <dd>
                    {agent.observed ? (
                      agent.citationProvenance ? (
                        describeProvenance(agent.citationProvenance).label
                      ) : (
                        <span className="trace-muted">Não informada</span>
                      )
                    ) : (
                      <span className="trace-muted">Não observado</span>
                    )}
                  </dd>
                </div>
                <div>
                  <dt>Validação contratual</dt>
                  <dd>
                    {agent.observed ? (
                      <StatusPill
                        value={describeContractValidation(
                          agent.contractValidated,
                        )}
                      />
                    ) : (
                      <span className="trace-muted">Não observado</span>
                    )}
                  </dd>
                </div>
              </dl>
            </article>
          );
        })}
      </div>
    </section>
  );
}

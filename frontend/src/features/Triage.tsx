import { useState } from "react";
import { BellOff } from "lucide-react";
import { a09Labels } from "../services/s50-presentation";

import { Link } from "react-router-dom";
import { useOverview } from "../app/context";
import {
  InvestigationFilters,
  initialFilters,
  matchesItem,
} from "../components/InvestigationFilters";
import {
  Badge,
  DocumentLink,
  EmptyState,
  StateValue,
  ErrorState,
  LoadingState,
  PageHeader,
  Panel,
  labelText,
} from "../components/ui";
export function Triage() {
  const query = useOverview();
  const [filters, setFilters] = useState(initialFilters);
  const itemsByIdentity = new Map(
    query.data?.items.map((item) => [item.query_identity, item]),
  );
  const entries = query.data?.queue?.review_items
    .map((entry, index) => ({
      entry,
      position: index + 1,
      item: itemsByIdentity.get(entry.query_identity),
    }))
    .filter(({ item }) => item && matchesItem(item, filters));
  return (
    <>
      <PageHeader
        eyebrow="REVISÃO FUTURA · SOMENTE LEITURA"
        title="Triagem consultiva"
      >
        Fila consultiva da origem selecionada, na ordem original. Prioridades
        são ordinais experimentais; candidatos não são alertas nem confirmação
        epidemiológica. Avaliações registradas por operadores (S50-B) ficam em
        Lotes e revisão.
      </PageHeader>
      {query.isError ? (
        <ErrorState error={query.error} retry={() => void query.refetch()} />
      ) : query.isFetching || !query.data ? (
        <LoadingState />
      ) : (
        <>
          <InvestigationFilters
            items={query.data.items}
            value={filters}
            onChange={setFilters}
          />
          <p className="panel-footnote">
            Ordem preservada da fila de origem. A10/revisão humana e
            A11/notificação não estão disponíveis.
          </p>
          {entries === undefined ? (
            <EmptyState title="Fila não exposta nesta resposta" />
          ) : (
            <>
              <p role="status">
                {entries.length} de {query.data.queue?.review_items.length}{" "}
                candidatos à revisão futura
              </p>
              {!entries.length && (
                <EmptyState
                  title={
                    query.data.queue?.review_items.length
                      ? "Nenhum candidato para estes filtros"
                      : "Nenhum candidato na fila"
                  }
                >
                  Não indica ausência científica de AMR.
                </EmptyState>
              )}
              {entries.map(({ entry, position, item }) => {
                if (!item) return null;
                return (
                  <Panel
                    key={entry.query_identity}
                    title={`${item.document_id} · ${item.document_version}`}
                    description={item.source.source_name}
                  >
                    <div className="detail-meta">
                      <Badge>Posição {position} na fila original</Badge>
                      <Badge tone="teal">
                        Prioridade {entry.review_priority ?? "indisponível"}
                      </Badge>
                      <Badge>
                        {labelText(item.classification_decision, item.label)}
                      </Badge>
                      <span className="alert-disabled">
                        <BellOff size={14} aria-hidden="true" /> Alertas
                        desabilitados
                      </span>
                    </div>
                    <dl className="triage-facts">
                      <div className="fact-wide">
                        <dt>Justificativa da prioridade</dt>
                        <dd>
                          {a09Labels[entry.decision.reason_code] ??
                            "Motivo não traduzido"}{" "}
                          <code className="inline-code">
                            {entry.decision.reason_code}
                          </code>
                        </dd>
                      </div>
                      <div>
                        <dt>Extração</dt>
                        <dd>
                          <StateValue code={item.extraction} />
                        </dd>
                      </div>
                      <div>
                        <dt>Resumo</dt>
                        <dd>
                          <StateValue code={item.summary} />
                        </dd>
                      </div>
                      <div>
                        <dt>Revisão futura</dt>
                        <dd>
                          {item.needs_review === null
                            ? "Indisponível"
                            : item.needs_review
                              ? "Indicada"
                              : "Não indicada"}
                        </dd>
                      </div>
                    </dl>
                    <p className="summary-text">
                      {item.description ?? "Trecho de resumo indisponível"}
                    </p>
                    <p className="metadata">
                      O trecho do overview pode estar limitado a 180 caracteres;
                      abra o documento para o resumo completo e os vínculos de
                      evidência.
                    </p>
                    <details>
                      <summary>Referências do candidato</summary>
                      <dl className="provenance">
                        <dt>Alertas</dt>
                        <dd>
                          <code>alert_authorized=false</code>
                        </dd>
                        <dt>Consulta</dt>
                        <dd>{entry.query_identity}</dd>
                        <dt>Resultado</dt>
                        <dd>{entry.result_id}</dd>
                        <dt>Hash</dt>
                        <dd>{entry.result_sha256}</dd>
                      </dl>
                    </details>
                    <div className="evidence-actions">
                      <DocumentLink identity={entry.query_identity}>
                        Documento, justificativas e evidências vinculadas
                      </DocumentLink>
                      <Link
                        className="text-link"
                        to={`/evidence?document=${encodeURIComponent(entry.query_identity)}`}
                      >
                        Explorar evidências do candidato
                      </Link>
                    </div>
                  </Panel>
                );
              })}
            </>
          )}
        </>
      )}
    </>
  );
}

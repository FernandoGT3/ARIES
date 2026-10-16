import { useState } from "react";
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
        Prioridades ordinais experimentais. Candidatos não são alertas nem
        confirmação epidemiológica.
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
                      <Badge tone="warning">alert_authorized=false</Badge>
                    </div>
                    <p className="technical">{entry.decision.reason_code}</p>
                    <p>
                      Extração: {item.extraction ?? "Indisponível"} · Resumo:{" "}
                      {item.summary ?? "Indisponível"}
                    </p>
                    <p>
                      Revisão futura:{" "}
                      {item.needs_review === null
                        ? "Indisponível"
                        : item.needs_review
                          ? "Indicada"
                          : "Não indicada"}
                    </p>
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

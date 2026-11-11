import { useState } from "react";
import { Search } from "lucide-react";
import { useOverview, useSource, kindNames } from "../app/context";
import {
  Badge,
  DocumentLink,
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  labelText,
} from "../components/ui";
import type { Item } from "../services/contracts";

export function filterDocuments(
  items: Item[],
  search: string,
  label: string,
  source: string,
) {
  const term = search.trim().toLocaleLowerCase("pt-BR");
  return items.filter(
    (item) =>
      (!term ||
        [
          item.document_id,
          item.document_version,
          item.description ?? "",
          item.source.source_name,
        ].some((value) => value.toLocaleLowerCase("pt-BR").includes(term))) &&
      (!label ||
        (label === "abstained"
          ? item.classification_decision === label
          : label === "unavailable"
            ? item.classification_decision === null
            : item.label === label)) &&
      (!source || item.source.source_name === source),
  );
}
export function Documents() {
  const query = useOverview();
  const { kind } = useSource();
  const [search, setSearch] = useState("");
  const [label, setLabel] = useState("");
  const [source, setSource] = useState("");
  const items = filterDocuments(query.data?.items ?? [], search, label, source);
  return (
    <>
      <PageHeader eyebrow="EXPLORAÇÃO DOCUMENTAL" title="Documentos">
        Consulte o conteúdo processado, seu contexto e o caminho até a
        evidência.
      </PageHeader>
      {query.isError ? (
        <ErrorState error={query.error} retry={() => void query.refetch()} />
      ) : query.isFetching || !query.data ? (
        <LoadingState />
      ) : (
        <section className="panel document-panel">
          <div className="filter-bar">
            <label className="search-field">
              <span className="sr-only">Buscar documentos</span>
              <Search size={18} />
              <input
                placeholder="Buscar por trecho, fonte, ID ou versão"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
            </label>
            <label>
              Classificação
              <select value={label} onChange={(e) => setLabel(e.target.value)}>
                <option value="">Todas as classificações</option>
                <option value="relevant">Relevante</option>
                <option value="irrelevant">Irrelevante</option>
                <option value="abstained">Abstenção</option>
                <option value="unavailable">Indisponível</option>
              </select>
            </label>
            <label>
              Fonte
              <select
                value={source}
                onChange={(e) => setSource(e.target.value)}
              >
                <option value="">Todas as fontes</option>
                {[
                  ...new Set(query.data.items.map((i) => i.source.source_name)),
                ].map((s) => (
                  <option key={s}>{s}</option>
                ))}
              </select>
            </label>
          </div>
          <div className="results-caption" role="status">
            <span>
              {items.length} de {query.data.summary.documents} documentos
            </span>
            <span>{kindNames[kind]}</span>
          </div>
          {!query.data.items.length ? (
            <EmptyState />
          ) : !items.length ? (
            <EmptyState title="Nenhum resultado para estes filtros">
              Altere a busca ou os filtros para explorar o conjunto.
            </EmptyState>
          ) : (
            <div className="table-wrap">
              <table className="document-table">
                <caption className="sr-only">
                  Documentos da origem consultada
                </caption>
                <thead>
                  <tr>
                    <th scope="col">Documento / trecho do resumo</th>
                    <th scope="col">Classificação</th>
                    <th scope="col">Processamento</th>
                    <th scope="col">Prioridade</th>
                  </tr>
                </thead>
                <tbody>
                  {items.map((item) => (
                    <tr key={item.query_identity}>
                      <td>
                        <p className="metadata">{item.source.source_name}</p>
                        <DocumentLink identity={item.query_identity}>
                          {item.description || item.document_id}
                        </DocumentLink>
                        <p className="metadata">
                          Versão {item.document_version} ·{" "}
                          {item.source.published_at_raw
                            ? `Publicação: ${item.source.published_at_raw}`
                            : "Publicação não informada"}
                        </p>
                      </td>
                      <td data-label="Classificação">
                        <Badge
                          tone={
                            item.label === "relevant"
                              ? "teal"
                              : item.classification_decision === "abstained"
                                ? "warning"
                                : "neutral"
                          }
                        >
                          {labelText(item.classification_decision, item.label)}
                        </Badge>
                      </td>
                      <td data-label="Processamento">
                        <Badge
                          tone={
                            Object.values(item.stages).includes("FAILED")
                              ? "error"
                              : "neutral"
                          }
                        >
                          {Object.values(item.stages).includes("FAILED")
                            ? "Falha operacional"
                            : Object.values(item.stages).includes("SKIPPED")
                              ? "Parcial"
                              : "Etapas concluídas"}
                        </Badge>
                      </td>
                      <td data-label="Prioridade">
                        {item.score === null ? (
                          "Indisponível"
                        ) : (
                          <span className="priority-value">
                            {item.score}
                            <small>experimental</small>
                          </span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <p className="panel-footnote">
            Prioridade 0 não demonstra ausência de AMR. Abstenção é um resultado
            válido; falha operacional não é classificação.
          </p>
        </section>
      )}
    </>
  );
}

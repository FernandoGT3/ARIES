import type { Item } from "../services/contracts";

export const initialFilters = {
  search: "",
  source: "",
  label: "",
  score: "",
  review: "",
  document: "",
};
export type Filters = typeof initialFilters;
export function matchesItem(item: Item, filters: Filters) {
  const classification =
    item.classification_decision === "abstained"
      ? "abstained"
      : (item.label ?? "unavailable");
  return (
    (!filters.source || item.source.source_name === filters.source) &&
    (!filters.document || item.query_identity === filters.document) &&
    (!filters.label || filters.label === classification) &&
    (!filters.score || filters.score === String(item.score)) &&
    (!filters.review || filters.review === String(item.needs_review)) &&
    `${item.document_id} ${item.document_version} ${item.description ?? ""} ${item.query_identity}`
      .toLocaleLowerCase()
      .includes(filters.search.toLocaleLowerCase())
  );
}
export function InvestigationFilters({
  items,
  value,
  onChange,
}: {
  items: Item[];
  value: Filters;
  onChange: (value: Filters) => void;
}) {
  const set = (key: keyof Filters, next: string) =>
    onChange({ ...value, [key]: next });
  const active = [
    ["Busca", value.search],
    [
      "Documento",
      value.document
        ? (items.find((i) => i.query_identity === value.document)
            ?.document_id ?? value.document)
        : "",
    ],
    [
      "Versão",
      value.document
        ? (items.find((i) => i.query_identity === value.document)
            ?.document_version ?? "Indisponível")
        : "",
    ],
    ["Fonte", value.source],
    [
      "Classificação",
      (
        {
          relevant: "Relevante",
          irrelevant: "Irrelevante",
          abstained: "Abstenção",
          unavailable: "Indisponível",
        } as Record<string, string>
      )[value.label],
    ],
    ["Score", value.score === "null" ? "Indisponível" : value.score],
    [
      "Revisão futura",
      (
        {
          true: "Indicada",
          false: "Não indicada",
          null: "Indisponível",
        } as Record<string, string>
      )[value.review],
    ],
  ].filter(([, text]) => text);
  return (
    <section className="filter-panel" aria-label="Filtros do recorte">
      <div className="investigation-filters">
        <label>
          Buscar documento ou resumo
          <input
            value={value.search}
            onChange={(e) => set("search", e.target.value)}
            type="search"
          />
        </label>
        <label>
          Documento
          <select
            value={value.document}
            onChange={(e) => set("document", e.target.value)}
          >
            <option value="">Todos os documentos</option>
            {items.map((i) => (
              <option key={i.query_identity} value={i.query_identity}>
                {i.document_id} · {i.document_version}
              </option>
            ))}
          </select>
        </label>
        <label>
          Fonte
          <select
            value={value.source}
            onChange={(e) => set("source", e.target.value)}
          >
            <option value="">Todas as fontes</option>
            {[...new Set(items.map((i) => i.source.source_name))].map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
        </label>
        <label>
          Classificação
          <select
            value={value.label}
            onChange={(e) => set("label", e.target.value)}
          >
            <option value="">Todas</option>
            <option value="relevant">Relevante</option>
            <option value="irrelevant">Irrelevante</option>
            <option value="abstained">Abstenção</option>
            <option value="unavailable">Indisponível</option>
          </select>
        </label>
        <label>
          Prioridade experimental
          <select
            value={value.score}
            onChange={(e) => set("score", e.target.value)}
          >
            <option value="">Todas</option>
            {[0, 1, 2].map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
            <option value="null">Indisponível</option>
          </select>
        </label>
        <label>
          Revisão futura
          <select
            value={value.review}
            onChange={(e) => set("review", e.target.value)}
          >
            <option value="">Todos os estados</option>
            <option value="true">Indicada</option>
            <option value="false">Não indicada</option>
            <option value="null">Indisponível</option>
          </select>
        </label>
      </div>
      <div className="active-filters" aria-label="Filtros ativos">
        <ul>
          {active.length ? (
            active.map(([name, text]) => (
              <li key={name}>
                {name}: <strong>{text}</strong>
              </li>
            ))
          ) : (
            <li>Sem filtros ativos</li>
          )}
        </ul>
        <button
          className="button"
          disabled={!active.length}
          onClick={() => onChange({ ...initialFilters })}
        >
          Limpar filtros
        </button>
      </div>
    </section>
  );
}

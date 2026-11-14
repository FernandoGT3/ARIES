import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  ArrowRight,
  Equal,
  FileSearch,
  Info,
  Scale,
  Split,
  Search,
} from "lucide-react";
import {
  EmptyState,
  LoadingState,
  Panel,
  StatCard,
  StatusPill,
} from "../components/ui";
import { s51Api } from "../services/api";
import type {
  S51A05Label,
  S51Agreement,
  S51Category,
  S51Comparison as Comparison,
  S51Condition,
  S51PairRow,
} from "../services/s51-contracts";
import {
  categoryNames,
  categoryOrder,
  describeA05Label,
  describeAgreement,
  describeOutcome,
} from "../services/s51-presentation";
import { S51Failure } from "./S51Failure";

const labelOrder: S51A05Label[] = [
  "relevant",
  "irrelevant",
  "abstained",
  "error",
];
const percent = new Intl.NumberFormat("pt-BR", {
  style: "percent",
  maximumFractionDigits: 1,
});
const decimal = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 2 });

export function S51Comparison({
  open,
}: {
  open: (condition: S51Condition, id: string) => void;
}) {
  const comparison = useQuery({
    queryKey: ["s51", "comparison", "C0", "C1-v2"],
    queryFn: ({ signal }) => s51Api.comparison(signal),
  });
  if (comparison.isPending) return <LoadingState />;
  if (comparison.isError)
    return (
      <S51Failure
        error={comparison.error}
        retry={() => void comparison.refetch()}
        subject="Comparação C0 × C1-v2"
      />
    );
  const value = comparison.data;
  return (
    <>
      <p className="notice s51-caveat" role="note">
        <Info size={16} aria-hidden="true" />
        <span>
          <strong>Concordância não é acurácia.</strong> Não há referência gold:
          quando as condições concordam, isso não mostra que estão certas;
          quando divergem, não diz qual está certa. C0 não é referência.
        </span>
      </p>
      <Headline value={value} />
      <Crosstab value={value} />
      <Strata value={value} />
      <ExtractionAndSummary value={value} />
      <PairedList rows={value.rows} open={open} />
      <Panel title="Limitações da comparação">
        <ul className="plain-list">
          {value.limitations.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
        <details className="technical-details">
          <summary>Identificação técnica da comparação</summary>
          <dl className="code-list">
            {(
              [
                ["corpus_sha256", value.corpus_sha256],
                ["C0 plan_sha256", value.baseline_plan_sha256],
                ["C1-v2 manifest_sha256", value.condition_manifest_sha256],
                ["pairing", value.pairing.keys.join(" · ")],
                [
                  "presentation",
                  `${value.presentation_version} · ${value.presentation_sha256}`,
                ],
              ] as const
            ).map(([name, code]) => (
              <div key={name}>
                <dt>{name}</dt>
                <dd>
                  <code>{code}</code>
                </dd>
              </div>
            ))}
          </dl>
        </details>
      </Panel>
    </>
  );
}

function Headline({ value }: { value: Comparison }) {
  const a05 = value.a05;
  const resolved =
    (a05.crosstab.abstained?.relevant ?? 0) +
    (a05.crosstab.abstained?.irrelevant ?? 0);
  const noObservation = labelOrder.reduce(
    (sum, label) => sum + (a05.crosstab[label]?.error ?? 0),
    0,
  );
  return (
    <div className="stats-grid s50-stats">
      <StatCard
        label="Documentos pareados"
        value={value.pairing.documents}
        note={
          value.pairing.redacted
            ? `${value.pairing.compared} comparados · ${value.pairing.redacted} redigidos fora dos agregados`
            : "mesmo corpus, ordem e hashes preparados"
        }
        icon={<Equal aria-hidden="true" />}
      />
      <StatCard
        label="A05: concordância entre decididos"
        value={a05.decided_agreements}
        note={`de ${a05.decided_pairs} pares em que as duas decidiram${
          a05.decided_pairs
            ? ` (${percent.format(a05.decided_agreements / a05.decided_pairs)})`
            : ""
        }`}
        icon={<Scale aria-hidden="true" />}
      />
      <div className="stat-card">
        <div className="stat-top">
          <span>κ de Cohen (A05, decididos)</span>
          <Split aria-hidden="true" />
        </div>
        <strong>
          {a05.cohen_kappa === null ? "—" : decimal.format(a05.cohen_kappa)}
        </strong>
        <p>
          {a05.cohen_kappa === null
            ? "Indefinido para estes pares"
            : "Descritivo e instável com poucos pares; não é acurácia"}
        </p>
      </div>
      <StatCard
        label="Abstenções C0 decididas pela C1-v2"
        value={resolved}
        note={`C1-v2 sem observação em ${noObservation} documento${noObservation === 1 ? "" : "s"}`}
        icon={<ArrowRight aria-hidden="true" />}
      />
    </div>
  );
}

function Crosstab({ value }: { value: Comparison }) {
  const total = value.pairing.compared;
  // Sombreamento limitado para manter o contraste do número sobre a célula.
  const largest = Math.max(
    1,
    ...labelOrder.flatMap((row) =>
      labelOrder.map((column) => value.a05.crosstab[row]?.[column] ?? 0),
    ),
  );
  const rows = labelOrder.filter((label) =>
    labelOrder.some((other) => (value.a05.crosstab[label]?.[other] ?? 0) > 0),
  );
  const columns = labelOrder.filter((label) =>
    labelOrder.some((other) => (value.a05.crosstab[other]?.[label] ?? 0) > 0),
  );
  return (
    <Panel
      title="A05: tabela cruzada C0 × C1-v2"
      description={`Linhas: decisão C0; colunas: decisão C1-v2. Base: ${total} documentos. A diagonal sombreada marca decisões iguais.`}
    >
      <div
        className="table-scroll"
        role="region"
        aria-label="Tabela cruzada A05"
        tabIndex={0}
      >
        <table className="data-table s51-crosstab">
          <caption className="sr-only">
            Contagem de documentos por decisão A05 em C0 (linhas) e C1-v2
            (colunas)
          </caption>
          <thead>
            <tr>
              <th scope="col">C0 \ C1-v2</th>
              {columns.map((label) => (
                <th scope="col" key={label}>
                  {describeA05Label(label).label}
                </th>
              ))}
              <th scope="col">Total C0</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => {
              const line = value.a05.crosstab[row] ?? {};
              return (
                <tr key={row}>
                  <th scope="row">{describeA05Label(row).label}</th>
                  {columns.map((column) => {
                    const count = line[column] ?? 0;
                    return (
                      <td
                        key={column}
                        className={`${row === column ? "is-diagonal" : ""} ${count ? "" : "is-zero"}`}
                        style={{
                          ["--share" as string]: `${Math.round((count / largest) * 32)}%`,
                        }}
                      >
                        {count}
                      </td>
                    );
                  })}
                  <td className="is-total">
                    {labelOrder.reduce((sum, c) => sum + (line[c] ?? 0), 0)}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="panel-footnote">
        Concordância exata, contando abstenção e falta de observação como
        categorias: {value.a05.exact_agreements} de {total}. Os códigos de
        motivo das duas condições usam taxonomias diferentes e não se comparam.
      </p>
    </Panel>
  );
}

function Strata({ value }: { value: Comparison }) {
  const short = (counts: Record<string, number>) =>
    `${counts.relevant ?? 0} / ${counts.irrelevant ?? 0} / ${counts.abstained ?? 0} / ${counts.error ?? 0}`;
  return (
    <Panel
      title="A05 por estrato"
      description="Relevante / irrelevante / abstenção / sem observação em cada condição. Estratos pequenos: diferenças são descritivas."
    >
      <div
        className="table-scroll"
        role="region"
        aria-label="A05 por estrato"
        tabIndex={0}
      >
        <table className="data-table s50-table s51-strata">
          <caption className="sr-only">
            Decisões A05 por estrato documental e pares concordantes
          </caption>
          <thead>
            <tr>
              <th scope="col">Estrato</th>
              <th scope="col">C0</th>
              <th scope="col">C1-v2</th>
              <th scope="col">Concordantes entre decididos</th>
            </tr>
          </thead>
          <tbody>
            {value.a05.by_stratum.map((stratum) => (
              <tr key={stratum.category}>
                <td data-label="Estrato">
                  <strong>{categoryNames[stratum.category]}</strong>
                  <small>{stratum.documents} documentos</small>
                </td>
                <td data-label="C0">{short(stratum.C0)}</td>
                <td data-label="C1-v2">{short(stratum["C1-v2"])}</td>
                <td data-label="Concordantes">
                  {stratum.decided_agreements} de {stratum.decided_pairs}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Panel>
  );
}

function ExtractionAndSummary({ value }: { value: Comparison }) {
  // Contagens completas: chave ausente significa nenhuma ocorrência.
  const a06 = (key: string) => value.a06[key] ?? 0;
  const a08 = (key: string) => value.a08[key] ?? 0;
  return (
    <div className="detail-columns s51-compare-columns">
      <Panel
        title="A06: extração"
        description="Comparada por conjuntos (categoria, termo), não por contagem de menções."
      >
        <dl className="s51-fact-list">
          <div>
            <dt>Executada nas duas condições</dt>
            <dd>{a06("both_executed")} documentos</dd>
          </div>
          <div>
            <dt>C0 nesses documentos</dt>
            <dd>{a06("both_C0_VALID")} válidas com menções</dd>
          </div>
          <div>
            <dt>C1-v2 nesses documentos</dt>
            <dd>
              {a06("both_C1-v2_VALID")} válidas com menções ·{" "}
              {a06("both_C1-v2_VALID_EMPTY")} válidas vazias ·{" "}
              {a06("both_C1-v2_REJECTED")} rejeitadas
            </dd>
          </div>
          <div>
            <dt>Termos em comum</dt>
            <dd>
              {a06("shared_terms_documents")} de {a06("both_valid")} pares
              válidos nas duas
            </dd>
          </div>
          <div>
            <dt>Só em uma condição</dt>
            <dd>
              {a06("only_C0")} só em C0 · {a06("only_C1-v2")} só em C1-v2
            </dd>
          </div>
        </dl>
        <p className="panel-footnote">
          O léxico fechado do C0 sempre produz saída; não é referência. A
          diferença é sobretudo estrutural e não diz qual condição extrai
          melhor.
        </p>
      </Panel>
      <Panel
        title="A08: sumarização"
        description="Trechos literais selecionados; resumo válido é validade estrutural."
      >
        <dl className="s51-fact-list">
          <div>
            <dt>C0</dt>
            <dd>
              {a08("C0_VALID")} válidos · {a08("C0_SKIPPED_NOT_FORWARDED")} não
              encaminhados
            </dd>
          </div>
          <div>
            <dt>C1-v2</dt>
            <dd>
              {a08("C1-v2_VALID")} válidos · {a08("C1-v2_REJECTED")} rejeitados
              · {a08("C1-v2_SKIPPED_UPSTREAM_FAILURE")} sem execução por falha
              anterior · {a08("C1-v2_SKIPPED_NOT_FORWARDED")} não encaminhados
            </dd>
          </div>
          <div>
            <dt>Válidos nas duas</dt>
            <dd>
              {a08("both_valid")} documento{a08("both_valid") === 1 ? "" : "s"}{" "}
              · {a08("shared_span_documents")} com trechos em comum
            </dd>
          </div>
        </dl>
      </Panel>
    </div>
  );
}

const agreementOrder: S51Agreement[] = [
  "AGREE",
  "DISAGREE",
  "C0_ABSTAINED",
  "C1_NO_OBSERVATION",
];

function PairedList({
  rows,
  open,
}: {
  rows: readonly S51PairRow[];
  open: (condition: S51Condition, id: string) => void;
}) {
  const [agreement, setAgreement] = useState<S51Agreement | "">("");
  const [category, setCategory] = useState<S51Category | "">("");
  const [query, setQuery] = useState("");
  const visible = useMemo(() => {
    const needle = query.trim().toLocaleLowerCase("pt-BR");
    return rows.filter(
      (row) =>
        (!agreement || row.A05?.agreement === agreement) &&
        (!category || row.category === category) &&
        (!needle ||
          [row.candidate_id, row.title ?? ""].some((value) =>
            value.toLocaleLowerCase("pt-BR").includes(needle),
          )),
    );
  }, [rows, agreement, category, query]);
  const active = agreement !== "" || category !== "" || query.trim() !== "";
  return (
    <Panel
      title="Documentos pareados"
      description="Os mesmos 23 documentos nas duas condições. Abra o detalhe em qualquer uma delas."
      className="documents-panel"
    >
      <div
        className="s50-toolbar"
        role="search"
        aria-label="Filtrar documentos pareados"
      >
        <label className="search-field">
          <Search size={16} aria-hidden="true" />
          <span className="sr-only">Buscar nos pares</span>
          <input
            type="search"
            value={query}
            placeholder="Buscar título ou identificador"
            onChange={(event) => setQuery(event.target.value)}
          />
        </label>
        <label>
          A05
          <select
            value={agreement}
            onChange={(event) =>
              setAgreement(event.target.value as S51Agreement | "")
            }
          >
            <option value="">Todos</option>
            {agreementOrder.map((code) => (
              <option key={code} value={code}>
                {describeAgreement(code).label}
              </option>
            ))}
          </select>
        </label>
        <label>
          Categoria
          <select
            value={category}
            onChange={(event) =>
              setCategory(event.target.value as S51Category | "")
            }
          >
            <option value="">Todas</option>
            {categoryOrder.map((code) => (
              <option key={code} value={code}>
                {categoryNames[code]}
              </option>
            ))}
          </select>
        </label>
        {active && (
          <button
            className="text-button"
            onClick={() => {
              setAgreement("");
              setCategory("");
              setQuery("");
            }}
          >
            Limpar filtros
          </button>
        )}
      </div>
      <p className="results-caption" role="status">
        <span>
          Mostrando {visible.length} de {rows.length} pares
        </span>
        <span>Filtros locais à comparação carregada</span>
      </p>
      {visible.length === 0 ? (
        <EmptyState title="Nenhum par corresponde aos filtros">
          Limpe os filtros para ver todos os documentos pareados.
        </EmptyState>
      ) : (
        <div
          className="table-scroll"
          role="region"
          aria-label="Tabela de documentos pareados"
          tabIndex={0}
        >
          <table className="data-table s50-table s51-pairs">
            <caption className="sr-only">
              Desfechos A05, A06 e A08 por documento em C0 e C1-v2
            </caption>
            <thead>
              <tr>
                <th scope="col">Documento</th>
                <th scope="col">A05 · C0 → C1-v2</th>
                <th scope="col">A06 · C0 / C1-v2</th>
                <th scope="col">A08 · C0 / C1-v2</th>
                <th scope="col">
                  <span className="sr-only">Abrir</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {visible.map((row) => (
                <PairRow key={row.candidate_id} row={row} open={open} />
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Panel>
  );
}

function PairRow({
  row,
  open,
}: {
  row: S51PairRow;
  open: (condition: S51Condition, id: string) => void;
}) {
  return (
    <tr>
      <td data-label="Documento">
        <strong className="s51-title">
          {row.title ?? "Título protegido pelos direitos de exibição"}
        </strong>
        <small>
          <span className="identifier">{row.candidate_id}</span> ·{" "}
          {categoryNames[row.category]} · posição {row.rank}
        </small>
      </td>
      <td data-label="A05 · C0 → C1-v2">
        {row.A05 ? (
          <span className="s51-pair-pills">
            <StatusPill value={describeA05Label(row.A05.C0)} compact />
            <ArrowRight size={14} aria-label="para" />
            <StatusPill value={describeA05Label(row.A05["C1-v2"])} compact />
            <StatusPill value={describeAgreement(row.A05.agreement)} compact />
          </span>
        ) : (
          <span className="metadata">Protegido</span>
        )}
      </td>
      <td data-label="A06 · C0 / C1-v2">
        {row.A06 ? (
          <span className="s51-pair-pills">
            <StatusPill value={describeOutcome(row.A06.C0)} compact />
            <StatusPill value={describeOutcome(row.A06["C1-v2"])} compact />
          </span>
        ) : (
          <span className="metadata">Protegido</span>
        )}
      </td>
      <td data-label="A08 · C0 / C1-v2">
        {row.A08 ? (
          <span className="s51-pair-pills">
            <StatusPill value={describeOutcome(row.A08.C0)} compact />
            <StatusPill value={describeOutcome(row.A08["C1-v2"])} compact />
          </span>
        ) : (
          <span className="metadata">Protegido</span>
        )}
      </td>
      <td data-label="Abrir" className="action-cell s51-pair-actions">
        {(["C0", "C1-v2"] as const).map((condition) => (
          <button
            key={condition}
            className="button"
            onClick={() => open(condition, row.query_identities[condition])}
            aria-label={`Abrir ${row.candidate_id} em ${condition}`}
          >
            <FileSearch size={16} aria-hidden="true" />
            {condition}
          </button>
        ))}
      </td>
    </tr>
  );
}

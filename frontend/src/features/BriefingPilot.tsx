import { useEffect, useRef } from "react";
import { useQuery } from "@tanstack/react-query";
import { Badge, ErrorState, LoadingState, Panel } from "../components/ui";
import { briefingApi } from "../services/api";
import {
  PILOT_LABEL,
  type PilotDiagnostic,
  type PilotDocument,
  type PilotSummary,
  type PilotView,
} from "../services/briefing-contracts";

/**
 * Piloto E3-B no Briefing (E3-D). Documentos reais processados pelo pipeline
 * determinístico (A04 → A05 → A06 → A08 → S34, sem LLM), lidos de uma
 * população selada e com direitos de exibição revalidados pelo servidor a cada
 * consulta. O navegador só exibe: nada é recalculado nem reclassificado, e
 * nenhum rótulo científico novo é criado. Não são condições C0, C1-v2 ou
 * C1-v3, e nada aqui é validação científica independente.
 */
const humanize = (code: string) =>
  code
    .replaceAll("_", " ")
    .toLowerCase()
    .replace(/^\w/, (c) => c.toUpperCase());

const codeText: Record<string, string> = {
  SUCCEEDED: "Concluída",
  FAILED: "Falhou",
  EXPLICIT_AMR_PHRASE: "expressão AMR literal no texto",
  NO_RULE_MATCH: "nenhuma regra correspondeu",
  RESISTANCE_MENTION_ONLY: "menção de resistência, sem evento candidato",
  ACQUISITION_FAILED: "Falha de aquisição",
  NOT_ACTIVATED: "Reserva não ativada",
  resistance: "Resistência",
  microorganism: "Microrganismo",
  one_health: "Saúde Única",
  antimicrobial: "Antimicrobiano",
};
/** Tradução de códigos registrados; código desconhecido aparece como está. */
const code = (value: string) => codeText[value] ?? humanize(value);

const labelText: Record<string, string> = {
  relevant: "Pertinente a AMR",
  irrelevant: "Não pertinente a AMR",
};
const diagnosticText: Record<string, string> = {
  ESEARCH_ZERO_RESULTS_WITH_PHRASE_NOT_FOUND:
    "A busca no PubMed não encontrou resultado (resposta sem registros, com aviso de expressão não encontrada). O leitor histórico registrou erro da fonte; o registro não foi reinterpretado.",
  RESERVE_NOT_NEEDED: "Reserva não ativada: nenhum primário precisou dela.",
};
const unavailableText: Record<string, string> = {
  NO_RIGHTS_POLICY:
    "Nenhuma política de exibição vigente e verificável: nenhum documento do piloto é exibível agora.",
  POPULATION_UNAVAILABLE:
    "O registro do piloto não pôde ser reaberto e conferido agora; nenhum documento é exibido.",
};
const scopeText: Record<string, string> = {
  title: "título",
  abstract: "resumo",
  metadata: "metadados",
};

export function PilotLabel() {
  return <p className="notice pilot-label">{PILOT_LABEL}</p>;
}

export function PilotTab({
  binding,
  openAnalysis,
}: {
  binding: string;
  openAnalysis: (id: string, trigger: string) => void;
}) {
  const query = useQuery({
    // Origem própria: uma falha do piloto (direito revogado, 404) fecha só o piloto,
    // sem invalidar o restante do Briefing.
    queryKey: ["briefing-pilot", binding],
    queryFn: ({ signal }) => briefingApi.pilot(binding, signal),
  });
  if (query.isPending) return <LoadingState />;
  if (query.isError)
    return (
      <ErrorState error={query.error} retry={() => void query.refetch()} />
    );
  const pilot = query.data.pilot;
  if (pilot === null)
    return (
      <Panel title="Piloto E3-B">
        <p className="metadata">
          O piloto não está configurado neste portal; nenhum documento do piloto
          é exibido.
        </p>
      </Panel>
    );
  return <PilotPanel pilot={pilot} openAnalysis={openAnalysis} />;
}

function PilotPanel({
  pilot,
  openAnalysis,
}: {
  pilot: PilotView;
  openAnalysis: (id: string, trigger: string) => void;
}) {
  const { counts } = pilot;
  return (
    <>
      <Panel
        title="Documentos do piloto E3-B"
        description="População separada do E23. Resultados do pipeline determinístico; prioridade S34 é ordinal e consultiva, não risco calibrado."
      >
        <PilotLabel />
        {!pilot.available && (
          <p className="notice redaction-notice">
            {unavailableText[pilot.unavailable_reason ?? ""] ??
              "Documentos do piloto indisponíveis agora."}
          </p>
        )}
        <p className="metadata">
          {counts.displayable} exibíveis
          {counts.admitted !== null &&
            ` de ${counts.admitted} admitidos e analisados`}
          {counts.not_displayable
            ? ` · ${counts.not_displayable} não exibíveis por direitos agora`
            : ""}{" "}
          · {counts.linked_sources} fontes do acervo ChatGPT vinculadas ·
          condição determinística, sem LLM · revisão humana não realizada.
        </p>
        {pilot.documents.length === 0 ? (
          <p className="metadata">Nenhum documento do piloto exibível agora.</p>
        ) : (
          <div className="table-scroll">
            <table className="data-table s50-table briefing-documents pilot-documents">
              <caption className="sr-only">Documentos do piloto E3-B</caption>
              <thead>
                <tr>
                  <th scope="col">Documento</th>
                  <th scope="col">Identidade PubMed</th>
                  <th scope="col">A05</th>
                  <th scope="col">A06</th>
                  <th scope="col">A08</th>
                  <th scope="col">S34 consultiva</th>
                  <th scope="col">
                    <span className="sr-only">Ação</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {pilot.documents.map((doc) => (
                  <PilotRow key={doc.pilot_id} doc={doc} open={openAnalysis} />
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
      {pilot.diagnostics.length > 0 && (
        <Panel
          title="Diagnóstico operacional do piloto"
          description="Alvos sem documento processado. Não são documentos analisados."
        >
          <ul className="plain-list">
            {pilot.diagnostics.map((item) => (
              <DiagnosticItem key={item.target_id} item={item} />
            ))}
          </ul>
        </Panel>
      )}
      {pilot.integrity && (
        <details className="technical-details">
          <summary>Integridade e origem da execução</summary>
          <dl className="s51-fact-list">
            <div>
              <dt>Execução</dt>
              <dd>
                {pilot.integrity.mode} · {pilot.integrity.run_id} ·{" "}
                {humanize(pilot.integrity.run_status)}
              </dd>
            </div>
            <div>
              <dt>Perfil</dt>
              <dd>
                {pilot.integrity.profile_id} ·{" "}
                <code>{pilot.integrity.profile_sha256.slice(0, 16)}…</code>
              </dd>
            </div>
            <div>
              <dt>Reabertura e replay</dt>
              <dd>
                Reaberta e conferida agora ·{" "}
                {pilot.integrity.replay_equivalent === null
                  ? "replay não registrado"
                  : pilot.integrity.replay_equivalent
                    ? "replay com o mesmo conteúdo"
                    : "replay divergente"}
              </dd>
            </div>
          </dl>
        </details>
      )}
      <details className="technical-details briefing-limitations">
        <summary>Limitações do piloto</summary>
        <ul className="plain-list">
          {pilot.limitations.map((text) => (
            <li key={text}>{text}</li>
          ))}
        </ul>
      </details>
    </>
  );
}

function PilotRow({
  doc,
  open,
}: {
  doc: PilotSummary;
  open: (id: string, trigger: string) => void;
}) {
  const trigger = `briefing-pilot-${doc.target_id}`;
  return (
    <tr>
      <td data-label="Documento">
        <strong>{doc.title ?? "Sem título registrado"}</strong>
        <span className="metadata">
          {" "}
          · {doc.journal ?? "periódico não registrado"} ·{" "}
          {doc.publication_date ?? "data não registrada"} · {doc.target_id}
          {doc.substitutes &&
            ` (reserva no lugar de ${doc.substitutes.target_id})`}
        </span>
      </td>
      <td data-label="Identidade PubMed">
        PMID {doc.pmid}
        {doc.dois.length > 0 && ` · DOI ${doc.dois.join(", ")}`}
      </td>
      <td data-label="A05">
        {doc.a05
          ? (labelText[doc.a05.label ?? ""] ?? humanize(doc.a05.decision))
          : "—"}
      </td>
      <td data-label="A06">
        {doc.a06
          ? `${doc.a06.mentions} menções · ${doc.a06.events} eventos`
          : "—"}
      </td>
      <td data-label="A08">
        {doc.a08 ? `${doc.a08.sentences} frases literais` : "—"}
      </td>
      <td data-label="S34 consultiva">
        {doc.s34
          ? `${doc.s34.review_priority} · ${code(doc.s34.reason_code)}`
          : "—"}
      </td>
      <td className="action-cell">
        <button
          id={trigger}
          className="button primary"
          onClick={() => open(doc.pilot_id, trigger)}
          aria-label={`Ver a análise do piloto de ${doc.target_id}`}
        >
          Análise
        </button>
      </td>
    </tr>
  );
}

function DiagnosticItem({ item }: { item: PilotDiagnostic }) {
  return (
    <li>
      <Badge tone={item.decision === "NOT_ACTIVATED" ? "neutral" : "warning"}>
        {code(item.decision)}
      </Badge>{" "}
      <strong>{item.target_id}</strong>
      <span className="metadata">
        {" "}
        · {item.role === "RESERVE" ? "reserva" : "primário"} · {item.requests}{" "}
        requisições
        {item.reason && ` · motivo registrado: ${item.reason}`}
      </span>
      {item.observation && diagnosticText[item.observation] && (
        <p className="metadata">{diagnosticText[item.observation]}</p>
      )}
    </li>
  );
}

export function PilotAnalysis({
  id,
  binding,
  close,
}: {
  id: string;
  binding: string;
  close: () => void;
}) {
  const heading = useRef<HTMLHeadingElement>(null);
  const query = useQuery({
    queryKey: ["briefing-pilot", binding, "document", id],
    queryFn: ({ signal }) => briefingApi.pilotDocument(id, binding, signal),
    retry: false,
  });
  useEffect(() => {
    if (query.data || query.isError) heading.current?.focus();
  }, [query.data, query.isError]);
  return (
    <section
      className="s50-detail briefing-analysis pilot-analysis"
      aria-labelledby="pilot-analysis-title"
    >
      <div className="detail-hero">
        <div className="detail-hero-top">
          <div>
            <p className="eyebrow">ANÁLISE ARIES · PILOTO E3-B</p>
            <h2 id="pilot-analysis-title" ref={heading} tabIndex={-1}>
              {query.data?.document.title ??
                (query.isError
                  ? "Documento do piloto não exibível agora"
                  : "Carregando")}
            </h2>
          </div>
          <button className="button ghost" onClick={close}>
            Fechar análise
          </button>
        </div>
        <PilotLabel />
      </div>
      {query.isPending ? (
        <LoadingState />
      ) : query.isError ? (
        <ErrorState error={query.error} retry={() => void query.refetch()} />
      ) : (
        <PilotDetail value={query.data} />
      )}
    </section>
  );
}

function PilotDetail({ value }: { value: PilotDocument }) {
  const doc = value.document;
  return (
    <>
      <Panel title="Identificação e proveniência">
        <dl className="s51-fact-list">
          <div>
            <dt>Periódico e data</dt>
            <dd>
              {doc.journal ?? "—"} · {doc.publication_date ?? "—"}
            </dd>
          </div>
          <div>
            <dt>Identidade conferida na coleta</dt>
            <dd>
              PMID {doc.pmid}
              {doc.dois.length > 0 && ` · DOI ${doc.dois.join(", ")}`}
            </dd>
          </div>
          <div>
            <dt>Fonte do acervo ChatGPT</dt>
            <dd>
              {doc.source
                ? `${doc.source} · identidade exata (${(doc.identity_basis ?? []).join(", ")})`
                : "nenhuma fonte com o mesmo DOI ou PMID"}
            </dd>
          </div>
          <div>
            <dt>Aquisição e admissão</dt>
            <dd>
              Admitido · {value.acquisition.requests} requisições PubMed ·{" "}
              {doc.substitutes
                ? `reserva no lugar de ${doc.substitutes.target_id} (${humanize(doc.substitutes.reason)})`
                : doc.role === "RESERVE"
                  ? "reserva"
                  : "alvo primário"}
            </dd>
          </div>
          <div>
            <dt>Direito de exibição vigente</dt>
            <dd>
              Exibição interna ·{" "}
              {doc.display.scope.map((s) => scopeText[s]).join(", ")} ·{" "}
              {doc.display.valid_until
                ? `até ${doc.display.valid_until}`
                : "sem prazo declarado no fundamento"}
            </dd>
          </div>
          <div>
            <dt>Estado científico</dt>
            <dd>Não validado · revisão humana não realizada</dd>
          </div>
        </dl>
        {doc.abstract && (
          <details className="technical-details">
            <summary>
              Resumo PubMed (escopo coletado: {doc.content_scope ?? "—"})
            </summary>
            <p className="summary-text">{doc.abstract}</p>
          </details>
        )}
      </Panel>
      <Panel title="Preparação (A04)">
        <p className="metadata">
          {code(value.stages.preparation ?? "UNKNOWN")} · idioma{" "}
          {value.a04.language ?? "não declarado"} · {value.a04.characters}{" "}
          caracteres ·{" "}
          {value.a04.warnings.length === 0
            ? "sem avisos"
            : `${value.a04.warnings.length} avisos`}
        </p>
      </Panel>
      <Panel
        title="Classificação (A05)"
        description="Pertinência a resistência antimicrobiana pela regra determinística; decisão por expressão literal."
      >
        {value.a05 ? (
          <>
            <p>
              <strong>
                {labelText[value.a05.label ?? ""] ??
                  humanize(value.a05.decision)}
              </strong>{" "}
              <span className="metadata">
                · motivo: {code(value.a05.reason_code)}
              </span>
            </p>
            {value.a05.evidence.map((text) => (
              <p key={text} className="briefing-literal">
                “{text}”
              </p>
            ))}
          </>
        ) : (
          <p className="metadata">Sem resultado A05.</p>
        )}
      </Panel>
      <Panel
        title="Extração (A06)"
        description="Menções lexicais com o trecho literal; ausência de menção não é ausência no texto."
      >
        {value.a06 ? (
          <>
            <p className="metadata">
              {value.a06.mentions.length} menções ·{" "}
              {value.a06.events.length === 0
                ? "nenhum evento candidato registrado"
                : `${value.a06.events.length} eventos candidatos`}
            </p>
            <ul className="plain-list">
              {value.a06.mentions.map((m, index) => (
                <li key={`${m.rule_id}-${index}`}>
                  <Badge>{code(m.category)}</Badge>{" "}
                  <span className="briefing-literal">“{m.snippet}”</span>
                  <span className="metadata">
                    {" "}
                    · {m.field === "normalized_title" ? "título" : "resumo"}
                  </span>
                </li>
              ))}
            </ul>
          </>
        ) : (
          <p className="metadata">Sem resultado A06.</p>
        )}
      </Panel>
      <Panel
        title="Sumarização (A08)"
        description="Frases literais selecionadas do resumo; validade estrutural não é qualidade científica."
      >
        {value.a08 ? (
          <>
            <p className="metadata">
              {value.a08.structurally_valid
                ? "Estruturalmente válido: todas as frases conferem com o texto preparado."
                : "Estruturalmente inválido: não é exibido como resumo."}
            </p>
            {value.a08.structurally_valid && (
              <ol className="plain-list">
                {value.a08.sentences.map((s) => (
                  <li key={s.text} className="briefing-literal">
                    {s.text}
                  </li>
                ))}
              </ol>
            )}
          </>
        ) : (
          <p className="metadata">Sem resultado A08.</p>
        )}
      </Panel>
      <Panel
        title="Priorização consultiva (S34)"
        description="Prioridade ordinal 0/1/2 para revisão. Não é probabilidade nem risco epidemiológico calibrado; a indicação de revisão não comprova revisão realizada."
      >
        {value.s34 ? (
          <dl className="s51-fact-list">
            <div>
              <dt>Prioridade</dt>
              <dd>
                {value.s34.review_priority} · {code(value.s34.reason_code)}
              </dd>
            </div>
            <div>
              <dt>Menções de suporte</dt>
              <dd>{value.s34.supporting_mentions.join(", ") || "nenhuma"}</dd>
            </div>
            <div>
              <dt>Revisão humana</dt>
              <dd>
                {value.s34.requires_human_review ? "indicada" : "não indicada"}{" "}
                · não realizada · sem alerta
              </dd>
            </div>
          </dl>
        ) : (
          <p className="metadata">Sem resultado S34.</p>
        )}
      </Panel>
      <details className="technical-details">
        <summary>Integridade e limitações</summary>
        <dl className="s51-fact-list">
          <div>
            <dt>Documento ARIE/1</dt>
            <dd>
              <code>{value.integrity.content_sha256.slice(0, 16)}…</code> ·
              versão {value.integrity.document_version.slice(0, 8)}
            </dd>
          </div>
          <div>
            <dt>Linha analítica</dt>
            <dd>
              <code>{value.integrity.row_sha256.slice(0, 16)}…</code> ·{" "}
              {humanize(value.integrity.condition)}
            </dd>
          </div>
        </dl>
        <ul className="plain-list">
          {value.limitations.map((text) => (
            <li key={text}>{text}</li>
          ))}
        </ul>
      </details>
    </>
  );
}

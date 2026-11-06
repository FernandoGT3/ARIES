import { Badge, Panel } from "../components/ui";
import type { S50Document } from "../services/s50-contracts";

const labels: Record<string, string> = {
  S34_COMPATIBLE: "Política conservadora compatível",
  NEEDS_HUMAN_REVIEW: "Política experimental não validada",
  ABSTAINED: "Classificação abstida",
  NOT_RELEVANT: "Documento classificado como irrelevante",
  INCOMPLETE: "Etapas necessárias incompletas",
  PROCESSING_ERROR: "Falha de processamento",
  NOT_OBSERVED: "Priorização não observada",
  NO_SUPPORTED_RESISTANCE_MENTION:
    "Nenhuma menção de resistência suportada pela gramática limitada",
  RESISTANCE_MENTION_ONLY:
    "Menção de resistência sem evento afirmativo elegível",
  SUPPORTED_AFFIRMATIVE_AMR_EVENT:
    "Evento candidato afirmativo relacionado à resistência",
  EXTRACTION_POLICY_NOT_VALIDATED:
    "A extração experimental não possui política de pontuação validada",
  NEGATED_EVENT: "Evento candidato negado; excluído do score 2, não confirmado",
  UNCERTAIN_EVENT:
    "Evento candidato incerto; excluído do score 2, não confirmado",
  NO_DIRECT_AMR_RELATION: "Evento sem relação direta elegível com resistência",
  AFFIRMATION_NOT_SUPPORTED_BY_GRAMMAR:
    "Afirmação não sustentada pela gramática limitada",
  AFFIRMATIVE_AMR_EVENT:
    "Evento candidato afirmativo elegível; ocorrência não confirmada",
  EXPERIMENTAL_REVIEW_PRIORITY_NOT_HEALTH_RISK:
    "Prioridade experimental de revisão; não estima risco sanitário",
  LEXICAL_ABSENCE_NOT_AMR_ABSENCE:
    "Ausência lexical não comprova ausência de resistência",
  LEXICAL_MENTIONS_NOT_NORMALIZED: "Menções lexicais ainda não normalizadas",
  LIMITED_ENGLISH_GRAMMAR_AND_CROSS_SENTENCE_CONTEXT:
    "Gramática inglesa limitada e contexto entre sentenças restrito",
  REPEATED_MENTIONS_NOT_INDEPENDENT_EVIDENCE:
    "Menções repetidas não são evidências independentes",
  CANDIDATE_EVENTS_NOT_CONFIRMED:
    "Eventos candidatos sem confirmação independente",
  HUMAN_VALIDATION_NOT_PERFORMED: "Validação humana não realizada",
};
const scores = [
  "sem sinal suportado pela gramática limitada",
  "menção de resistência",
  "evento candidato afirmativo",
];
export function A09Consultative({
  value,
  explanation,
}: {
  value: S50Document["document"]["processing"]["a09"];
  explanation?: S50Document["document"]["processing"]["a09_explanation"];
}) {
  const review =
    explanation?.review_status ??
    (value.requires_human_review === true
      ? "REQUIRED"
      : value.requires_human_review === false
        ? "NOT_INDICATED"
        : "NOT_OBSERVED");
  return (
    <Panel
      title="A09 consultivo"
      description="Prioridade de revisão, sem estimativa de risco sanitário."
    >
      <p>
        <strong>
          {value.score === null
            ? `Prioridade indisponível: ${labels[value.state ?? "NOT_OBSERVED"] ?? "estado não reconhecido"}`
            : `Prioridade de revisão: ${value.score} — ${scores[value.score]}`}
        </strong>
      </p>
      <p>
        {review === "REQUIRED"
          ? "Revisão humana necessária"
          : review === "NOT_INDICATED"
            ? "Revisão humana não indicada pela política"
            : "Necessidade de revisão humana não observada"}
        . Revisão realizada: não observada.
      </p>
      <p>
        Elegibilidade:{" "}
        {explanation?.eligibility === "ELIGIBLE"
          ? "política S34 verificada na origem"
          : explanation?.eligibility === "NOT_ELIGIBLE"
            ? "extração experimental sem score"
            : "não observada"}
        .
      </p>
      {value.method && (
        <p>
          Política: {value.method} / {value.version}
        </p>
      )}
      <p>
        Justificativa:{" "}
        {labels[value.reason ?? ""] ?? "não disponível no resultado persistido"}
        .
      </p>
      <p>
        Menções são ocorrências textuais; eventos permanecem candidatos não
        confirmados. Score zero não comprova ausência de resistência. Validade
        contratual não constitui avaliação científica.
      </p>
      {explanation?.reference_status === "REDACTED" ? (
        <p>Referências redigidas pelos direitos de exibição.</p>
      ) : (
        <>
          <ul>
            {explanation?.references.map((ref) => (
              <li key={`${ref.kind}-${ref.id}`}>
                {ref.kind === "mention" ? "Menção textual" : "Evento candidato"}
                :{" "}
                {ref.evidence_id ? (
                  <a href={`#evidence-${ref.evidence_id}`}>
                    Ver evidência permitida
                  </a>
                ) : (
                  "referência literal indisponível"
                )}
              </li>
            ))}
          </ul>
          {explanation?.reference_status !== "AVAILABLE" && (
            <p>
              Evidências de suporte completas não disponíveis nesta projeção.
            </p>
          )}
          <ul>
            {explanation?.event_reviews.map((event) => (
              <li key={event.event_id}>
                {labels[event.reason_code] ??
                  "Motivo não reconhecido; consulte detalhes técnicos"}
                .
              </li>
            ))}
          </ul>
        </>
      )}
      <Badge tone="warning">Alertas desabilitados</Badge>
      <ul>
        {value.limitations?.map((code) => (
          <li key={code}>
            {labels[code] ??
              "Limitação técnica não traduzida; consulte o código abaixo"}
            .
          </li>
        ))}
      </ul>
      <details>
        <summary>Detalhes técnicos A09</summary>
        <p>
          Estado: {value.state ?? "NOT_OBSERVED"} · Motivo:{" "}
          {value.reason ?? "NOT_OBSERVED"} · <code>alert_authorized=false</code>
        </p>
        {explanation?.assessment_sha256 && (
          <p>
            Hash da avaliação: <code>{explanation.assessment_sha256}</code>
          </p>
        )}
        <ul>
          {value.limitations?.map((code) => (
            <li key={code}>
              <code>{code}</code>
            </li>
          ))}
        </ul>
        <ul>
          {explanation?.references.map((ref) => (
            <li key={`${ref.kind}-${ref.id}`}>
              <code>{ref.id}</code>
            </li>
          ))}
        </ul>
        <ul>
          {explanation?.event_reviews.map((event) => (
            <li key={event.event_id}>
              <code>
                {event.event_id}: {event.reason_code}; negation={event.negation}
                ; uncertainty={event.uncertainty}
              </code>
            </li>
          ))}
        </ul>
      </details>
    </Panel>
  );
}

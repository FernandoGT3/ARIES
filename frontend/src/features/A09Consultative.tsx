import { BellOff } from "lucide-react";
import { Panel, StatusPill } from "../components/ui";
import type { S50Document } from "../services/s50-contracts";
import {
  a09Labels as labels,
  a09ReviewStatus,
  a09ScoreMeaning as scores,
  describePriority,
  reviewText,
} from "../services/s50-presentation";
import type {
  A09Support,
  ReferenceStatus,
} from "../services/s50-investigation";

const referenceText: Record<Exclude<ReferenceStatus, "available">, string> = {
  missing: "evidência não informada pela explicação",
  incompatible: "referência não corresponde a uma evidência deste documento",
  ambiguous: "referência ambígua; navegação não oferecida",
};
const supportText = (support: A09Support) =>
  support.status === "complete"
    ? `Todas as ${support.references.length} referências foram localizadas entre as evidências permitidas.`
    : support.status === "partial"
      ? `Suporte parcial: ${support.resolved} de ${support.references.length} referências localizadas. Não constitui justificativa científica completa.`
      : null;

export function A09Consultative({
  value,
  explanation,
  support,
  inspect,
}: {
  value: S50Document["document"]["processing"]["a09"];
  explanation?: S50Document["document"]["processing"]["a09_explanation"];
  /** Referências confirmadas localmente contra as evidências do documento. */
  support?: A09Support;
  /** Abre a evidência confirmada no explorador e registra o acionador. */
  inspect?: (evidenceId: string, triggerId: string) => void;
}) {
  const review = a09ReviewStatus(value, explanation);
  const priority = describePriority(value);
  return (
    <Panel
      title="Situação consultiva · A09"
      description="Prioridade de revisão calculada na origem, sem estimativa de risco sanitário."
      className="a09-panel"
    >
      <div className="a09-headline">
        <span
          className={`a09-score ${value.score === null ? "is-empty" : ""}`}
          aria-hidden="true"
        >
          {value.score ?? "—"}
        </span>
        <div>
          <p>
            <strong>
              {value.score === null
                ? `Prioridade indisponível: ${labels[value.state ?? "NOT_OBSERVED"] ?? "estado não reconhecido"}`
                : `Prioridade de revisão: ${value.score} — ${scores[value.score]}`}
            </strong>
          </p>
          <p className="metadata">{priority.description}</p>
        </div>
      </div>
      <dl className="fact-list">
        <div>
          <dt>Necessidade de revisão</dt>
          <dd>
            <StatusPill
              value={{
                label: reviewText[review],
                tone: review === "REQUIRED" ? "attention" : "neutral",
                code: review,
              }}
            />
          </dd>
        </div>
        <div>
          <dt>Revisão humana</dt>
          <dd>Revisão realizada: não observada.</dd>
        </div>
        <div>
          <dt>Elegibilidade</dt>
          <dd>
            {explanation?.eligibility === "ELIGIBLE"
              ? "Política S34 verificada na origem"
              : explanation?.eligibility === "NOT_ELIGIBLE"
                ? "Extração experimental sem score"
                : "Não observada"}
          </dd>
        </div>
        {value.method && (
          <div>
            <dt>Política</dt>
            <dd>
              {value.method} / {value.version}
            </dd>
          </div>
        )}
        <div className="fact-wide">
          <dt>Justificativa</dt>
          <dd>
            {labels[value.reason ?? ""] ??
              "Não disponível no resultado persistido"}
          </dd>
        </div>
      </dl>
      <p className="interpretation-note">
        Menções são ocorrências textuais; eventos permanecem candidatos não
        confirmados. Score zero não comprova ausência de resistência. Validade
        contratual não constitui avaliação científica.
      </p>
      {explanation?.reference_status === "REDACTED" ? (
        <p className="metadata">
          Referências redigidas pelos direitos de exibição.
        </p>
      ) : (
        <>
          {support && support.references.length > 0 ? (
            <>
              <h3 className="subheading">Referências da decisão</h3>
              <ul className="plain-list a09-references">
                {support.references.map((ref, index) => (
                  <li key={`${ref.kind}-${ref.id}-${index}`}>
                    {ref.kind === "mention"
                      ? "Menção textual"
                      : "Evento candidato"}
                    :{" "}
                    {ref.status === "available" && ref.evidenceId ? (
                      <a
                        id={`a09-ref-${index}`}
                        className="text-link"
                        href={`#evidence-${ref.evidenceId}`}
                        onClick={(event) => {
                          if (!inspect) return;
                          event.preventDefault();
                          inspect(ref.evidenceId!, `a09-ref-${index}`);
                        }}
                      >
                        Ver evidência permitida
                      </a>
                    ) : (
                      referenceText[
                        ref.status as Exclude<ReferenceStatus, "available">
                      ]
                    )}
                  </li>
                ))}
              </ul>
              {supportText(support) && (
                <p className="metadata">{supportText(support)}</p>
              )}
            </>
          ) : (
            !support &&
            explanation &&
            explanation.references.length > 0 && (
              <>
                <h3 className="subheading">Referências da decisão</h3>
                <ul className="plain-list">
                  {explanation.references.map((ref) => (
                    <li key={`${ref.kind}-${ref.id}`}>
                      {ref.kind === "mention"
                        ? "Menção textual"
                        : "Evento candidato"}
                      :{" "}
                      {ref.evidence_id ? (
                        <a
                          className="text-link"
                          href={`#evidence-${ref.evidence_id}`}
                        >
                          Ver evidência permitida
                        </a>
                      ) : (
                        "referência literal indisponível"
                      )}
                    </li>
                  ))}
                </ul>
              </>
            )
          )}
          {explanation && explanation.reference_status !== "AVAILABLE" && (
            <p className="metadata">
              Evidências de suporte completas não disponíveis nesta projeção.
            </p>
          )}
          {explanation && explanation.event_reviews.length > 0 && (
            <ul className="plain-list">
              {explanation.event_reviews.map((event) => (
                <li key={event.event_id}>
                  {labels[event.reason_code] ??
                    "Motivo não reconhecido; consulte detalhes técnicos"}
                  .
                </li>
              ))}
            </ul>
          )}
        </>
      )}
      <p className="alert-disabled">
        <BellOff size={15} aria-hidden="true" />
        <span>Alertas desabilitados</span>
      </p>
      {value.limitations && value.limitations.length > 0 && (
        <>
          <h3 className="subheading">Limitações declaradas</h3>
          <ul className="plain-list">
            {value.limitations.map((code) => (
              <li key={code}>
                {labels[code] ??
                  "Limitação técnica não traduzida; consulte o código abaixo"}
                .
              </li>
            ))}
          </ul>
        </>
      )}
      <details className="technical-details">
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

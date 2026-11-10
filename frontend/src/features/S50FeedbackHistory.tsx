import { CornerDownRight, History } from "lucide-react";
import { StatusPill } from "../components/ui";
import type { S50Document } from "../services/s50-contracts";
import {
  describeDecision,
  describeEventProvenance,
  formatInstant,
  historyEntries,
  type FeedbackEvent,
} from "../services/s50-feedback";
import { describeEvidenceKind, stageNames } from "../services/s50-presentation";

type Evidence = S50Document["document"]["evidence"][number];

/** UX-04C — histórico auditável; correções são novos eventos, nunca edição. */
export function S50FeedbackHistory({
  history,
  evidence,
  highlight,
}: {
  history: readonly FeedbackEvent[];
  evidence: readonly Evidence[];
  /** event_sha256 recém-confirmado, destacado na linha do tempo. */
  highlight: string | null;
}) {
  if (history.length === 0)
    return (
      <p className="history-empty">
        <History size={15} aria-hidden="true" /> Nenhum registro anterior para
        este resultado.
      </p>
    );
  const entries = historyEntries(history);
  return (
    <ol className="feedback-timeline" aria-label="Registros de feedback">
      {entries.map((entry) => {
        const decision = describeDecision(entry.event.decision);
        const provenance = describeEventProvenance(entry.event.provenance);
        const linked = (entry.event.evidence_ids ?? []).map(
          (id) =>
            evidence.find((item) => item.evidence_id === id) ?? {
              evidence_id: id,
            },
        );
        return (
          <li
            key={entry.event.event_sha256}
            className={`timeline-entry ${entry.corrects !== null ? "is-correction" : ""} ${entry.event.event_sha256 === highlight ? "is-new" : ""}`}
          >
            <header>
              <span className="timeline-index">#{entry.index}</span>
              <strong>{decision.label}</strong>
              {!decision.known && <code>{entry.event.decision}</code>}
              {entry.current && (
                <span className="reading-tag">Registro mais recente</span>
              )}
              {entry.event.event_sha256 === highlight && (
                <span className="reading-tag">Confirmado agora</span>
              )}
            </header>
            <p className="timeline-kind">
              {entry.corrects !== null ? (
                <>
                  <CornerDownRight size={13} aria-hidden="true" /> Correção do
                  registro #{entry.corrects}; o registro anterior permanece no
                  histórico.
                </>
              ) : entry.dangling ? (
                "Correção de um registro que não aparece neste histórico."
              ) : (
                "Registro inicial"
              )}
            </p>
            <blockquote>{entry.event.rationale}</blockquote>
            <p className="timeline-meta">
              <span>{entry.event.operator}</span>
              <time dateTime={entry.event.created_at}>
                {formatInstant(entry.event.created_at)}
              </time>
              <StatusPill
                value={{
                  label: provenance.label,
                  tone:
                    entry.event.provenance === "TEST_ONLY"
                      ? "attention"
                      : "info",
                  code: entry.event.provenance,
                }}
              />
            </p>
            {linked.length > 0 && (
              <ul
                className="timeline-evidence"
                aria-label="Evidências associadas"
              >
                {linked.map((item) => (
                  <li key={item.evidence_id}>
                    {"stage" in item
                      ? `${stageNames[item.stage] ?? item.stage} · ${describeEvidenceKind(item.kind)}`
                      : "Evidência fora da vista atual"}
                  </li>
                ))}
              </ul>
            )}
            <details className="technical-details">
              <summary>Identificação técnica</summary>
              <dl className="code-list">
                <div>
                  <dt>event_sha256</dt>
                  <dd>
                    <code>{entry.event.event_sha256}</code>
                  </dd>
                </div>
                {entry.event.request_id && (
                  <div>
                    <dt>request_id</dt>
                    <dd>
                      <code>{entry.event.request_id}</code>
                    </dd>
                  </div>
                )}
                <div>
                  <dt>supersedes</dt>
                  <dd>
                    <code>{String(entry.event.supersedes ?? null)}</code>
                  </dd>
                </div>
                <div>
                  <dt>created_at</dt>
                  <dd>
                    <code>{entry.event.created_at}</code>
                  </dd>
                </div>
                <div>
                  <dt>decision</dt>
                  <dd>
                    <code>{entry.event.decision}</code>
                  </dd>
                </div>
              </dl>
            </details>
          </li>
        );
      })}
    </ol>
  );
}

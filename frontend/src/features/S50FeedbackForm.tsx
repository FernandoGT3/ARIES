import { useId, type RefObject } from "react";
import { Send } from "lucide-react";
import type { S50Document } from "../services/s50-contracts";
import {
  RATIONALE_LIMIT,
  codePoints,
  decisionOptions,
  type Draft,
  type DraftIssues,
} from "../services/s50-feedback";
import {
  describeEvidenceKind,
  describeSpanField,
  stageNames,
} from "../services/s50-presentation";

type Evidence = S50Document["document"]["evidence"][number];

/** UX-04B — decisão, justificativa e evidências opcionais. */
export function S50FeedbackForm({
  draft,
  update,
  decisions,
  evidence,
  issues,
  showIssues,
  locked,
  correcting,
  submit,
  headingRef,
}: {
  draft: Draft;
  update: (draft: Partial<Draft>) => void;
  decisions: readonly string[];
  evidence: readonly Evidence[];
  issues: DraftIssues;
  showIssues: boolean;
  locked: boolean;
  correcting: boolean;
  submit: () => void;
  headingRef: RefObject<HTMLHeadingElement | null>;
}) {
  const id = useId();
  const options = decisionOptions(decisions);
  const used = codePoints(draft.rationale);
  const near = used > RATIONALE_LIMIT * 0.9;
  const show = (key: keyof DraftIssues) =>
    showIssues ? issues[key] : undefined;
  return (
    <form
      className="feedback-form"
      noValidate
      onSubmit={(event) => {
        event.preventDefault();
        submit();
      }}
    >
      <h3 ref={headingRef} tabIndex={-1} className="feedback-step">
        {correcting ? "Registro corretivo" : "Sua avaliação"}
      </h3>
      {correcting && (
        <p className="metadata">
          Um novo evento será gravado depois do registro mais recente. O
          registro anterior não é editado nem apagado.
        </p>
      )}
      <fieldset
        className="decision-group"
        disabled={locked}
        aria-describedby={show("decision") ? `${id}-decision-error` : undefined}
        aria-invalid={show("decision") ? true : undefined}
      >
        <legend>
          Decisão <span className="required">(obrigatória)</span>
        </legend>
        {options.length === 0 ? (
          <p className="metadata">
            Nenhuma decisão foi autorizada pelo serviço para este contexto; o
            registro está bloqueado.
          </p>
        ) : (
          <div className="decision-options">
            {options.map((option) => (
              <label
                key={option.code}
                className={`decision-option ${draft.decision === option.code ? "is-selected" : ""}`}
              >
                <input
                  type="radio"
                  name={`${id}-decision`}
                  value={option.code}
                  checked={draft.decision === option.code}
                  onChange={() => update({ decision: option.code })}
                />
                <span>
                  <strong>{option.label}</strong>
                  <small>{option.description}</small>
                  {!option.known && <code>{option.code}</code>}
                </span>
              </label>
            ))}
          </div>
        )}
        {show("decision") && (
          <p id={`${id}-decision-error`} className="field-error">
            {issues.decision}
          </p>
        )}
      </fieldset>

      <div className="field">
        <label htmlFor={`${id}-rationale`}>
          Justificativa <span className="required">(obrigatória)</span>
        </label>
        <p id={`${id}-rationale-help`} className="field-help">
          Explique em um parágrafo o que motivou a decisão, citando o que foi
          observado no resultado. Não inclua dados pessoais, segredos ou
          conteúdo protegido; o texto é gravado como escrito.
        </p>
        <textarea
          id={`${id}-rationale`}
          value={draft.rationale}
          disabled={locked}
          rows={4}
          aria-invalid={show("rationale") ? true : undefined}
          aria-describedby={`${id}-rationale-help ${id}-rationale-count${show("rationale") ? ` ${id}-rationale-error` : ""}`}
          onChange={(event) => update({ rationale: event.target.value })}
        />
        <p
          id={`${id}-rationale-count`}
          className={`field-count ${near ? "is-near" : ""} ${used > RATIONALE_LIMIT ? "is-over" : ""}`}
        >
          {used.toLocaleString("pt-BR")} de{" "}
          {RATIONALE_LIMIT.toLocaleString("pt-BR")} caracteres
        </p>
        {show("rationale") && (
          <p id={`${id}-rationale-error`} className="field-error">
            {issues.rationale}
          </p>
        )}
      </div>

      <fieldset className="evidence-picker" disabled={locked}>
        <legend>
          Evidências associadas <span className="optional">(opcional)</span>
        </legend>
        {evidence.length === 0 ? (
          <p className="metadata">
            Este documento não tem evidências exibíveis; a avaliação pode ser
            registrada sem elas.
          </p>
        ) : (
          <>
            <p className="field-help">
              Marque apenas as evidências que sustentam sua justificativa.
              Nenhuma é associada automaticamente; trechos do contexto RAG não
              podem ser associados.
            </p>
            <ul>
              {evidence.map((entry) => {
                const checked = draft.evidence.includes(entry.evidence_id);
                return (
                  <li key={entry.evidence_id}>
                    <label
                      className={`evidence-choice ${checked ? "is-selected" : ""}`}
                    >
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={(event) =>
                          update({
                            evidence: event.target.checked
                              ? [...draft.evidence, entry.evidence_id]
                              : draft.evidence.filter(
                                  (value) => value !== entry.evidence_id,
                                ),
                          })
                        }
                      />
                      <span>
                        <span className="evidence-item-head">
                          <span className="agent-tag">
                            {stageNames[entry.stage] ?? entry.stage}
                          </span>
                          <span>{describeEvidenceKind(entry.kind)}</span>
                        </span>
                        <span
                          className={`evidence-item-text ${entry.text ? "" : "is-empty"}`}
                        >
                          {entry.text ??
                            (entry.span
                              ? `Somente posição: ${describeSpanField(entry.span.field)}, ${entry.span.start}–${entry.span.end}`
                              : "Trecho e posição não disponibilizados")}
                        </span>
                      </span>
                    </label>
                  </li>
                );
              })}
            </ul>
            <p className="metadata" aria-live="polite">
              {draft.evidence.length === 0
                ? "Nenhuma evidência selecionada."
                : `${draft.evidence.length} ${draft.evidence.length === 1 ? "evidência selecionada" : "evidências selecionadas"}.`}
            </p>
          </>
        )}
        {show("evidence") && <p className="field-error">{issues.evidence}</p>}
      </fieldset>

      <div className="feedback-actions">
        <button
          type="submit"
          className="button primary"
          disabled={locked || decisions.length === 0}
        >
          <Send size={15} aria-hidden="true" />
          {correcting ? "Registrar revisão corretiva" : "Registrar feedback"}
        </button>
        <p className="metadata">
          O registro grava sua decisão, a justificativa, o operador autenticado
          e a data do servidor.
        </p>
      </div>
    </form>
  );
}

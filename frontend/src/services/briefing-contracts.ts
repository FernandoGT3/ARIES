import { z } from "zod";

/**
 * Contrato `aries-briefing-presentation-v1` do Briefing ARIES (E2).
 * Agrega o acervo ChatGPT (material externo, nunca evidência nem gold), o E23 e
 * os resultados ARIES já selados. O navegador só exibe: nada é calculado,
 * classificado ou resumido aqui.
 */
const sha = z.string().regex(/^[0-9a-f]{64}$/);
const count = z.number().int().nonnegative();
const counts = z.record(z.string(), count);
const text = z.string().nullable();
const day = z.string().regex(/^\d{4}-\d{2}-\d{2}$/);

export const briefingProvenanceSchema = z.enum([
  "AUTOMATED_EXECUTION_CONFIRMED",
  "RETROSPECTIVE_RECONSTRUCTION",
  "REPORT_WITHOUT_EXECUTION_EVIDENCE",
  "NO_TEXT_RECOVERED",
]);
export type BriefingProvenance = z.infer<typeof briefingProvenanceSchema>;
export const verificationClassSchema = z.enum([
  "VERIFIED",
  "PENDING",
  "FAILED",
]);
export type VerificationClass = z.infer<typeof verificationClassSchema>;
const completeness = z.enum([
  "FULL",
  "PARTIAL",
  "SUMMARY_ONLY",
  "MENTION_ONLY",
]);
const findingProvenance = z.enum([
  "EXTERNAL_SYNTHESIS",
  "EXTERNAL_RESEARCH_RECORD",
  "PRIMARY_DOCUMENT_EXCERPT_RECORDED",
]);

const periodStats = z.strictObject({
  findings: count,
  finding_types: counts,
  sources: count,
  verification: counts,
  aries_processed: count,
  not_processed: count,
  /** Fontes ligadas a documento do piloto E3-B exibível agora (E3-D); separado do E23. */
  pilot_processed: count,
});
export type BriefingPeriodStats = z.infer<typeof periodStats>;

/**
 * Três dimensões distintas por período, sem rótulo novo: dimensões de Saúde
 * Única registradas pelo ChatGPT; destaque editorial (tipos de achado, em
 * `stats.finding_types`); pertinência AMR do A05 só de documentos exibíveis.
 */
const themesSchema = z.strictObject({
  one_health_dimensions: counts,
  findings_with_dimensions: count,
  aries_documents: count,
  a05_pertinence: z.strictObject({ C0: counts, "C1-v2": counts }),
});
export type BriefingThemes = z.infer<typeof themesSchema>;

const periodSummary = {
  period_id: day,
  title: z.string(),
  report_date: day,
  coverage: z.strictObject({ start: text, end: text }),
  provenance_class: briefingProvenanceSchema,
  completeness,
  generated_at: text,
  generated_at_basis: z.string(),
  recovered_at: text,
  limitations: z.array(z.string()),
  sources: z.array(z.string()),
  stats: periodStats,
  themes: themesSchema,
};
export const briefingPeriodSummarySchema = z.strictObject(periodSummary);
export type BriefingPeriodSummary = z.infer<typeof briefingPeriodSummarySchema>;

export const briefingFindingSchema = z.strictObject({
  finding_id: z.string().min(1),
  title: z.string(),
  type: z.string().regex(/^[A-Z][A-Z_]*$/),
  provenance_class: findingProvenance,
  publication_date: text,
  identified_at: text,
  description: text,
  evidence_presented: text,
  limitations_uncertainties: text,
  monitoring_reason: text,
  one_health_dimensions: z.array(z.string()),
  sources: z.array(z.string()),
  aries_documents: z.array(z.string()),
  /** Documentos do piloto E3-B exibíveis agora ligados às fontes do achado. */
  pilot_documents: z.array(z.string()),
  scientific_status: z.literal("EXTERNAL_MATERIAL_NOT_EVIDENCE_NOT_GOLD"),
});
export type BriefingFinding = z.infer<typeof briefingFindingSchema>;

const safeHttp = z
  .string()
  .refine((value) => /^https?:\/\/[^\s@]+$/.test(value), "URL insegura");
export const briefingSourceSchema = z
  .strictObject({
    source_id: z.string().min(1),
    title: text,
    url: safeHttp.nullable(),
    doi: text,
    pmid: text,
    verification_status: z.string(),
    verification_class: verificationClassSchema,
    e23: text,
    s51a_candidate: text,
    identity_basis: text,
    /** Há documento E23 exibível agora; vínculo oculto por direitos sai como `false`. */
    aries_processed: z.boolean(),
    /** Documento do piloto E3-B exibível agora; oculto sai `null` (E3-D). */
    pilot_document: text,
    pilot_identity_basis: z.array(z.string()).nullable(),
    findings: z.array(z.string()),
    periods: z.array(day),
  })
  .refine(
    (s) =>
      s.aries_processed === (s.e23 !== null) &&
      (s.e23 !== null || s.identity_basis === null) &&
      (s.pilot_document === null) === (s.pilot_identity_basis === null),
    "processamento incoerente",
  );
export type BriefingSource = z.infer<typeof briefingSourceSchema>;

const stage = z.record(z.string(), z.unknown());
const conditionView = z.strictObject({
  query_identity: sha,
  display_state: z.string(),
  stages: z.record(z.string(), stage),
});
const c1v3View = z.strictObject({
  query_identity: sha,
  display_state: z.string(),
  populations: z.array(z.string()),
  variants: z.record(z.string(), z.record(z.string(), z.unknown())),
});
const a09View = z.strictObject({
  record_id: sha,
  area: z.string(),
  routing: z.string(),
  score: z.union([z.literal(0), z.literal(1), z.literal(2)]).nullable(),
  reason_code: z.string(),
  review_indication: z.string(),
  review_performed: z.string(),
  display_state: z.string(),
});
export const briefingDocumentSchema = z.strictObject({
  example_id: z.string().min(1),
  candidate_id: text,
  s51a_candidate: text,
  rank: z.number().int().positive().nullable(),
  category: z.string(),
  display_state: text,
  title: text,
  publication_date: text,
  conditions: z.strictObject({
    C0: conditionView.optional(),
    "C1-v2": conditionView.optional(),
    "C1-v3": c1v3View.optional(),
  }),
  a09: z.strictObject({
    C0: a09View.optional(),
    "C1-v2": a09View.optional(),
  }),
  chatgpt: z.strictObject({
    sources: z.array(z.string()),
    findings: z.array(z.string()),
    periods: z.array(day),
  }),
});
export type BriefingDocument = z.infer<typeof briefingDocumentSchema>;

/**
 * Piloto E3-B (E3-D, contrato `aries-briefing-pilot-v1`): documentos reais
 * processados pelo pipeline determinístico, lidos com direitos revalidados no
 * servidor. Só documentos exibíveis agora chegam aqui; dos demais, contagens.
 */
export const PILOT_LABEL =
  "Processado no piloto E3-B — pipeline determinístico, sem validação científica independente";
const pilotCountsSchema = z
  .strictObject({
    admitted: count.nullable(),
    displayable: count,
    not_displayable: count.nullable(),
    linked_sources: count,
    condition: z.literal("E3B_DETERMINISTIC_S42M"),
  })
  .refine(
    (c) =>
      c.admitted === null
        ? c.displayable === 0 && c.not_displayable === null
        : c.displayable + (c.not_displayable ?? -1) === c.admitted,
    "contagem do piloto incoerente",
  );
export type PilotCounts = z.infer<typeof pilotCountsSchema>;
const pilotId = z
  .string()
  .regex(/^[A-Za-z0-9][A-Za-z0-9._-]{0,63}:[A-Z][0-9]{1,2}$/);
const targetRef = z.strictObject({ target_id: z.string(), reason: z.string() });
export const pilotSummarySchema = z.strictObject({
  pilot_id: pilotId,
  target_id: z.string().min(1),
  role: z.enum(["PRIMARY", "RESERVE"]),
  substitutes: targetRef.nullable(),
  label: z.literal(PILOT_LABEL),
  scientific_status: z.literal("PILOT_DETERMINISTIC_NOT_VALIDATED"),
  human_review: z.literal("NOT_PERFORMED"),
  title: text,
  journal: text,
  publication_date: text,
  pmid: z.string().regex(/^[1-9]\d*$/),
  dois: z.array(z.string()),
  source: text,
  identity_basis: z.array(z.string()).nullable(),
  dimension_declared: z.string(),
  a05: z.strictObject({ label: text, decision: z.string() }).nullable(),
  a06: z.strictObject({ mentions: count, events: count }).nullable(),
  a08: z.strictObject({ status: z.string(), sentences: count }).nullable(),
  s34: z
    .strictObject({
      review_priority: z.union([z.literal(0), z.literal(1), z.literal(2)]),
      reason_code: z.string(),
    })
    .nullable(),
  display: z.strictObject({
    purpose: z.literal("DISPLAY_INTERNAL"),
    scope: z.array(z.enum(["title", "abstract", "metadata"])),
    basis: z.string().min(1),
    valid_until: text,
  }),
});
export type PilotSummary = z.infer<typeof pilotSummarySchema>;
const pilotDiagnostic = z.strictObject({
  target_id: z.string().min(1),
  role: z.enum(["PRIMARY", "RESERVE"]),
  decision: z.string(),
  reason: text,
  substitutes: targetRef.nullable(),
  requests: count,
  observation: text,
});
export type PilotDiagnostic = z.infer<typeof pilotDiagnostic>;
const pilotView = z.strictObject({
  presentation_version: z.literal("aries-briefing-pilot-v1"),
  label: z.literal(PILOT_LABEL),
  available: z.boolean(),
  unavailable_reason: text,
  counts: pilotCountsSchema,
  documents: z.array(pilotSummarySchema),
  diagnostics: z.array(pilotDiagnostic),
  integrity: z
    .strictObject({
      population_sha256: sha,
      run_id: z.string().min(1),
      mode: z.enum(["LIVE", "REPLAY"]),
      profile_id: z.string().min(1),
      profile_sha256: sha,
      run_status: z.string(),
      receipt_sha256: sha,
      reopened: z.literal(true),
      replay_equivalent: z.boolean().nullable(),
    })
    .nullable(),
  validity: z.strictObject({
    alert_authorized: z.literal(false),
    scientific_evaluation: z.literal("NOT_PERFORMED"),
    human_review: z.literal("NOT_PERFORMED"),
    llm_calls: z.literal(0),
  }),
  limitations: z.array(z.string()).min(1),
});
export type PilotView = z.infer<typeof pilotView>;
const sentence = z.strictObject({
  text: z.string(),
  field: z.string(),
  literal: z.boolean(),
});
export const pilotDocumentSchema = z.strictObject({
  presentation_version: z.literal("aries-briefing-pilot-v1"),
  briefing_sha256: sha,
  generated_at: z.string().min(1),
  document: pilotSummarySchema.extend({
    abstract: text,
    content_scope: text,
    languages: z.array(z.string()).nullable(),
    publication_types: z.array(text).nullable(),
  }),
  acquisition: z.strictObject({
    decision: z.literal("ADMITTED"),
    requests: count,
    response_sha256: z.array(sha),
    substitutes: targetRef.nullable(),
  }),
  stages: z.record(z.string(), z.string()),
  errors: z.record(z.string(), z.string()),
  a04: z.strictObject({
    prepared_id: z.string(),
    output_sha256: sha,
    language: text,
    characters: count,
    warnings: z.array(z.unknown()),
    transformation_version: z.string(),
  }),
  a05: z
    .strictObject({
      decision: z.string(),
      label: text,
      reason_code: z.string(),
      evidence: z.array(z.string()),
      classifier: z.string(),
    })
    .nullable(),
  a06: z
    .strictObject({
      state: z.string(),
      mentions: z.array(
        z.strictObject({
          category: z.string(),
          text: z.string(),
          normalized: text,
          field: z.string(),
          snippet: z.string(),
          rule_id: z.string(),
        }),
      ),
      events: z.array(z.record(z.string(), z.unknown())),
    })
    .nullable(),
  a08: z
    .strictObject({
      status: z.string(),
      structurally_valid: z.boolean(),
      sentences: z.array(sentence),
      limitations: z.array(z.string()),
    })
    .nullable(),
  s34: z
    .strictObject({
      review_priority: z.union([z.literal(0), z.literal(1), z.literal(2)]),
      reason_code: z.string(),
      state: z.string(),
      signal_candidate: z.boolean(),
      requires_human_review: z.boolean(),
      review_performed: z.literal(false),
      alert_authorized: z.literal(false),
      supporting_mentions: z.array(z.string()),
      event_reviews: z.array(z.unknown()),
      limitations: z.array(z.string()),
    })
    .nullable(),
  integrity: z.strictObject({
    document_id: z.string(),
    document_version: z.string(),
    content_sha256: sha,
    row_sha256: sha,
    analysis_configuration_sha256: sha,
    condition: z.literal("E3B_DETERMINISTIC_S42M"),
    run_id: z.string(),
    population_sha256: sha,
  }),
  limitations: z.array(z.string()).min(1),
});
export type PilotDocument = z.infer<typeof pilotDocumentSchema>;

const envelope = {
  presentation_version: z.literal("aries-briefing-presentation-v1"),
  briefing_sha256: sha,
  generated_at: z.string().min(1),
};

export const briefingOverviewSchema = z
  .strictObject({
    ...envelope,
    stats: z.strictObject({
      periods: count,
      findings_in_reports: count,
      findings_outside_reports: count,
      e23_documents: count,
      e23_with_chatgpt_mentions: count,
      e23_in_weekly_reports: count,
      sources: z.strictObject({
        sources: count,
        verification: counts,
        aries_processed: count,
        not_processed: count,
      }),
      sources_in_reports_not_processed: count,
      report_coverage: z.strictObject({
        rule: z.string().min(1),
        cited_in_reports: count,
        processed: count,
        not_processed: count,
        not_processed_linked_to_s51a_candidate: count,
      }),
      pilot: pilotCountsSchema.nullable(),
      report_coverage_pilot: z.strictObject({
        cited_in_reports: count,
        with_pilot_document: count,
      }),
    }),
    periods: z.array(briefingPeriodSummarySchema),
    documents: z.array(briefingDocumentSchema),
    validity: z.strictObject({
      alert_authorized: z.literal(false),
      scientific_evaluation: z.literal("NOT_PERFORMED"),
      llm_calls: z.literal(0),
      gold_reference: z.literal(false),
      chatgpt_material: z.literal("EXTERNAL_NOT_EVIDENCE_NOT_GOLD"),
    }),
    limitations: z.array(z.string()).min(1),
    display_revalidated: z.boolean(),
    inputs: z.strictObject({
      catalog_imports: z.array(z.string()),
      catalog_reports: z.array(z.string()),
      aries_views: z.record(z.string(), z.string()),
    }),
    archive: z.strictObject({ findings: count, stats: periodStats }),
  })
  .refine(
    (value) =>
      value.stats.report_coverage.not_processed ===
        value.stats.sources_in_reports_not_processed &&
      value.stats.report_coverage.processed +
        value.stats.report_coverage.not_processed ===
        value.stats.report_coverage.cited_in_reports &&
      value.stats.report_coverage_pilot.with_pilot_document <=
        value.stats.report_coverage_pilot.cited_in_reports,
    "cobertura incoerente",
  );
export type BriefingOverview = z.infer<typeof briefingOverviewSchema>;

const periodFull = z.strictObject({
  ...periodSummary,
  original_text: text,
  findings: z.array(briefingFindingSchema),
});
const archive = z.strictObject({
  period_id: z.literal("archive"),
  findings: z.array(briefingFindingSchema),
  stats: periodStats,
});
export const briefingPeriodSchema = z.strictObject({
  ...envelope,
  period: z.union([periodFull, archive]),
  sources: z.array(briefingSourceSchema),
});
export type BriefingPeriod = z.infer<typeof briefingPeriodSchema>;
export type BriefingPeriodContent = BriefingPeriod["period"];

export const briefingPilotSchema = z.strictObject({
  ...envelope,
  pilot: pilotView.nullable(),
});
export type BriefingPilot = z.infer<typeof briefingPilotSchema>;

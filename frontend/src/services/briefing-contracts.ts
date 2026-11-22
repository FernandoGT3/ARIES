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
    findings: z.array(z.string()),
    periods: z.array(day),
  })
  .refine(
    (s) =>
      s.aries_processed === (s.e23 !== null) &&
      (s.e23 !== null || s.identity_basis === null),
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
        value.stats.report_coverage.cited_in_reports,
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

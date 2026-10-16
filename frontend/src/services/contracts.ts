import { z } from "zod";

// Projeção de apresentação S38; não substitui validadores científicos.
export const kindSchema = z.enum(["HISTORICAL_S35", "PROSPECTIVE_S37"]);
export type Kind = z.infer<typeof kindSchema>;
export const stageNames = [
  "preparation",
  "classification",
  "extraction",
  "summarization",
  "prioritization",
] as const;
export const statusSchema = z.enum(["SUCCEEDED", "FAILED", "SKIPPED"]);
const text = z.string();
const count = z.number().int().nonnegative();
const label = z.enum(["relevant", "irrelevant"]).nullable();
const decision = z.enum(["classified", "abstained"]).nullable();
const score = z.union([z.literal(0), z.literal(1), z.literal(2)]).nullable();
const source = z.object({
  source_id: text,
  source_name: text,
  original_url: text.nullable(),
  collected_at: text,
  published_at_raw: text.nullable(),
  content_scope: text,
});
const envelope = z.object({
  presentation_version: z.literal("functional-demo-integration-v1"),
  bundle_kind: kindSchema,
  query_identity: text.nullable(),
});
export const spanSchema = z
  .object({
    field: z.enum(["normalized_title", "prepared_text"]),
    start: count,
    end: count,
  })
  .refine((s) => s.end > s.start);
const statuses = z.object({
  preparation: statusSchema,
  classification: statusSchema,
  extraction: statusSchema,
  summarization: statusSchema,
  prioritization: statusSchema,
});
export const itemSchema = z.object({
  query_identity: text.min(1),
  selection_key: text.optional(),
  document_id: text,
  document_version: text,
  prepared_id: text.nullable(),
  source,
  description: text.nullable(),
  label,
  classification_decision: decision,
  needs_review: z.boolean().nullable(),
  score,
  stages: statuses,
  extraction: text.nullable(),
  summary: text.nullable(),
});
export type Item = z.infer<typeof itemSchema>;
export const overviewSchema = envelope
  .extend({
    query_identity: z.null(),
    summary: z.object({
      documents: count,
      labels: z.record(text, count),
      sources: z.record(text, count),
      scores: z.record(text, count),
      mentions: count.optional(),
      candidate_events: count.optional(),
      evidence_spans: count.optional(),
      error_count: count.optional(),
      review_candidates: count.optional(),
      alert_authorized: z.boolean().optional(),
      scientific_evaluation: text.optional(),
      logical_sha256: text.optional(),
    }),
    items: z.array(itemSchema),
  })
  .superRefine((data, ctx) => {
    if (
      data.items.length !== data.summary.documents ||
      new Set(data.items.map((i) => i.query_identity)).size !==
        data.items.length
    )
      ctx.addIssue({
        code: "custom",
        message: "Identidades/contagem inconsistentes.",
      });
    if (
      data.bundle_kind === "PROSPECTIVE_S37" &&
      data.items.some((i) => i.selection_key !== i.query_identity)
    )
      ctx.addIssue({
        code: "custom",
        message: "selection_key ausente/inconsistente.",
      });
  });
export type Overview = z.infer<typeof overviewSchema>;
const stage = <T extends z.ZodType>(schema: T) =>
  z.object({
    status: statusSchema,
    error_code: text.nullable(),
    result: schema.nullable(),
  });
const classification = z.object({
  classifier_id: text,
  classifier_version: text,
  decision: z.enum(["classified", "abstained"]),
  label,
  reason_code: text,
  evidence: z.array(spanSchema),
  result_sha256: text,
});
const extraction = z.object({
  state: text,
  method: text,
  version: text,
  mentions: z.array(z.object({ text, category: text, evidence: spanSchema })),
  events: z.array(
    z.object({
      text,
      event_type: text,
      negation: text,
      uncertainty: text,
      state: text,
      evidence: spanSchema,
    }),
  ),
});
const summarization = z.object({
  status: text,
  summary: text.nullable(),
  method: text,
  version: text,
  evidence: z.array(z.object({ text, span: spanSchema })),
  limitations: z.array(text),
});
const prioritization = z.object({
  state: text,
  method: text,
  version: text,
  requires_human_review: z.boolean(),
  alert_authorized: z.boolean(),
  decision: z.object({ review_priority: score, reason_code: text }),
  limitations: z.array(text),
});
export const documentSchema = envelope
  .extend({
    query_identity: text.min(1),
    analysis: z.object({
      document_id: text,
      document_version: text,
      prepared_id: text.nullable(),
      source,
      stages: z.object({
        preparation: stage(
          z.object({ prepared_id: text, snapshot_sha256: text }),
        ),
        classification: stage(classification),
        extraction: stage(extraction),
        summarization: stage(summarization),
        prioritization: stage(prioritization),
      }),
    }),
  })
  .superRefine((data, ctx) => {
    for (const s of Object.values(data.analysis.stages)) {
      if ((s.status === "SUCCEEDED") !== (s.result !== null))
        ctx.addIssue({
          code: "custom",
          message: "Estado/resultado inconsistente.",
        });
    }
  });
export type DocumentResponse = z.infer<typeof documentSchema>;
export const evidenceStages = [
  "classification",
  "mentions",
  "events",
  "summarization",
] as const;
export type EvidenceStage = (typeof evidenceStages)[number];
export const evidenceSchema = envelope.extend({
  query_identity: text.min(1),
  document_id: text,
  document_version: text,
  prepared_id: text,
  coordinate_system: z.literal("PREPARED_UNICODE_CODEPOINTS_HALF_OPEN"),
  stage: z.enum(evidenceStages),
  evidence: spanSchema,
  text,
});

export function safeUrl(value: string | null): string | null {
  if (
    !value ||
    [...value].some(
      (char) => char.charCodeAt(0) <= 32 || char.charCodeAt(0) === 127,
    )
  )
    return null;
  try {
    const url = new URL(value);
    return ["https:", "http:"].includes(url.protocol) &&
      !url.username &&
      !url.password
      ? url.href
      : null;
  } catch {
    return null;
  }
}

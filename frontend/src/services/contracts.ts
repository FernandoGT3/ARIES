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
  external_id: text.nullable().optional(),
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
    mode: text.optional(),
    execution_id: text.optional(),
    duration_seconds: z.number().nonnegative().optional(),
    queue: z
      .object({
        schema_version: text,
        human_review_performed: z.literal(false),
        alert_authorized: z.literal(false),
        review_items: z.array(
          z.object({
            query_identity: text,
            document_id: text,
            document_version: text,
            prepared_id: text,
            result_id: text,
            result_sha256: text,
            review_priority: score,
            alert_authorized: z.literal(false),
            decision: z.object({ review_priority: score, reason_code: text }),
          }),
        ),
      })
      .optional(),
    query_identity: z.null(),
    summary: z.object({
      documents: count,
      labels: z.record(text, count),
      sources: z.record(text, count),
      scores: z.record(text, count),
      extractions: z.record(text, count).optional(),
      summaries: z.record(text, count).optional(),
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
    for (const entry of data.queue?.review_items ?? []) {
      const item = data.items.find(
        (i) => i.query_identity === entry.query_identity,
      );
      if (
        !item ||
        item.document_id !== entry.document_id ||
        item.document_version !== entry.document_version ||
        item.prepared_id !== entry.prepared_id ||
        item.score !== entry.review_priority ||
        entry.decision.review_priority !== entry.review_priority
      )
        ctx.addIssue({
          code: "custom",
          message: "Referência da fila inconsistente.",
        });
    }
    if (
      data.bundle_kind === "HISTORICAL_S35" &&
      data.items.some((i) => i.document_id !== i.query_identity)
    )
      ctx.addIssue({
        code: "custom",
        message: "Identidade histórica inconsistente.",
      });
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
const preparedReference = z.object({
  prepared_id: text,
  snapshot_sha256: text,
  source_document_id: text.optional(),
  source_document_version: text.optional(),
  transformation_version: text.optional(),
  configuration_version: text.optional(),
});
const lineage = {
  prepared: preparedReference.optional(),
  result_id: text.optional(),
  result_sha256: text.optional(),
  classification_sha256: text.optional(),
  extraction_sha256: text.optional(),
  summary_sha256: text.optional(),
  schema_version: text.optional(),
};
const classification = z.object({
  ...lineage,
  configuration_version: text.optional(),
  task_version: text.optional(),
  label_guide_version: text.optional(),
  created_at: text.optional(),
  classifier_id: text,
  classifier_version: text,
  decision: z.enum(["classified", "abstained"]),
  label,
  reason_code: text,
  evidence: z.array(spanSchema),
  result_sha256: text,
});
const extraction = z.object({
  ...lineage,
  state: text,
  method: text,
  version: text,
  mentions: z.array(
    z.object({
      text,
      category: text,
      evidence: spanSchema,
      mention_id: text.optional(),
      rule_id: text.optional(),
    }),
  ),
  events: z.array(
    z.object({
      event_id: text.optional(),
      rule_id: text.optional(),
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
  ...lineage,
  status: text,
  summary: text.nullable(),
  method: text,
  version: text,
  evidence: z.array(z.object({ text, span: spanSchema })),
  limitations: z.array(text),
});
const prioritization = z.object({
  ...lineage,
  state: text,
  method: text,
  version: text,
  requires_human_review: z.boolean(),
  alert_authorized: z.literal(false),
  decision: z.object({ review_priority: score, reason_code: text }),
  limitations: z.array(text),
});
export const documentSchema = envelope
  .extend({
    query_identity: text.min(1),
    analysis: z.object({
      execution_id: text.optional(),
      rights_reference: text.optional(),
      document_id: text,
      document_version: text,
      prepared_id: text.nullable(),
      source,
      stages: z.object({
        preparation: stage(preparedReference),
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
export const evidenceSchema = envelope
  .extend({
    query_identity: text.min(1),
    document_id: text,
    document_version: text,
    prepared_id: text,
    coordinate_system: z.literal("PREPARED_UNICODE_CODEPOINTS_HALF_OPEN"),
    stage: z.enum(evidenceStages),
    evidence: spanSchema,
    text,
    rights_reference: text.optional(),
    source_document_version: text.optional(),
    category: text.nullable().optional(),
    rule: text.nullable().optional(),
    used_by_priority: z.boolean().optional(),
    context: z
      .object({ before: text, selected: text, after: text, span: spanSchema })
      .nullable()
      .optional(),
    qualifiers: z
      .object({
        category: text.optional(),
        event_type: text.optional(),
        negation: text.optional(),
        uncertainty: text.optional(),
        state: text.optional(),
        rule_id: text.optional(),
        mention_id: text.optional(),
        event_id: text.optional(),
      })
      .optional(),
    priority: prioritization.nullable().optional(),
  })
  .superRefine((data, ctx) => {
    if (
      [...data.text].length !== data.evidence.end - data.evidence.start ||
      (data.source_document_version !== undefined &&
        data.source_document_version !== data.document_version) ||
      (data.context &&
        (data.context.selected !== data.text ||
          data.context.span.field !== data.evidence.field ||
          data.context.span.start + [...data.context.before].length !==
            data.evidence.start ||
          data.evidence.end + [...data.context.after].length !==
            data.context.span.end))
    )
      ctx.addIssue({
        code: "custom",
        message: "Literal/intervalo Unicode inconsistente.",
      });
  });
export type EvidenceResponse = z.infer<typeof evidenceSchema>;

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

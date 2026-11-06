import { z } from "zod";

export const s50SourceSchema = z.enum([
  "FUNCTIONAL_BATCH",
  "PROSPECTIVE_BATCH",
]);
export type S50Source = z.infer<typeof s50SourceSchema>;
const text = z.string();
const count = z.number().int().nonnegative();
const sha = text.regex(/^[0-9a-f]{64}$/);
const sourceSchema = z.enum([
  "functional-batch-query-v1",
  "prospective-batch-query-v1",
]);
const a09Schema = z
  .object({
    score: z.union([z.literal(0), z.literal(1), z.literal(2)]).nullable(),
    alert_authorized: z.literal(false),
    state: text.optional(),
    method: text.optional(),
    version: text.optional(),
    requires_human_review: z.boolean().optional(),
    reason: text.optional(),
    decision: z.record(text, z.unknown()).optional(),
    limitations: z.array(text).optional(),
  })
  .strict();
const a09ExplanationSchema = z
  .object({
    schema: z.literal("s50-a09-explanation-v1"),
    eligibility: z.enum(["ELIGIBLE", "NOT_ELIGIBLE", "NOT_OBSERVED"]),
    review_status: z.enum(["REQUIRED", "NOT_INDICATED", "NOT_OBSERVED"]),
    review_performed: z.literal("NOT_OBSERVED"),
    reference_status: z.enum(["AVAILABLE", "NOT_AVAILABLE", "REDACTED"]),
    assessment_sha256: sha.optional(),
    references: z.array(
      z
        .object({
          kind: z.enum(["mention", "event"]),
          id: text,
          evidence_id: sha.optional(),
        })
        .strict(),
    ),
    event_reviews: z.array(
      z
        .object({
          event_id: text,
          reason_code: text,
          negation: text,
          uncertainty: text,
        })
        .strict(),
    ),
  })
  .strict()
  .superRefine((value, ctx) => {
    if (
      (value.eligibility === "ELIGIBLE" && !value.assessment_sha256) ||
      (value.reference_status === "REDACTED" &&
        (value.references.length > 0 || value.event_reviews.length > 0))
    )
      ctx.addIssue({ code: "custom", message: "Explicação A09 incompatível." });
  });
const envelope = z.object({
  presentation_version: z.literal("s50-a-presentation-v1"),
  presentation_sha256: sha,
  source_kind: s50SourceSchema,
  source_schema: sourceSchema,
  query_identity: sha.nullable(),
});
const overviewItem = z.object({
  query_identity: sha,
  document_id: text,
  document_version: text,
  status: text.nullish(),
  provenance: text.nullish(),
  content_redacted: z.boolean(),
  classification: z
    .object({
      status: text.optional(),
      decision: text.optional(),
      label: text.nullish(),
      reason_code: text.optional(),
    })
    .strict(),
  a09: a09Schema,
});
export const s50OverviewSchema = envelope
  .extend({
    query_identity: z.null(),
    batch: z.object({
      batch_id: text,
      plan_sha256: sha,
      provenance: text,
      real_generation_calls: count,
      scientific_evaluation: text,
      projection_access: text,
      counts: z.record(text, count),
      documents: count,
      redacted_documents: count,
      alert_authorized: z.literal(false),
    }),
    items: z.array(overviewItem),
  })
  .superRefine((value, ctx) => {
    if (
      value.items.length !== value.batch.documents ||
      value.batch.redacted_documents !==
        value.items.filter((item) => item.content_redacted).length ||
      new Set(value.items.map((item) => item.query_identity)).size !==
        value.items.length
    )
      ctx.addIssue({
        code: "custom",
        message: "Contagem S50-A inconsistente.",
      });
  });
export type S50Overview = z.infer<typeof s50OverviewSchema>;

const spanSchema = z
  .object({
    field: z.enum(["normalized_title", "prepared_text"]),
    start: count,
    end: count,
  })
  .refine((value) => value.end > value.start);
const resultSchema = z.record(text, z.unknown()).nullable();
const agentSchema = z
  .object({
    status: text,
    error: text.nullable(),
    result_sha256: sha.optional(),
    result: resultSchema,
  })
  .strict();
const evidenceSchema = z
  .object({
    evidence_id: sha,
    stage: z.enum(["classification", "extraction", "summarization"]),
    kind: text,
    span: spanSchema.optional(),
    text: text.optional(),
    mention_id: text.optional(),
    event_id: text.optional(),
    rule_id: text.optional(),
    category: text.optional(),
    event_type: text.optional(),
    negation: text.optional(),
    uncertainty: text.optional(),
    state: text.optional(),
    limitations: z.array(text).optional(),
  })
  .strict();
const ragReferenceObject = z
  .object({
    id: sha.optional(),
    sha256: sha.optional(),
    chunk_id: text.optional(),
    prepared_id: text.optional(),
    content_sha256: sha.optional(),
    rank: count.optional(),
    score: z.number().finite().optional(),
  })
  .strict()
  .refine((value) => Object.keys(value).length > 0);
const ragReference = z.union([text, ragReferenceObject]);
const ragAgent = z.object({
  included: z.array(ragReference).optional(),
  sent: z.array(ragReference).optional(),
  accessed: text.optional(),
  retrieval_consumed: z.boolean().optional(),
  cited: z.array(ragReference).optional(),
  citation_provenance: text.optional(),
  contract_validated: z.boolean().optional(),
});
export const s50DocumentSchema = envelope.extend({
  query_identity: sha,
  batch: z.object({ batch_id: text, plan_sha256: sha }),
  document: z.object({
    identity: z.record(text, z.unknown()),
    processing: z.object({
      status: text.nullish(),
      error: text.nullable(),
      route: text.optional(),
      category: text.optional(),
      decision: text.optional(),
      agents: z.object({
        classification: agentSchema,
        extraction: agentSchema,
        summarization: agentSchema,
      }),
      normalization: z.unknown().nullable(),
      a09: a09Schema,
      a09_explanation: a09ExplanationSchema.optional(),
    }),
    evidence: z.array(evidenceSchema),
    rag: z.object({
      retrieval_status: text.optional(),
      retrieval_sha256: sha.optional(),
      hits: z.array(
        z.object({
          chunk_id: text.optional(),
          prepared_id: text.optional(),
          content_sha256: sha.optional(),
          rank: count.optional(),
          score: z.number().finite().optional(),
        }),
      ),
      agents: z.record(text, ragAgent),
    }),
    validity: z.object({
      provenance: text,
      real_generation_calls: count,
      scientific_evaluation: text,
      content_redacted: z.boolean(),
      alert_authorized: z.literal(false),
      contract_validated: z.literal(true),
    }),
    limitations: z.array(text),
  }),
});
export type S50Document = z.infer<typeof s50DocumentSchema>;

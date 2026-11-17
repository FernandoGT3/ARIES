import { z } from "zod";

/**
 * Contrato `a09-consultative-queue-presentation-v1` da fila consultiva A09-P3.
 * Avaliações derivadas (A09-P2) dos resultados selados de C0 e C1-v2: não são
 * condições experimentais, risco epidemiológico nem alertas. Somente C0 pode ter
 * score S34; C1-v2 é recusado se trouxer score.
 */
export const a09ConditionSchema = z.enum(["C0", "C1-v2"]);
export type A09Condition = z.infer<typeof a09ConditionSchema>;

const sha = z.string().regex(/^[0-9a-f]{64}$/);
const code = z.string().regex(/^[A-Z][A-Z0-9_]{0,79}$/);
const count = z.number().int().nonnegative();
export const a09AreaSchema = z.enum(["REVIEW", "TECHNICAL", "NOT_INDICATED"]);
export type A09Area = z.infer<typeof a09AreaSchema>;
export const a09RoutingSchema = z.enum([
  "S34_COMPATIBLE",
  "NEEDS_HUMAN_REVIEW",
  "ABSTAINED",
  "NOT_RELEVANT",
  "INCOMPLETE",
  "PROCESSING_ERROR",
  "NOT_OBSERVED",
]);
export type A09Routing = z.infer<typeof a09RoutingSchema>;
export const a09IndicationSchema = z.enum([
  "REQUIRED",
  "NOT_INDICATED",
  "NOT_DETERMINED",
]);
export type A09Indication = z.infer<typeof a09IndicationSchema>;
const performed = z.enum(["NOT_OBSERVED", "RECORDED"]);
export const a09SupportSchema = z.enum([
  "AVAILABLE",
  "PARTIALLY_AVAILABLE",
  "NOT_AVAILABLE",
  "REDACTED",
  "NOT_APPLICABLE",
]);
export type A09SupportStatus = z.infer<typeof a09SupportSchema>;
const displayState = z.enum(["DISPLAYABLE", "REDACTED"]);
const score = z.union([z.literal(0), z.literal(1), z.literal(2)]).nullable();
const stage = z.enum(["A05", "A06", "A08"]);

const envelope = {
  presentation_version: z.literal("a09-consultative-queue-presentation-v1"),
  manifest_sha256: sha,
  corpus_sha256: sha,
};
const limitations = z.array(z.string()).min(1);

export const a09ItemSchema = z
  .strictObject({
    record_id: sha,
    condition: a09ConditionSchema,
    rank: z.number().int().positive(),
    candidate_id: z.string().min(1),
    document_id: z.string().min(1),
    document_version: z.string().min(1),
    area: a09AreaSchema,
    routing: a09RoutingSchema,
    score,
    reason_code: code,
    reason_stage: stage.nullable(),
    reason_text: z.string().min(1),
    review_indication: a09IndicationSchema,
    review_performed: performed,
    support_status: a09SupportSchema,
    display_state: displayState,
    display_reason: z.string().nullable(),
    s51_query_identity: sha,
  })
  .refine(
    (item) =>
      // Score só existe com a política S34 comprovada, e nunca em C1-v2.
      (item.score !== null) === (item.routing === "S34_COMPATIBLE") &&
      (item.condition === "C0" || item.score === null) &&
      (
        {
          REQUIRED: "REVIEW",
          NOT_DETERMINED: "TECHNICAL",
          NOT_INDICATED: "NOT_INDICATED",
        } as const
      )[item.review_indication] === item.area,
    { message: "Score ou área incompatível com o encaminhamento." },
  );
export type A09Item = z.infer<typeof a09ItemSchema>;

const conditionSummary = z.strictObject({
  assessments: count,
  areas: z.record(a09AreaSchema, count),
  routing: z.record(z.string(), count),
  s34_scored: count,
  s34_scores: z.record(z.string(), count),
  displayable: count,
  review_recorded: count,
});
const validity = z.strictObject({
  derived: z.literal(true),
  part_of_condition: z.literal(false),
  scientific_evaluation: z.literal("NOT_PERFORMED"),
  gold_reference: z.literal(false),
  alert_authorized: z.literal(false),
  derivation: z.strictObject({ method: z.string(), version: z.string() }),
  policies: z.strictObject({
    a09: z.strictObject({
      method: z.string(),
      version: z.string(),
      schema: z.string(),
    }),
    s34: z.strictObject({ method: z.string(), version: z.string() }),
  }),
});

export const a09OverviewSchema = z
  .strictObject({
    ...envelope,
    condition: z.null(),
    query_identity: z.null(),
    documents: count,
    assessments: count,
    s34_assessments: count,
    areas: z.record(a09AreaSchema, count),
    conditions: z.strictObject({
      C0: conditionSummary,
      "C1-v2": conditionSummary,
    }),
    validity,
    limitations,
  })
  .refine((value) => value.conditions["C1-v2"].s34_scored === 0, {
    message: "C1-v2 não pode ter score S34.",
  });
export type A09Overview = z.infer<typeof a09OverviewSchema>;

const group = z.strictObject({ s34: z.array(sha), unscored: z.array(sha) });
export const a09QueueSchema = z.strictObject({
  ...envelope,
  condition: a09ConditionSchema,
  query_identity: z.null(),
  order: z.strictObject({
    s34: z.literal("SCORE_DESC_THEN_PREPARED_ID"),
    unscored: z.literal("E23_RANK"),
    items: z.literal("E23_RANK"),
  }),
  items: z.array(a09ItemSchema),
  groups: z.strictObject({
    REVIEW: group,
    TECHNICAL: group,
    NOT_INDICATED: group,
  }),
  limitations,
});
export type A09Queue = z.infer<typeof a09QueueSchema>;

const reference = z.strictObject({
  kind: z.enum(["mention", "event"]),
  target_id: sha.nullable(),
  category: z.string().min(1),
  status: z.enum([
    "AVAILABLE",
    "NOT_AVAILABLE",
    "AMBIGUOUS",
    "INCOMPATIBLE",
    "REDACTED",
  ]),
  evidence_id: z.string().nullable(),
});
export type A09Reference = z.infer<typeof reference>;
const qualifier = z.enum(["explicit", "not_detected"]);
export const a09DocumentSchema = z.strictObject({
  ...envelope,
  condition: a09ConditionSchema,
  query_identity: sha,
  item: a09ItemSchema,
  record: z.strictObject({
    modality: z.enum(["RULE_BASELINE", "GENERATIVE", "UNKNOWN"]),
    derived_display_state: displayState,
    s34_derivation: z.enum([
      "DERIVED",
      "NOT_FORWARDED",
      "UPSTREAM_INCOMPLETE",
      "NOT_APPLICABLE_GENERATIVE",
    ]),
  }),
  assessment: z.strictObject({
    assessment_id: sha,
    assessment_sha256: sha,
    method: z.string(),
    version: z.string(),
    schema_version: z.string(),
    routing: a09RoutingSchema,
    score,
    score_method: z.string().nullable(),
    score_version: z.string().nullable(),
    s34_assessment_sha256: sha.nullable(),
    reason: z.strictObject({
      code,
      stage: stage.nullable(),
      description: z.string().min(1),
      criteria: z.array(z.strictObject({ code, value: z.string() })),
    }),
    limitations: z.array(
      z.strictObject({ code, description: z.string().min(1) }),
    ),
    support: z.strictObject({
      status: a09SupportSchema,
      references: z.array(reference),
      events: z.array(
        z.strictObject({
          event_id: sha,
          event_type: z.string(),
          negation: qualifier,
          uncertainty: qualifier,
          candidate_state: z.literal("TEXTUAL_CANDIDATE_NOT_CONFIRMED"),
          s34_reason_code: code.nullable(),
        }),
      ),
    }),
    review: z.strictObject({
      indication: a09IndicationSchema,
      performed,
    }),
    upstream: z.array(
      z.strictObject({
        stage,
        outcome: z.string(),
        reason_code: z.string().nullable(),
        method: z.string().nullable(),
        version: z.string().nullable(),
        result_sha256: sha.nullable(),
      }),
    ),
    alert_authorized: z.literal(false),
  }),
  limitations,
});
export type A09Document = z.infer<typeof a09DocumentSchema>;

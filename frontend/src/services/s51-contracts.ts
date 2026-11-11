import { z } from "zod";

/**
 * Contrato `s51-experiment-presentation-v1`: projeção read-only das condições
 * experimentais S51 sobre o corpus E23. Somente C0 possui adaptador; C1 não é
 * aceito até existir pacote íntegro e autorizado.
 */
export const s51ConditionSchema = z.enum(["C0"]);
export type S51Condition = z.infer<typeof s51ConditionSchema>;

const text = z.string();
const count = z.number().int().nonnegative();
const sha = text.regex(/^[0-9a-f]{64}$/);
const fieldSchema = z.enum(["normalized_title", "prepared_text"]);
export type S51Field = z.infer<typeof fieldSchema>;
export const s51StageNames = ["A05", "A06", "A08"] as const;
export type S51StageName = (typeof s51StageNames)[number];
const stageStatus = z.enum([
  "SUCCEEDED",
  "ABSTAINED",
  "OPERATIONAL_ERROR",
  "SKIPPED",
]);
export const s51CategorySchema = z.enum([
  "NEWS",
  "SCIENTIFIC_ARTICLE",
  "OFFICIAL_COMMUNICATION",
]);
export type S51Category = z.infer<typeof s51CategorySchema>;
const displayState = z.enum(["DISPLAYABLE", "REDACTED"]);
const displayReason = z
  .enum([
    "RIGHTS_REVOKED",
    "RIGHTS_EXPIRED",
    "PURPOSE_INCOMPATIBLE",
    "DISPLAY_NOT_GRANTED",
    "GOVERNANCE_INCOMPATIBLE",
  ])
  .nullable();

const validitySchema = z
  .object({
    provenance: z.literal("DETERMINISTIC_RULE_BASELINE"),
    scientific_evaluation: z.literal("NOT_PERFORMED"),
    metrics: z.null(),
    gold_reference: z.literal(false),
    alert_authorized: z.literal(false),
    rag: z.literal("NOT_EXECUTED"),
    a09: z.literal("NOT_PART_OF_CONDITION"),
    feedback: z.literal("NOT_AUTHORIZED"),
    contract_validated: z.literal(true),
  })
  .strict();

const envelope = z.object({
  presentation_version: z.literal("s51-experiment-presentation-v1"),
  presentation_sha256: sha,
  condition: s51ConditionSchema,
  condition_method: z.literal("RULE_BASELINE"),
  corpus_sha256: sha,
  plan_sha256: sha,
});

const itemSchema = z
  .object({
    query_identity: sha,
    rank: count,
    candidate_id: text,
    document_id: text,
    document_version: text,
    category: s51CategorySchema,
    source_id: text,
    display_state: displayState,
    display_reason: displayReason,
    title: text.nullable(),
    stages: z
      .object({
        A05: z
          .object({
            status: stageStatus,
            decision: text.optional(),
            label: text.nullable().optional(),
            reason_code: text.optional(),
          })
          .strict(),
        A06: z
          .object({
            status: stageStatus,
            mentions: count.optional(),
            events: count.optional(),
          })
          .strict(),
        A08: z
          .object({ status: stageStatus, summary_spans: count.optional() })
          .strict(),
      })
      .strict(),
  })
  .strict()
  .superRefine((item, ctx) => {
    const redacted = item.display_state === "REDACTED";
    const derived =
      item.title !== null ||
      Object.values(item.stages).some((stage) => Object.keys(stage).length > 1);
    if ((redacted && derived) || redacted !== (item.display_reason !== null))
      ctx.addIssue({
        code: "custom",
        message: "Item redigido não pode conter resultado derivado.",
      });
  });
export type S51Item = z.infer<typeof itemSchema>;

const statusCounts = z.partialRecord(stageStatus, count);
export const s51OverviewSchema = envelope
  .extend({
    query_identity: z.null(),
    corpus: z
      .object({
        corpus_sha256: sha,
        schema: z.literal("s51-prospective-corpus-v2"),
        selection_policy: text,
        frozen_at: text,
        documents: count,
        categories: z.partialRecord(s51CategorySchema, count),
      })
      .strict(),
    execution: z
      .object({
        results_schema: z.literal("s51-protocol-a-deterministic-results-v1"),
        observed_at_utc: text,
        results_sha256: sha,
        producer_sha256: sha,
        provenance: z.literal("DETERMINISTIC_RULE_BASELINE"),
        methods: z.record(z.enum(s51StageNames), z.tuple([text, text])),
        retry: count,
        fallback: z.boolean(),
        external_destinations: count,
      })
      .strict(),
    summary: z
      .object({
        documents: count,
        stage_denominators: z
          .object({ A05: statusCounts, A06: statusCounts, A08: statusCounts })
          .strict(),
        classification_labels: z.record(text, count),
        mentions: count,
        candidate_events: count,
        summary_evidence_spans: count,
        retry: count,
        fallback: z.boolean(),
        scientific_evaluation: z.literal("NOT_PERFORMED"),
        metrics: z.null(),
      })
      .strict(),
    availability: z
      .object({ documents: count, displayable: count, redacted: count })
      .strict(),
    validity: validitySchema,
    items: z.array(itemSchema),
    limitations: z.array(text),
  })
  .strict()
  .superRefine((value, ctx) => {
    const total = value.items.length;
    const displayable = value.items.filter(
      (item) => item.display_state === "DISPLAYABLE",
    ).length;
    const categories = Object.values(value.corpus.categories).reduce(
      (sum, n) => sum + (n ?? 0),
      0,
    );
    if (
      value.corpus.corpus_sha256 !== value.corpus_sha256 ||
      value.corpus.documents !== total ||
      value.summary.documents !== total ||
      value.availability.documents !== total ||
      value.availability.displayable !== displayable ||
      value.availability.redacted !== total - displayable ||
      categories !== total ||
      new Set(value.items.map((item) => item.query_identity)).size !== total
    )
      ctx.addIssue({ code: "custom", message: "Contagem S51 inconsistente." });
  });
export type S51Overview = z.infer<typeof s51OverviewSchema>;

const spanSchema = z
  .object({ field: fieldSchema, start: count, end: count })
  .strict()
  .refine((value) => value.end > value.start);
const evidenceSchema = z
  .object({
    evidence_id: sha,
    stage: z.enum(s51StageNames),
    kind: z.enum([
      "classification_span",
      "mention",
      "event_candidate",
      "summary_span",
    ]),
    ordinal: count,
    span: spanSchema,
    text: text.nullable(),
    mention_id: text.optional(),
    category: text.optional(),
    normalized: text.nullable().optional(),
    rule_id: text.optional(),
    event_id: text.optional(),
    event_type: text.optional(),
    state: text.optional(),
    negation: text.optional(),
    uncertainty: text.optional(),
    mention_ids: z.array(text).optional(),
  })
  .strict();
export type S51Evidence = z.infer<typeof evidenceSchema>;

const a05Result = z
  .object({
    decision: text,
    label: text.nullable(),
    reason_code: text,
    classifier_id: text,
    classifier_version: text,
    configuration_version: text,
    task_version: text,
    label_guide_version: text,
    result_id: sha,
    result_sha256: sha,
    evidence_ids: z.array(sha),
  })
  .strict();
const mentionSchema = z
  .object({
    mention_id: text,
    category: text,
    normalized: text.nullable(),
    rule_id: text,
    evidence_id: sha,
  })
  .strict();
const eventSchema = z
  .object({
    event_id: text,
    event_type: text,
    state: text,
    negation: text,
    uncertainty: text,
    mention_ids: z.array(text),
    rule_id: text,
    evidence_id: sha,
  })
  .strict();
const a06Result = z
  .object({
    state: text,
    method: text,
    version: text,
    schema_version: text,
    result_sha256: sha,
    classification_sha256: sha,
    mentions: z.array(mentionSchema),
    events: z.array(eventSchema),
  })
  .strict();
const a08Result = z
  .object({
    status: text,
    summary: text,
    method: text,
    version: text,
    schema_version: text,
    result_id: sha,
    result_sha256: sha,
    extraction_sha256: sha,
    lexical_mention_ids: z.array(text),
    candidate_event_ids: z.array(text),
    limitations: z.array(text),
    evidence_ids: z.array(sha),
  })
  .strict();
const stage = <T extends z.ZodTypeAny>(result: T) =>
  z
    .object({
      status: stageStatus,
      reason: text.nullable(),
      result: result.nullable(),
    })
    .strict();

export const s51DocumentSchema = envelope
  .extend({
    query_identity: sha,
    document: z
      .object({
        identity: z
          .object({
            rank: count,
            candidate_id: text,
            document_id: text,
            document_version: text,
            category: s51CategorySchema,
            source_id: text,
            prepared_id: text,
            prepared_sha256: sha,
            content_sha256: sha,
            language: text,
            content_scope: text,
            source_name: text.optional(),
            published_at_raw: text.nullable().optional(),
            collected_at: text.optional(),
          })
          .strict(),
        display: z
          .object({
            state: displayState,
            reason: displayReason,
            purpose: z.literal("S51_PROTOCOL_A_INTERNAL_REVIEW"),
            fields: z.array(fieldSchema),
            valid_until: text,
            may_redistribute: z.literal(false),
            attribution: text.nullable().optional(),
            license_id: text.nullable().optional(),
            terms_reference: text.nullable().optional(),
            rights_checked_at: text.nullable().optional(),
          })
          .strict(),
        content: z.partialRecord(fieldSchema, text).nullable(),
        stages: z
          .object({
            A05: stage(a05Result),
            A06: stage(a06Result),
            A08: stage(a08Result),
          })
          .strict(),
        evidence: z.array(evidenceSchema),
        validity: validitySchema,
        limitations: z.array(text),
      })
      .strict(),
  })
  .strict()
  .superRefine((value, ctx) => {
    const doc = value.document;
    const ids = new Set(doc.evidence.map((item) => item.evidence_id));
    const referenced = [
      ...(doc.stages.A05.result?.evidence_ids ?? []),
      ...(doc.stages.A06.result?.mentions.map((m) => m.evidence_id) ?? []),
      ...(doc.stages.A06.result?.events.map((e) => e.evidence_id) ?? []),
      ...(doc.stages.A08.result?.evidence_ids ?? []),
    ];
    const redacted = doc.display.state === "REDACTED";
    if (
      ids.size !== doc.evidence.length ||
      referenced.some((id) => !ids.has(id)) ||
      (redacted &&
        (doc.content !== null ||
          doc.evidence.length > 0 ||
          s51StageNames.some((name) => doc.stages[name].result !== null))) ||
      (!redacted && doc.content === null)
    )
      ctx.addIssue({
        code: "custom",
        message: "Detalhe S51 incompatível com direitos ou vínculos.",
      });
  });
export type S51Document = z.infer<typeof s51DocumentSchema>;

/** Recorte por pontos de código Unicode, como os offsets semiabertos do S12. */
export function codePointSlice(value: string, start: number, end: number) {
  return Array.from(value).slice(start, end).join("");
}

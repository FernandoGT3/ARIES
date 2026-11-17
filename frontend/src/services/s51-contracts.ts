import { z } from "zod";

/**
 * Contratos S51 do portal de experimentos, discriminados por `condition`:
 * - C0 `s51-experiment-presentation-v1` (inalterado);
 * - C1-v2 `s51-experiment-presentation-v2`, com desfechos e indicadores
 *   operacionais próprios;
 * - comparação `s51-condition-comparison-v1` (C0 × C1-v2).
 * C1-v1 (encerrada no rank 1) e C1-v3 (em desenvolvimento) não são aceitas.
 */
export const s51ConditionSchema = z.enum(["C0", "C1-v2"]);
export type S51Condition = z.infer<typeof s51ConditionSchema>;

const text = z.string();
const count = z.number().int().nonnegative();
const sha = text.regex(/^[0-9a-f]{64}$/);
const fieldSchema = z.enum(["normalized_title", "prepared_text"]);
export type S51Field = z.infer<typeof fieldSchema>;
export const s51StageNames = ["A05", "A06", "A08"] as const;
export type S51StageName = (typeof s51StageNames)[number];
const c0Status = z.enum([
  "SUCCEEDED",
  "ABSTAINED",
  "OPERATIONAL_ERROR",
  "SKIPPED",
]);
const c1Status = z.enum([
  "SUCCEEDED",
  "ABSTAINED",
  "OPERATIONAL_ERROR",
  "SKIPPED",
  "INVALID_RESPONSE",
  "PREFLIGHT_FAILED",
]);
/** Desfecho descritivo por etapa; "VALID" é validade estrutural, não correção. */
export const s51OutcomeSchema = z.enum([
  "VALID",
  "VALID_EMPTY",
  "ABSTAINED",
  "REJECTED",
  "OPERATIONAL_ERROR",
  "BLOCKED_BEFORE_SEND",
  "SKIPPED_NOT_FORWARDED",
  "SKIPPED_UPSTREAM_FAILURE",
  "SKIPPED",
]);
export type S51Outcome = z.infer<typeof s51OutcomeSchema>;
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

const validity = <P extends string>(provenance: P) =>
  z
    .object({
      provenance: z.literal(provenance),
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

const c0Envelope = {
  presentation_version: z.literal("s51-experiment-presentation-v1"),
  presentation_sha256: sha,
  condition: z.literal("C0"),
  condition_method: z.literal("RULE_BASELINE"),
  corpus_sha256: sha,
  plan_sha256: sha,
};
const c1Envelope = {
  presentation_version: z.literal("s51-experiment-presentation-v2"),
  presentation_sha256: sha,
  condition: z.literal("C1-v2"),
  condition_method: z.literal("LLM_GPT_OSS_20B_C1V2"),
  corpus_sha256: sha,
  manifest_sha256: sha,
};

/** Campos sempre exibíveis por etapa (estado operacional, não resultado). */
const operationalKeys = new Set(["status", "outcome", "stage_reason"]);
const c1Extra = { outcome: s51OutcomeSchema, stage_reason: text.nullable() };
const itemStages = <S extends z.ZodTypeAny, E extends z.ZodRawShape>(
  status: S,
  extra: E,
) =>
  z
    .object({
      A05: z
        .object({
          status,
          decision: text.optional(),
          label: text.nullable().optional(),
          reason_code: text.optional(),
          ...extra,
        })
        .strict(),
      A06: z
        .object({
          status,
          mentions: count.optional(),
          events: count.optional(),
          ...extra,
        })
        .strict(),
      A08: z
        .object({ status, summary_spans: count.optional(), ...extra })
        .strict(),
    })
    .strict();

const item = <T extends z.ZodTypeAny>(stages: T) =>
  z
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
      stages,
    })
    .strict()
    .superRefine((parsed, ctx) => {
      const value = parsed as unknown as {
        display_state: string;
        display_reason: string | null;
        title: string | null;
        stages: Record<string, Record<string, unknown>>;
      };
      const redacted = value.display_state === "REDACTED";
      const stagesValue = value.stages;
      const derived =
        value.title !== null ||
        Object.values(stagesValue).some(
          (stage) =>
            Object.keys(stage).some((key) => !operationalKeys.has(key)) ||
            stage.outcome === "VALID_EMPTY",
        );
      if ((redacted && derived) || redacted !== (value.display_reason !== null))
        ctx.addIssue({
          code: "custom",
          message: "Item redigido não pode conter resultado derivado.",
        });
    });
const c0Item = item(itemStages(c0Status, {}));
const c1Item = item(itemStages(c1Status, c1Extra));
export type S51C0Item = z.infer<typeof c0Item>;
export type S51C1Item = z.infer<typeof c1Item>;
export type S51Item = S51C0Item | S51C1Item;

const corpusSchema = z
  .object({
    corpus_sha256: sha,
    schema: z.literal("s51-prospective-corpus-v2"),
    selection_policy: text,
    frozen_at: text,
    documents: count,
    categories: z.partialRecord(s51CategorySchema, count),
  })
  .strict();
const availability = z
  .object({ documents: count, displayable: count, redacted: count })
  .strict();
const methods = z.partialRecord(z.enum(s51StageNames), z.tuple([text, text]));

interface Countable {
  corpus_sha256: string;
  corpus: { corpus_sha256: string; documents: number; categories: object };
  summary: { documents: number };
  availability: { documents: number; displayable: number; redacted: number };
  items: { query_identity: string; display_state: string }[];
}
function consistentCounts(value: Countable, ctx: z.RefinementCtx) {
  const total = value.items.length;
  const displayable = value.items.filter(
    (entry) => entry.display_state === "DISPLAYABLE",
  ).length;
  const categories = Object.values(value.corpus.categories).reduce(
    (sum: number, n) => sum + (typeof n === "number" ? n : 0),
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
    new Set(value.items.map((entry) => entry.query_identity)).size !== total
  )
    ctx.addIssue({ code: "custom", message: "Contagem S51 inconsistente." });
}

const c0Counts = z.partialRecord(c0Status, count);
export const s51OverviewSchema = z
  .object({
    ...c0Envelope,
    query_identity: z.null(),
    corpus: corpusSchema,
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
          .object({ A05: c0Counts, A06: c0Counts, A08: c0Counts })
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
    availability,
    validity: validity("DETERMINISTIC_RULE_BASELINE"),
    items: z.array(c0Item),
    limitations: z.array(text),
  })
  .strict()
  .superRefine(consistentCounts);
export type S51Overview = z.infer<typeof s51OverviewSchema>;

const c1Counts = z.partialRecord(c1Status, count);
const outcomeCounts = z.partialRecord(s51OutcomeSchema, count);
export const s51C1v2OverviewSchema = z
  .object({
    ...c1Envelope,
    query_identity: z.null(),
    corpus: corpusSchema,
    execution: z
      .object({
        batch_status: z.literal("COMPLETE"),
        provenance: z.literal("GCP_PRIVATE_LLM_SEALED"),
        model: z.literal("gpt-oss-20b"),
        model_identity_sha256: sha,
        producer_sha256: sha,
        execution_environment: text,
        documents_per_session: count,
        sessions: count,
        sessions_terminated: count,
        first_observed_at_utc: text,
        last_observed_at_utc: text,
        methods,
        retry: z.literal(0),
        fallback: z.literal(false),
        external_destinations: count,
      })
      .strict(),
    summary: z
      .object({
        documents: count,
        stage_denominators: z
          .object({ A05: c1Counts, A06: c1Counts, A08: c1Counts })
          .strict(),
        outcomes: z
          .object({
            A05: outcomeCounts,
            A06: outcomeCounts,
            A08: outcomeCounts,
          })
          .strict(),
        classification_labels: z.record(text, count),
        mentions: count,
        candidate_events: count,
        summary_evidence_spans: count,
        attempts: z
          .object({
            total: count,
            accepted: count,
            rejected: count,
            operational_error: count,
          })
          .strict(),
        tokens: z
          .object({
            prompt_sent: count,
            prompt_accepted: count,
            prompt_rejected: count,
            completion_recorded: count,
            total_recorded: count,
            output_usage_complete: z.boolean(),
          })
          .strict(),
        inference_seconds: z.number().nonnegative(),
        retry: z.literal(0),
        fallback: z.literal(false),
        scientific_evaluation: z.literal("NOT_PERFORMED"),
        metrics: z.null(),
      })
      .strict(),
    availability,
    validity: validity("GCP_PRIVATE_LLM_SEALED"),
    items: z.array(c1Item),
    limitations: z.array(text),
  })
  .strict()
  .superRefine((value, ctx) => {
    consistentCounts(value, ctx);
    const attempts = value.summary.attempts;
    if (
      attempts.accepted + attempts.rejected + attempts.operational_error !==
        attempts.total ||
      value.execution.sessions_terminated > value.execution.sessions
    )
      ctx.addIssue({ code: "custom", message: "Tentativas inconsistentes." });
  });
export type S51C1v2Overview = z.infer<typeof s51C1v2OverviewSchema>;
export type S51AnyOverview = S51Overview | S51C1v2Overview;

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
const operationsSchema = z
  .object({
    attempted: z.boolean(),
    attempt_status: text.nullable(),
    model_response: z.boolean(),
    prompt_tokens: count.nullable(),
    completion_tokens: count.nullable(),
    total_tokens: count.nullable(),
    usage_recorded: z.boolean(),
    inference_seconds: z.number().nonnegative().nullable(),
  })
  .strict();
export type S51Operations = z.infer<typeof operationsSchema>;
const stage = <T extends z.ZodTypeAny, S extends z.ZodTypeAny>(
  result: T,
  status: S,
) =>
  z
    .object({ status, reason: text.nullable(), result: result.nullable() })
    .strict();
const c1Stage = <T extends z.ZodTypeAny>(result: T) =>
  z
    .object({
      status: c1Status,
      reason: text.nullable(),
      result: result.nullable(),
      outcome: s51OutcomeSchema,
      operations: operationsSchema,
    })
    .strict();

const identitySchema = z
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
    // D3-F1: URL gravada no corpus, só em detalhe exibível; validada de novo na UI.
    original_url: text.optional(),
  })
  .strict();
const displaySchema = z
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
  .strict();

interface Linkable {
  document: {
    identity: { original_url?: string };
    display: { state: string };
    content: unknown;
    evidence: { evidence_id: string }[];
    stages: Record<
      S51StageName,
      {
        result: {
          evidence_ids?: string[];
          mentions?: { evidence_id: string }[];
          events?: { evidence_id: string }[];
        } | null;
        outcome?: string;
      }
    >;
  };
}
function consistentLinks(value: Linkable, ctx: z.RefinementCtx) {
  const doc = value.document;
  const ids = new Set(doc.evidence.map((entry) => entry.evidence_id));
  const referenced = s51StageNames.flatMap((name) => {
    const result = doc.stages[name].result;
    return [
      ...(result?.evidence_ids ?? []),
      ...(result?.mentions?.map((m) => m.evidence_id) ?? []),
      ...(result?.events?.map((e) => e.evidence_id) ?? []),
    ];
  });
  const redacted = doc.display.state === "REDACTED";
  if (
    ids.size !== doc.evidence.length ||
    referenced.some((id) => !ids.has(id)) ||
    (redacted &&
      (doc.content !== null ||
        doc.identity.original_url !== undefined ||
        doc.evidence.length > 0 ||
        s51StageNames.some(
          (name) =>
            doc.stages[name].result !== null ||
            doc.stages[name].outcome === "VALID_EMPTY",
        ))) ||
    (!redacted && doc.content === null)
  )
    ctx.addIssue({
      code: "custom",
      message: "Detalhe S51 incompatível com direitos ou vínculos.",
    });
}

const documentBody = <S extends z.ZodTypeAny, V extends z.ZodTypeAny>(
  stages: S,
  validitySchema: V,
) =>
  z
    .object({
      identity: identitySchema,
      display: displaySchema,
      content: z.partialRecord(fieldSchema, text).nullable(),
      stages,
      evidence: z.array(evidenceSchema),
      validity: validitySchema,
      limitations: z.array(text),
    })
    .strict();

export const s51DocumentSchema = z
  .object({
    ...c0Envelope,
    query_identity: sha,
    document: documentBody(
      z
        .object({
          A05: stage(a05Result, c0Status),
          A06: stage(a06Result, c0Status),
          A08: stage(a08Result, c0Status),
        })
        .strict(),
      validity("DETERMINISTIC_RULE_BASELINE"),
    ),
  })
  .strict()
  .superRefine(consistentLinks);
export type S51Document = z.infer<typeof s51DocumentSchema>;

export const s51C1v2DocumentSchema = z
  .object({
    ...c1Envelope,
    query_identity: sha,
    document: documentBody(
      z
        .object({
          A05: c1Stage(a05Result),
          A06: c1Stage(a06Result),
          A08: c1Stage(a08Result),
        })
        .strict(),
      validity("GCP_PRIVATE_LLM_SEALED"),
    ),
  })
  .strict()
  .superRefine(consistentLinks);
export type S51C1v2Document = z.infer<typeof s51C1v2DocumentSchema>;
export type S51AnyDocument = S51Document | S51C1v2Document;

// ---------------------------------------------------------------------------
// C1-v3 r1 encerrada (`s51-c1v3-presentation-v1`): não é execução sobre os 23
// documentos; populações P13/P10/P7, quatro variantes e A08-iso, sem seleção.

export const s51C1v3Variants = ["P", "P+V2", "P+V1", "P+V1+V2"] as const;
export type S51C1v3Variant = (typeof s51C1v3Variants)[number];
export const s51C1v3Conditions = [
  "P·r1:P",
  "P·r1:P+V2",
  "P·r1:P+V1",
  "P·r1:P+V1+V2",
  "A08-iso",
  "A08-iso+V2",
] as const;
export type S51C1v3Condition = (typeof s51C1v3Conditions)[number];
export const s51QvConditions = ["C0", "C1-v2", ...s51C1v3Conditions] as const;
export type S51QvCondition = (typeof s51QvConditions)[number];
const populationSchema = z.enum(["P13", "P10", "P7"]);
const c1v3Envelope = {
  presentation_version: z.literal("s51-c1v3-presentation-v1"),
  presentation_sha256: sha,
  condition: z.literal("C1-v3"),
  condition_method: z.literal("LLM_GPT_OSS_20B_C1V3_R1"),
  corpus_sha256: sha,
  closure_sha256: sha,
};
const structuralShape = {
  a06_status: text.optional(),
  a06_reason: text.nullable().optional(),
  a08_status: text,
  a08_reason: text.nullable(),
  upstream_kind: text.nullable().optional(),
  summary_status: text.nullable().optional(),
  summary_spans: count.nullable().optional(),
  v2_typographic_matches: count.nullable().optional(),
};
const contentKeys = [
  "upstream_kind",
  "summary_status",
  "summary_spans",
  "v2_typographic_matches",
] as const;
const qvDocument = z
  .object({
    a06_class: text.nullable(),
    mentions: count.nullable(),
    verdicts: z.record(text, count),
    event_verdicts: z.record(text, count),
    central_items: count.nullable(),
    central_items_recovered: count,
    contractual_coverage: z.number().min(0).max(1).nullable(),
    a08: z
      .object({
        usable: z.boolean().nullable(),
        unsupported_claims: count.nullable(),
        scores: z.record(text, count),
        essential_literal_coverage: count.nullable(),
        essential_units: count.nullable(),
      })
      .strict()
      .nullable(),
  })
  .strict();
export type S51QvDocument = z.infer<typeof qvDocument>;
const outcomeOnly = z
  .object({ A06: s51OutcomeSchema, A08: s51OutcomeSchema })
  .strict();
const c1v3Item = z
  .object({
    query_identity: sha,
    rank: count,
    candidate_id: text,
    category: s51CategorySchema,
    populations: z.array(populationSchema),
    display_state: displayState,
    display_reason: displayReason,
    title: text.nullable(),
    conditions: z.partialRecord(
      z.enum(s51C1v3Conditions),
      z.object(structuralShape).strict(),
    ),
    c1v2: outcomeOnly,
    qv2: z.partialRecord(z.enum(s51QvConditions), qvDocument),
    content_verified: count,
    conditions_total: count,
  })
  .strict()
  .superRefine((item, ctx) => {
    const redacted = item.display_state === "REDACTED";
    const leaks =
      item.title !== null ||
      Object.keys(item.qv2).length > 0 ||
      Object.values(item.conditions).some((c) =>
        contentKeys.some((key) => c !== undefined && key in c),
      ) ||
      item.c1v2.A06 === "VALID_EMPTY";
    if (
      (redacted && leaks) ||
      redacted !== (item.display_reason !== null) ||
      !item.populations.includes("P13") ||
      Object.keys(item.conditions).length !== item.conditions_total ||
      item.content_verified > item.conditions_total
    )
      ctx.addIssue({ code: "custom", message: "Item C1-v3 inconsistente." });
  });
export type S51C1v3Item = z.infer<typeof c1v3Item>;
const criteriaSchema = z
  .object({
    C1: z.boolean(),
    C2: z.boolean(),
    C3: z.boolean(),
    eligible: z.boolean(),
    evaluable: z.boolean(),
    gates_h0: z.boolean(),
    informative_documents: count.optional(),
    usable_summaries: count.optional(),
    n_mentions: count.optional(),
    unsupported_claims: count.optional(),
  })
  .strict();
export type S51C1v3Criteria = z.infer<typeof criteriaSchema>;
export const s51C1v3OverviewSchema = z
  .object({
    ...c1v3Envelope,
    query_identity: z.null(),
    conclusion: z
      .object({
        outcome: z.literal("NONE_ELIGIBLE_AND_SATISFACTORY"),
        selected: z.null(),
        selection_order: z.array(z.enum(s51C1v3Variants)),
        a08_iso_no_paired_worsening: z.boolean(),
        r2_status: text,
        unused_calls: count,
        unused_slots: count,
        scientific_evaluation: z.literal("NOT_PERFORMED"),
        evaluation_classification: z.literal(
          "EXPLORATORY_AUTOMATED_JUDGE_NOT_GOLD",
        ),
      })
      .strict(),
    criteria: z.record(z.enum(s51C1v3Variants), criteriaSchema),
    reference: z
      .object({ informative_documents: count, usable_summaries: count })
      .strict()
      .nullable(),
    design: z
      .object({
        populations: z
          .object({
            P13: z.array(count),
            P10: z.array(count),
            P7: z.array(count),
          })
          .strict(),
        variants: z.array(z.enum(s51C1v3Variants)),
        a06_calls: count,
        a08_pairs: count,
        a08_iso_calls: count,
        model: text,
        prompts: z.array(text),
        producer_sha256: sha,
        calls: count,
        reserved_tokens: count,
        session_slots: count,
      })
      .strict(),
    evaluator: z
      .object({
        classification: z.literal("EXPLORATORY_AUTOMATED_JUDGE_NOT_GOLD"),
        model: text,
        surface: text,
        batches: z.record(text, count),
      })
      .strict(),
    incidents: z.array(
      z.object({ reason: text.nullable(), scope: text.nullable() }).strict(),
    ),
    verification: z
      .object({
        closure: z.literal(true),
        qv2_reveal: z.literal(true),
        software: z.boolean(),
        reconstruction_reason: text.nullable(),
        content_verified: count,
        content_total: count,
      })
      .strict(),
    availability: z
      .object({ documents: count, displayable: count, redacted: count })
      .strict(),
    items: z.array(c1v3Item),
    limitations: z.array(text),
  })
  .strict()
  .superRefine((value, ctx) => {
    const total = value.items.length;
    const redacted = value.items.filter(
      (item) => item.display_state === "REDACTED",
    ).length;
    if (
      value.availability.documents !== total ||
      value.availability.redacted !== redacted ||
      value.availability.displayable !== total - redacted ||
      value.design.populations.P13.length !== total ||
      new Set(value.items.map((item) => item.query_identity)).size !== total ||
      value.verification.content_verified > value.verification.content_total ||
      // Contagens oficiais só sem redação: nada se deduz por subtração.
      (redacted > 0 &&
        (value.reference !== null ||
          Object.values(value.criteria).some(
            (c) => c?.n_mentions !== undefined,
          )))
    )
      ctx.addIssue({
        code: "custom",
        message: "Panorama C1-v3 inconsistente.",
      });
  });
export type S51C1v3Overview = z.infer<typeof s51C1v3OverviewSchema>;

const c1v3ConditionDetail = z
  .object({
    ...structuralShape,
    content_verified: z.boolean(),
    A06: a06Result.nullable(),
    A08: a08Result.nullable(),
    evidence: z.array(evidenceSchema),
    qv2: qvDocument.nullable(),
  })
  .strict();
export type S51C1v3ConditionDetail = z.infer<typeof c1v3ConditionDetail>;
export const s51C1v3DocumentSchema = z
  .object({
    ...c1v3Envelope,
    query_identity: sha,
    document: z
      .object({
        identity: identitySchema.extend({
          populations: z.array(populationSchema),
        }),
        display: displaySchema,
        content: z.partialRecord(fieldSchema, text).nullable(),
        conditions: z.partialRecord(
          z.enum(s51C1v3Conditions),
          c1v3ConditionDetail,
        ),
        c1v2: outcomeOnly
          .extend({ qv2: z.partialRecord(z.enum(["C0", "C1-v2"]), qvDocument) })
          .strict(),
        verification: z
          .object({
            software: z.boolean(),
            reconstruction_reason: text.nullable(),
          })
          .strict(),
        limitations: z.array(text),
      })
      .strict(),
  })
  .strict()
  .superRefine((value, ctx) => {
    const doc = value.document;
    const redacted = doc.display.state === "REDACTED";
    for (const condition of Object.values(doc.conditions)) {
      if (!condition) continue;
      const ids = new Set(condition.evidence.map((e) => e.evidence_id));
      const referenced = [
        ...(condition.A06?.mentions.map((m) => m.evidence_id) ?? []),
        ...(condition.A06?.events.map((e) => e.evidence_id) ?? []),
        ...(condition.A08?.evidence_ids ?? []),
      ];
      const content = condition.A06 !== null || condition.A08 !== null;
      if (
        ids.size !== condition.evidence.length ||
        referenced.some((id) => !ids.has(id)) ||
        (content && !condition.content_verified) ||
        (redacted &&
          (content ||
            condition.evidence.length > 0 ||
            condition.qv2 !== null ||
            condition.content_verified))
      )
        ctx.addIssue({
          code: "custom",
          message: "Detalhe C1-v3 incompatível com verificação ou direitos.",
        });
    }
    if (
      (redacted &&
        (doc.content !== null ||
          doc.identity.original_url !== undefined ||
          Object.keys(doc.c1v2.qv2).length > 0)) ||
      (!redacted && doc.content === null)
    )
      ctx.addIssue({
        code: "custom",
        message: "Direitos C1-v3 inconsistentes.",
      });
  });
export type S51C1v3Document = z.infer<typeof s51C1v3DocumentSchema>;

// ---------------------------------------------------------------------------
// Comparação descritiva C0 × C1-v2

export const s51A05LabelSchema = z.enum([
  "relevant",
  "irrelevant",
  "abstained",
  "error",
]);
export type S51A05Label = z.infer<typeof s51A05LabelSchema>;
const labelCounts = z.record(s51A05LabelSchema, count);
const agreementSchema = z.enum([
  "AGREE",
  "DISAGREE",
  "C1_NO_OBSERVATION",
  "C0_ABSTAINED",
]);
export type S51Agreement = z.infer<typeof agreementSchema>;
const pairRow = z
  .object({
    rank: count,
    candidate_id: text,
    category: s51CategorySchema,
    display_state: displayState,
    display_reason: displayReason,
    title: text.nullable(),
    query_identities: z.object({ C0: sha, "C1-v2": sha }).strict(),
    A05: z
      .object({
        C0: s51A05LabelSchema,
        "C1-v2": s51A05LabelSchema,
        agreement: agreementSchema,
        evidence_overlap: z.boolean().nullable(),
      })
      .strict()
      .optional(),
    A06: z
      .object({
        C0: s51OutcomeSchema,
        "C1-v2": s51OutcomeSchema,
        shared_terms: count.nullable(),
      })
      .strict()
      .optional(),
    A08: z
      .object({
        C0: s51OutcomeSchema,
        "C1-v2": s51OutcomeSchema,
        shared_spans: count.nullable(),
      })
      .strict()
      .optional(),
  })
  .strict()
  .superRefine((row, ctx) => {
    const derived = [row.A05, row.A06, row.A08, row.title].filter(
      (value) => value !== undefined && value !== null,
    ).length;
    if (
      (row.display_state === "REDACTED" && derived > 0) ||
      (row.display_state === "DISPLAYABLE" &&
        (!row.A05 || !row.A06 || !row.A08))
    )
      ctx.addIssue({
        code: "custom",
        message: "Par incompatível com direitos.",
      });
  });
export type S51PairRow = z.infer<typeof pairRow>;

export const s51ComparisonSchema = z
  .object({
    presentation_version: z.literal("s51-condition-comparison-v1"),
    presentation_sha256: sha,
    baseline: z.literal("C0"),
    condition: z.literal("C1-v2"),
    query_identity: z.null(),
    corpus_sha256: sha,
    baseline_plan_sha256: sha,
    condition_manifest_sha256: sha,
    pairing: z
      .object({
        documents: count,
        compared: count,
        redacted: count,
        keys: z.array(text),
        exact: z.literal(true),
      })
      .strict(),
    a05: z
      .object({
        labels: z.array(s51A05LabelSchema),
        crosstab: z.record(s51A05LabelSchema, labelCounts),
        decided_pairs: count,
        decided_agreements: count,
        cohen_kappa: z.number().min(-1).max(1).nullable(),
        exact_agreements: count,
        by_stratum: z.array(
          z
            .object({
              category: s51CategorySchema,
              documents: count,
              C0: labelCounts,
              "C1-v2": labelCounts,
              decided_pairs: count,
              decided_agreements: count,
            })
            .strict(),
        ),
      })
      .strict(),
    a06: z.record(text, count),
    a08: z.record(text, count),
    scientific_evaluation: z.literal("NOT_PERFORMED"),
    metrics: z.null(),
    rows: z.array(pairRow),
    limitations: z.array(text),
  })
  .strict()
  .superRefine((value, ctx) => {
    const total = Object.values(value.a05.crosstab).reduce(
      (sum, row) => sum + Object.values(row).reduce((a, b) => a + b, 0),
      0,
    );
    if (
      value.rows.length !== value.pairing.documents ||
      value.pairing.compared + value.pairing.redacted !==
        value.pairing.documents ||
      value.rows.filter((row) => row.display_state === "REDACTED").length !==
        value.pairing.redacted ||
      // Agregados só sobre pares exibíveis: nada se deduz por subtração.
      total !== value.pairing.compared ||
      value.a05.by_stratum.reduce((sum, item) => sum + item.documents, 0) !==
        value.pairing.compared ||
      value.a05.decided_agreements > value.a05.decided_pairs ||
      new Set(value.rows.map((row) => row.candidate_id)).size !==
        value.rows.length
    )
      ctx.addIssue({ code: "custom", message: "Comparação inconsistente." });
  });
export type S51Comparison = z.infer<typeof s51ComparisonSchema>;

/** Recorte por pontos de código Unicode, como os offsets semiabertos do S12. */
export function codePointSlice(value: string, start: number, end: number) {
  return Array.from(value).slice(start, end).join("");
}

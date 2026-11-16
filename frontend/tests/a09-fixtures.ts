import type {
  A09Document,
  A09Item,
  A09Overview,
  A09Queue,
} from "../src/services/a09-contracts";
import { s51Ids } from "./s51-fixtures";

/** Fixtures autorais da fila A09-P3: nenhum resultado real do E23. */
const hex = (n: number) => n.toString(16).padStart(64, "0");
export const a09Ids = {
  abstained: hex(1),
  scored: hex(2),
  irrelevant: hex(3),
  empty: hex(4),
  rejected: hex(5),
  generative: hex(6),
};
const envelope = {
  presentation_version: "a09-consultative-queue-presentation-v1",
  manifest_sha256: "d".repeat(64),
  corpus_sha256: "c".repeat(64),
} as const;
const limitations = [
  "Encaminhamento de revisão não é risco epidemiológico, confirmação de surto nem alerta.",
];
const policies = {
  a09: {
    method: "a09-consultative-routing",
    version: "a09-p1-v1",
    schema: "a09-consultative-assessment-v1",
  },
  s34: { method: "conservative-review", version: "amr-evidence-v1" },
};

export function a09Overview(): A09Overview {
  const summary = (
    review: number,
    technical: number,
    none: number,
    scored: number,
  ) => ({
    assessments: 23,
    areas: { REVIEW: review, TECHNICAL: technical, NOT_INDICATED: none },
    routing: {},
    s34_scored: scored,
    s34_scores: (scored ? { "1": scored } : {}) as Record<string, number>,
    displayable: 23,
    review_recorded: 0,
  });
  return {
    ...envelope,
    condition: null,
    query_identity: null,
    documents: 23,
    assessments: 46,
    s34_assessments: 11,
    areas: { REVIEW: 23, TECHNICAL: 7, NOT_INDICATED: 16 },
    conditions: { C0: summary(16, 0, 7, 11), "C1-v2": summary(7, 7, 9, 0) },
    validity: {
      derived: true,
      part_of_condition: false,
      scientific_evaluation: "NOT_PERFORMED",
      gold_reference: false,
      alert_authorized: false,
      derivation: { method: "a09-p2-derivation", version: "a09-p2-v1" },
      policies,
    },
    limitations,
  };
}

function item(
  condition: A09Item["condition"],
  values: Partial<A09Item> & Pick<A09Item, "record_id" | "rank">,
): A09Item {
  return {
    condition,
    candidate_id: `authored-candidate-${values.rank}`,
    document_id: `authored-document-${values.rank}`,
    document_version: "1",
    area: "REVIEW",
    routing: "ABSTAINED",
    score: null,
    reason_code: "CLASSIFICATION_ABSTAINED",
    reason_stage: "A05",
    reason_text: "O A05 absteve-se de classificar.",
    review_indication: "REQUIRED",
    review_performed: "NOT_OBSERVED",
    support_status: "NOT_APPLICABLE",
    display_state: "DISPLAYABLE",
    display_reason: null,
    s51_query_identity: s51Ids.abstained,
    ...values,
  };
}

export function a09Queue(condition: A09Item["condition"] = "C0"): A09Queue {
  const items =
    condition === "C0"
      ? [
          item("C0", { record_id: a09Ids.abstained, rank: 1 }),
          item("C0", {
            record_id: a09Ids.scored,
            rank: 2,
            routing: "S34_COMPATIBLE",
            score: 1,
            reason_code: "S34_REVIEW_PRIORITY_PRESERVED",
            reason_stage: null,
            reason_text:
              "Prioridade ordinal S34 preservada; não foi recalculada.",
            support_status: "PARTIALLY_AVAILABLE",
            s51_query_identity: s51Ids.relevant,
          }),
          item("C0", {
            record_id: a09Ids.irrelevant,
            rank: 3,
            area: "NOT_INDICATED",
            routing: "NOT_RELEVANT",
            reason_code: "CLASSIFIED_IRRELEVANT",
            review_indication: "NOT_INDICATED",
            display_state: "REDACTED",
            display_reason: "RIGHTS_REVOKED",
            s51_query_identity: s51Ids.redacted,
          }),
        ]
      : [
          item("C1-v2", {
            record_id: a09Ids.empty,
            rank: 1,
            routing: "INCOMPLETE",
            reason_code: "GENERATIVE_EXTRACTION_EMPTY",
            reason_stage: "A06",
          }),
          item("C1-v2", {
            record_id: a09Ids.rejected,
            rank: 2,
            area: "TECHNICAL",
            routing: "PROCESSING_ERROR",
            reason_code: "CONTRACT_REJECTED",
            reason_stage: "A06",
            review_indication: "NOT_DETERMINED",
          }),
          item("C1-v2", {
            record_id: a09Ids.generative,
            rank: 3,
            routing: "NEEDS_HUMAN_REVIEW",
            reason_code: "EXTRACTION_POLICY_NOT_VALIDATED",
            reason_stage: "A06",
            support_status: "NOT_AVAILABLE",
          }),
        ];
  const ids = (predicate: (value: A09Item) => boolean) =>
    items.filter(predicate).map((value) => value.record_id);
  const groups = Object.fromEntries(
    (["REVIEW", "TECHNICAL", "NOT_INDICATED"] as const).map((area) => [
      area,
      {
        s34: ids((v) => v.area === area && v.score !== null),
        unscored: ids((v) => v.area === area && v.score === null),
      },
    ]),
  ) as A09Queue["groups"];
  return {
    ...envelope,
    condition,
    query_identity: null,
    order: {
      s34: "SCORE_DESC_THEN_PREPARED_ID",
      unscored: "E23_RANK",
      items: "E23_RANK",
    },
    items,
    groups,
    limitations,
  };
}

export function a09Document(): A09Document {
  const scored = a09Queue("C0").items[1]!;
  return {
    ...envelope,
    condition: "C0",
    query_identity: scored.record_id,
    item: scored,
    record: {
      modality: "RULE_BASELINE",
      derived_display_state: "DISPLAYABLE",
      s34_derivation: "DERIVED",
    },
    assessment: {
      assessment_id: "e".repeat(64),
      assessment_sha256: "f".repeat(64),
      method: "a09-consultative-routing",
      version: "a09-p1-v1",
      schema_version: "a09-consultative-assessment-v1",
      routing: "S34_COMPATIBLE",
      score: 1,
      score_method: "conservative-review",
      score_version: "amr-evidence-v1",
      s34_assessment_sha256: "a".repeat(64),
      reason: {
        code: "S34_REVIEW_PRIORITY_PRESERVED",
        stage: null,
        description:
          "Prioridade ordinal S34 preservada de uma avaliação canônica; a pontuação não foi recalculada.",
        criteria: [
          { code: "A05_LABEL", value: "relevant" },
          { code: "S34_REVIEW_PRIORITY", value: "1" },
        ],
      },
      limitations: [
        {
          code: "CONSULTATIVE_NOT_HEALTH_RISK",
          description:
            "Encaminhamento consultivo de revisão; não estima risco epidemiológico nem confirma surtos.",
        },
      ],
      support: {
        status: "PARTIALLY_AVAILABLE",
        references: [
          {
            kind: "mention",
            target_id: hex(100),
            category: "resistance",
            status: "AVAILABLE",
            evidence_id: "b".repeat(64),
          },
          {
            kind: "mention",
            target_id: hex(101),
            category: "resistance",
            status: "NOT_AVAILABLE",
            evidence_id: null,
          },
        ],
        events: [],
      },
      review: { indication: "REQUIRED", performed: "NOT_OBSERVED" },
      upstream: [
        {
          stage: "A05",
          outcome: "VALID",
          reason_code: null,
          method: "rule-baseline",
          version: "rule-baseline-v1",
          result_sha256: "7".repeat(64),
        },
      ],
      alert_authorized: false,
    },
    limitations,
  };
}

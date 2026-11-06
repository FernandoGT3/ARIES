import type {
  S50Document,
  S50Overview,
  S50Source,
} from "../src/services/s50-contracts";

export const queryIdentity = "1".repeat(64);
export function s50Overview(
  source: S50Source = "PROSPECTIVE_BATCH",
  redacted = false,
): S50Overview {
  return {
    presentation_version: "s50-a-presentation-v1",
    presentation_sha256: "6".repeat(64),
    source_kind: source,
    source_schema:
      source === "FUNCTIONAL_BATCH"
        ? "functional-batch-query-v1"
        : "prospective-batch-query-v1",
    query_identity: null,
    batch: {
      batch_id: "authored-batch",
      plan_sha256: "2".repeat(64),
      provenance: "SIMULATED",
      real_generation_calls: 0,
      scientific_evaluation: "NOT_PERFORMED",
      projection_access: "PRIVATE_INTERNAL_ONLY",
      counts: { COMPLETE: 1 },
      documents: 1,
      redacted_documents: redacted ? 1 : 0,
      alert_authorized: false,
    },
    items: [
      {
        query_identity: queryIdentity,
        document_id: "author-fixture-1",
        document_version: "v1",
        status: "COMPLETE",
        provenance: "SIMULATED",
        content_redacted: redacted,
        classification: {
          status: "SUCCEEDED",
          decision: "classified",
          label: "relevant",
          reason_code: "EVIDENCE_PRESENT",
        },
        a09: {
          score: null,
          requires_human_review: true,
          alert_authorized: false,
        },
      },
    ],
  };
}
export function s50Document(redacted = false): S50Document {
  const result = redacted ? null : {};
  return {
    presentation_version: "s50-a-presentation-v1",
    presentation_sha256: "6".repeat(64),
    source_kind: "PROSPECTIVE_BATCH",
    source_schema: "prospective-batch-query-v1",
    query_identity: queryIdentity,
    batch: { batch_id: "authored-batch", plan_sha256: "2".repeat(64) },
    document: {
      identity: {
        document_id: "author-fixture-1",
        document_version: "v1",
        source_id: "author-fixture-source",
      },
      processing: {
        status: "COMPLETE",
        error: null,
        route: "COMPLETE",
        agents: {
          classification: {
            status: "SUCCEEDED",
            error: null,
            result: redacted
              ? null
              : {
                  decision: "classified",
                  label: "relevant",
                  reason_code: "EVIDENCE_PRESENT",
                },
          },
          extraction: {
            status: "SUCCEEDED",
            error: null,
            result: redacted
              ? null
              : { mentions: [{ text: "not detected" }], events: [] },
          },
          summarization: {
            status: "SUCCEEDED",
            error: null,
            result: redacted
              ? null
              : {
                  summary:
                    "Resistance was not detected in the authored fixture.",
                  limitations: ["Authored fixture only"],
                },
          },
        },
        normalization: redacted ? null : result,
        a09: {
          score: null,
          requires_human_review: true,
          alert_authorized: false,
        },
      },
      evidence: redacted
        ? []
        : [
            {
              evidence_id: "3".repeat(64),
              stage: "extraction",
              kind: "event_candidate",
              text: "Resistance was not detected",
              span: { field: "prepared_text", start: 0, end: 28 },
              negation: "NEGATED",
              uncertainty: "CERTAIN",
            },
          ],
      rag: {
        retrieval_status: "SUCCEEDED",
        retrieval_sha256: "4".repeat(64),
        hits: [
          {
            chunk_id: "chunk-authored-1",
            content_sha256: "5".repeat(64),
            rank: 1,
            score: 0.75,
          },
        ],
        agents: {
          classification: {
            included: [{ id: "7".repeat(64), sha256: "8".repeat(64) }],
            sent: [],
            retrieval_consumed: false,
            contract_validated: true,
          },
        },
      },
      validity: {
        provenance: "SIMULATED",
        real_generation_calls: 0,
        scientific_evaluation: "NOT_PERFORMED",
        content_redacted: redacted,
        alert_authorized: false,
        contract_validated: true,
      },
      limitations: [
        "Consulta somente leitura de resultado persistido.",
        "Validade contratual não constitui validação científica.",
      ],
    },
  };
}

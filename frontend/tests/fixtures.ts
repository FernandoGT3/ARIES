import type {
  DocumentResponse,
  Item,
  Kind,
  Overview,
} from "../src/services/contracts";

// Textos autorais de teste; não derivados dos bundles/corpus.
export function item(overrides: Partial<Item> = {}): Item {
  return {
    query_identity: "selection-fixture-v1",
    selection_key: "selection-fixture-v1",
    document_id: "fixture-001",
    document_version: "test-v1",
    prepared_id: "prepared-fixture",
    source: {
      source_id: "test",
      source_name: "Fonte sintética de teste",
      original_url: "https://example.invalid/test",
      collected_at: "2026-01-01T00:00:00+00:00",
      published_at_raw: null,
      content_scope: "authored_synthetic_fixture",
    },
    description: "Texto autoral sobre vigilância para teste de interface.",
    label: "relevant",
    classification_decision: "classified",
    needs_review: true,
    score: 1,
    stages: {
      preparation: "SUCCEEDED",
      classification: "SUCCEEDED",
      extraction: "SUCCEEDED",
      summarization: "SUCCEEDED",
      prioritization: "SUCCEEDED",
    },
    extraction: "SUPPORTED_EXTRACTION",
    summary: "SUMMARIZED",
    ...overrides,
  };
}
export function overview(
  items = [item()],
  kind: Kind = "PROSPECTIVE_S37",
): Overview {
  return {
    presentation_version: "functional-demo-integration-v1",
    bundle_kind: kind,
    query_identity: null,
    summary: {
      documents: items.length,
      labels: {
        relevant: items.filter((i) => i.label === "relevant").length,
        irrelevant: items.filter((i) => i.label === "irrelevant").length,
        abstained: items.filter(
          (i) => i.classification_decision === "abstained",
        ).length,
      },
      sources: { "Fonte sintética de teste": items.length },
      scores: { "0": 0, "1": items.length, "2": 0 },
      mentions: 1,
      candidate_events: 0,
      evidence_spans: 1,
      review_candidates: 1,
      alert_authorized: false,
    },
    items,
  };
}
export function document(): DocumentResponse {
  const i = item();
  return {
    presentation_version: "functional-demo-integration-v1",
    bundle_kind: "PROSPECTIVE_S37",
    query_identity: i.query_identity,
    analysis: {
      document_id: i.document_id,
      document_version: i.document_version,
      prepared_id: i.prepared_id,
      source: i.source,
      stages: {
        preparation: {
          status: "SUCCEEDED",
          error_code: null,
          result: {
            prepared_id: "prepared-fixture",
            snapshot_sha256: "test-hash",
          },
        },
        classification: {
          status: "SUCCEEDED",
          error_code: null,
          result: {
            classifier_id: "test-only",
            classifier_version: "test-v1",
            decision: "classified",
            label: "relevant",
            reason_code: "TEST_REASON",
            evidence: [{ field: "prepared_text", start: 0, end: 5 }],
            result_sha256: "test-hash",
          },
        },
        extraction: {
          status: "SUCCEEDED",
          error_code: null,
          result: {
            state: "NO_SUPPORTED_EXTRACTION",
            method: "test-only",
            version: "test-v1",
            mentions: [],
            events: [],
          },
        },
        summarization: {
          status: "SUCCEEDED",
          error_code: null,
          result: {
            status: "SUMMARIZED",
            summary: i.description,
            method: "test-only",
            version: "test-v1",
            evidence: [
              {
                text: "Texto",
                span: { field: "prepared_text", start: 0, end: 5 },
              },
            ],
            limitations: [],
          },
        },
        prioritization: {
          status: "SUCCEEDED",
          error_code: null,
          result: {
            state: "TEST_ONLY",
            method: "test-only",
            version: "test-v1",
            requires_human_review: true,
            alert_authorized: false,
            decision: { review_priority: 1, reason_code: "TEST_ONLY" },
            limitations: [],
          },
        },
      },
    },
  };
}

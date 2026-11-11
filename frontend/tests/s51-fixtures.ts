import type { S51Document, S51Overview } from "../src/services/s51-contracts";

/** Fixtures autorais S51: nenhum conteúdo do corpus E23 real. */
const sha = (char: string) => char.repeat(64);
export const s51Ids = {
  relevant: sha("1"),
  abstained: sha("2"),
  redacted: sha("3"),
};
const validity = {
  provenance: "DETERMINISTIC_RULE_BASELINE",
  scientific_evaluation: "NOT_PERFORMED",
  metrics: null,
  gold_reference: false,
  alert_authorized: false,
  rag: "NOT_EXECUTED",
  a09: "NOT_PART_OF_CONDITION",
  feedback: "NOT_AUTHORIZED",
  contract_validated: true,
} as const;
const envelope = {
  presentation_version: "s51-experiment-presentation-v1",
  presentation_sha256: sha("a"),
  condition: "C0",
  condition_method: "RULE_BASELINE",
  corpus_sha256: sha("c"),
  plan_sha256: sha("d"),
} as const;
const limitations = [
  "Consulta somente leitura de resultados C0 persistidos; nenhuma análise é executada.",
];

export function s51Overview(redactAll = false): S51Overview {
  const items: S51Overview["items"] = [
    {
      query_identity: s51Ids.relevant,
      rank: 1,
      candidate_id: "fixture-sci-001",
      document_id: "fixture-doc-001",
      document_version: "v1",
      category: "SCIENTIFIC_ARTICLE",
      source_id: "fixture",
      display_state: "DISPLAYABLE",
      display_reason: null,
      title: "Authored resistance fixture",
      stages: {
        A05: {
          status: "SUCCEEDED",
          decision: "classified",
          label: "relevant",
          reason_code: "EXPLICIT_AMR_PHRASE",
        },
        A06: { status: "SUCCEEDED", mentions: 1, events: 0 },
        A08: { status: "SUCCEEDED", summary_spans: 1 },
      },
    },
    {
      query_identity: s51Ids.abstained,
      rank: 2,
      candidate_id: "fixture-nws-002",
      document_id: "fixture-doc-002",
      document_version: "v1",
      category: "NEWS",
      source_id: "fixture",
      display_state: "DISPLAYABLE",
      display_reason: null,
      title: "Authored ambiguous fixture",
      stages: {
        A05: {
          status: "ABSTAINED",
          decision: "abstained",
          label: null,
          reason_code: "AMBIGUOUS_SCOPE",
        },
        A06: { status: "SKIPPED" },
        A08: { status: "SKIPPED" },
      },
    },
    {
      query_identity: s51Ids.redacted,
      rank: 3,
      candidate_id: "fixture-off-003",
      document_id: "fixture-doc-003",
      document_version: "v1",
      category: "OFFICIAL_COMMUNICATION",
      source_id: "fixture",
      display_state: "REDACTED",
      display_reason: "RIGHTS_EXPIRED",
      title: null,
      stages: {
        A05: { status: "SUCCEEDED" },
        A06: { status: "SKIPPED" },
        A08: { status: "SKIPPED" },
      },
    },
  ];
  const visible = redactAll
    ? items.map((item) => ({
        ...item,
        display_state: "REDACTED" as const,
        display_reason: "RIGHTS_EXPIRED" as const,
        title: null,
        stages: {
          A05: { status: item.stages.A05.status },
          A06: { status: item.stages.A06.status },
          A08: { status: item.stages.A08.status },
        },
      }))
    : items;
  const displayable = visible.filter(
    (item) => item.display_state === "DISPLAYABLE",
  ).length;
  return {
    ...envelope,
    query_identity: null,
    corpus: {
      corpus_sha256: envelope.corpus_sha256,
      schema: "s51-prospective-corpus-v2",
      selection_policy: "fixture-policy",
      frozen_at: "2026-01-01T00:00:00+00:00",
      documents: 3,
      categories: { NEWS: 1, OFFICIAL_COMMUNICATION: 1, SCIENTIFIC_ARTICLE: 1 },
    },
    execution: {
      results_schema: "s51-protocol-a-deterministic-results-v1",
      observed_at_utc: "2026-01-01T00:10:00+00:00",
      results_sha256: sha("e"),
      producer_sha256: sha("f"),
      provenance: "DETERMINISTIC_RULE_BASELINE",
      methods: {
        A05: ["rule-baseline", "rule-baseline-v1"],
        A06: ["rule-extractor", "limited-en-v1"],
        A08: ["extractive-baseline", "sentence-en-v1"],
      },
      retry: 0,
      fallback: false,
      external_destinations: 0,
    },
    summary: {
      documents: 3,
      stage_denominators: {
        A05: { SUCCEEDED: 2, ABSTAINED: 1 },
        A06: { SUCCEEDED: 1, SKIPPED: 2 },
        A08: { SUCCEEDED: 1, SKIPPED: 2 },
      },
      classification_labels: { relevant: 1, irrelevant: 1, abstained: 1 },
      mentions: 1,
      candidate_events: 0,
      summary_evidence_spans: 1,
      retry: 0,
      fallback: false,
      scientific_evaluation: "NOT_PERFORMED",
      metrics: null,
    },
    availability: {
      documents: 3,
      displayable,
      redacted: 3 - displayable,
    },
    validity,
    items: visible,
    limitations,
  };
}

const text = "Authored note: carbapenem resistance was reported in a ward.";
const title = "Authored resistance fixture";
const mentionStart = text.indexOf("carbapenem resistance");
const span = (start: number, end: number) => ({
  field: "prepared_text" as const,
  start,
  end,
});
export function s51Document(): S51Document {
  return {
    ...envelope,
    query_identity: s51Ids.relevant,
    document: {
      identity: {
        rank: 1,
        candidate_id: "fixture-sci-001",
        document_id: "fixture-doc-001",
        document_version: "v1",
        category: "SCIENTIFIC_ARTICLE",
        source_id: "fixture",
        prepared_id: "prepared-fixture",
        prepared_sha256: sha("4"),
        content_sha256: sha("5"),
        language: "en",
        content_scope: "abstract",
        source_name: "Authored Fixture Source",
        published_at_raw: "2026-01-01",
        collected_at: "2026-01-02T00:00:00+00:00",
      },
      display: {
        state: "DISPLAYABLE",
        reason: null,
        purpose: "S51_PROTOCOL_A_INTERNAL_REVIEW",
        fields: ["normalized_title", "prepared_text"],
        valid_until: "2027-01-01T00:00:00+00:00",
        may_redistribute: false,
        attribution: "Fixture Author et al.",
        license_id: "CC-BY-4.0",
        terms_reference: "https://example.invalid/terms",
        rights_checked_at: "2026-01-01T00:00:00+00:00",
      },
      content: { normalized_title: title, prepared_text: text },
      stages: {
        A05: {
          status: "SUCCEEDED",
          reason: null,
          result: {
            decision: "classified",
            label: "relevant",
            reason_code: "EXPLICIT_AMR_PHRASE",
            classifier_id: "rule-baseline",
            classifier_version: "rule-baseline-v1",
            configuration_version: "rules-pt-en-v1",
            task_version: "relevance-task-v1",
            label_guide_version: "relevance-guide-v1",
            result_id: sha("6"),
            result_sha256: sha("7"),
            evidence_ids: [sha("8")],
          },
        },
        A06: {
          status: "SUCCEEDED",
          reason: null,
          result: {
            state: "SUPPORTED_EXTRACTION",
            method: "rule-extractor",
            version: "limited-en-v1",
            schema_version: "extraction-v1",
            result_sha256: sha("9"),
            classification_sha256: sha("7"),
            mentions: [
              {
                mention_id: "mention-fixture-1",
                category: "resistance",
                normalized: "carbapenem resistance",
                rule_id: "lexicon:carbapenem resistance",
                evidence_id: sha("b"),
              },
            ],
            events: [],
          },
        },
        A08: {
          status: "SUCCEEDED",
          reason: null,
          result: {
            status: "SUMMARIZED",
            summary: text,
            method: "extractive-baseline",
            version: "sentence-en-v1",
            schema_version: "summary-v1",
            result_id: sha("0"),
            result_sha256: sha("1"),
            extraction_sha256: sha("9"),
            lexical_mention_ids: ["mention-fixture-1"],
            candidate_event_ids: [],
            limitations: [],
            evidence_ids: [sha("2")],
          },
        },
      },
      evidence: [
        {
          evidence_id: sha("8"),
          stage: "A05",
          kind: "classification_span",
          ordinal: 0,
          span: span(mentionStart, mentionStart + 21),
          text: "carbapenem resistance",
        },
        {
          evidence_id: sha("b"),
          stage: "A06",
          kind: "mention",
          ordinal: 1,
          span: span(mentionStart, mentionStart + 21),
          text: "carbapenem resistance",
          mention_id: "mention-fixture-1",
          category: "resistance",
          normalized: "carbapenem resistance",
          rule_id: "lexicon:carbapenem resistance",
        },
        {
          evidence_id: sha("2"),
          stage: "A08",
          kind: "summary_span",
          ordinal: 2,
          span: span(0, text.length),
          text,
        },
      ],
      validity,
      limitations,
    },
  };
}

import type {
  S51C1v3Document,
  S51C1v3Overview,
  S51C1v2Document,
  S51C1v2Overview,
  S51Comparison,
  S51Document,
  S51Overview,
} from "../src/services/s51-contracts";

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

// ---------------------------------------------------------------------------
// C1-v2 e comparação: fixtures autorais com estados próprios da condição.

export const c1v2Ids = {
  relevant: sha("4"),
  error: sha("5"),
  redacted: sha("6"),
};
const c1Envelope = {
  presentation_version: "s51-experiment-presentation-v2",
  presentation_sha256: sha("a"),
  condition: "C1-v2",
  condition_method: "LLM_GPT_OSS_20B_C1V2",
  corpus_sha256: sha("c"),
  manifest_sha256: sha("9"),
} as const;
const c1Validity = {
  ...validity,
  provenance: "GCP_PRIVATE_LLM_SEALED",
} as const;

export function c1v2Overview(): S51C1v2Overview {
  return {
    ...c1Envelope,
    query_identity: null,
    corpus: s51Overview().corpus,
    execution: {
      batch_status: "COMPLETE",
      provenance: "GCP_PRIVATE_LLM_SEALED",
      model: "gpt-oss-20b",
      model_identity_sha256: sha("b"),
      producer_sha256: sha("f"),
      execution_environment: "GCP_PRIVATE_VM_ACADEMIC",
      documents_per_session: 1,
      sessions: 3,
      sessions_terminated: 3,
      first_observed_at_utc: "2026-01-02T00:00:00+00:00",
      last_observed_at_utc: "2026-01-03T00:00:00+00:00",
      methods: {
        A05: ["fixture-llm-a05", "v1"],
        A06: ["fixture-llm-a06", "v1"],
        A08: ["fixture-llm-a08", "v1"],
      },
      retry: 0,
      fallback: false,
      external_destinations: 0,
    },
    summary: {
      documents: 3,
      stage_denominators: {
        A05: { SUCCEEDED: 2, OPERATIONAL_ERROR: 1 },
        A06: { SUCCEEDED: 1, SKIPPED: 1, INVALID_RESPONSE: 1 },
        A08: { SUCCEEDED: 1, SKIPPED: 2 },
      },
      outcomes: {
        A05: { VALID: 2, OPERATIONAL_ERROR: 1 },
        A06: { VALID_EMPTY: 1, SKIPPED_UPSTREAM_FAILURE: 1, REJECTED: 1 },
        A08: { VALID: 1, SKIPPED_UPSTREAM_FAILURE: 2 },
      },
      classification_labels: { relevant: 2 },
      mentions: 0,
      candidate_events: 0,
      summary_evidence_spans: 1,
      attempts: { total: 6, accepted: 4, rejected: 1, operational_error: 1 },
      tokens: {
        prompt_sent: 7400,
        prompt_accepted: 5900,
        prompt_rejected: 1500,
        completion_recorded: 640,
        total_recorded: 6540,
        output_usage_complete: false,
      },
      inference_seconds: 412.5,
      retry: 0,
      fallback: false,
      scientific_evaluation: "NOT_PERFORMED",
      metrics: null,
    },
    availability: { documents: 3, displayable: 2, redacted: 1 },
    validity: c1Validity,
    items: [
      {
        query_identity: c1v2Ids.relevant,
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
            reason_code: "TOPIC_AMR",
            outcome: "VALID",
            stage_reason: null,
          },
          A06: {
            status: "SUCCEEDED",
            mentions: 0,
            events: 0,
            outcome: "VALID_EMPTY",
            stage_reason: null,
          },
          A08: {
            status: "SUCCEEDED",
            summary_spans: 1,
            outcome: "VALID",
            stage_reason: null,
          },
        },
      },
      {
        query_identity: c1v2Ids.error,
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
            status: "OPERATIONAL_ERROR",
            outcome: "OPERATIONAL_ERROR",
            stage_reason: "CONTRACT_ERROR",
          },
          A06: {
            status: "SKIPPED",
            outcome: "SKIPPED_UPSTREAM_FAILURE",
            stage_reason: "UPSTREAM_OPERATIONAL_ERROR",
          },
          A08: {
            status: "SKIPPED",
            outcome: "SKIPPED_UPSTREAM_FAILURE",
            stage_reason: "UPSTREAM_OPERATIONAL_ERROR",
          },
        },
      },
      {
        query_identity: c1v2Ids.redacted,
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
          A05: { status: "SUCCEEDED", outcome: "VALID", stage_reason: null },
          A06: {
            status: "INVALID_RESPONSE",
            outcome: "REJECTED",
            stage_reason: "INVALID_LITERAL_EVIDENCE",
          },
          A08: {
            status: "SKIPPED",
            outcome: "SKIPPED_UPSTREAM_FAILURE",
            stage_reason: "UPSTREAM_INVALID_RESPONSE",
          },
        },
      },
    ],
    limitations: [
      "“Válido” significa estruturalmente válido pelo contrato; não implica correção ou completude científica.",
    ],
  };
}

const operations = (sent: boolean, tokens: number | null) => ({
  attempted: true,
  attempt_status: sent ? "SUCCESS" : "OPERATIONAL_ERROR",
  model_response: sent,
  prompt_tokens: 1700,
  completion_tokens: tokens,
  total_tokens: tokens === null ? null : 1700 + tokens,
  usage_recorded: tokens !== null,
  inference_seconds: sent ? 71.4 : 18.8,
});
const skipped = {
  attempted: false,
  attempt_status: null,
  model_response: false,
  prompt_tokens: null,
  completion_tokens: null,
  total_tokens: null,
  usage_recorded: false,
  inference_seconds: null,
};

export function c1v2Document(
  which: "relevant" | "error" = "relevant",
): S51C1v2Document {
  const base = s51Document();
  const doc = base.document;
  if (which === "error")
    return {
      ...c1Envelope,
      query_identity: c1v2Ids.error,
      document: {
        ...doc,
        identity: {
          ...doc.identity,
          rank: 2,
          candidate_id: "fixture-nws-002",
          document_id: "fixture-doc-002",
          category: "NEWS",
        },
        content: {
          normalized_title: "Authored ambiguous fixture",
          prepared_text: "Authored ambiguous note.",
        },
        stages: {
          A05: {
            status: "OPERATIONAL_ERROR",
            reason: "CONTRACT_ERROR",
            result: null,
            outcome: "OPERATIONAL_ERROR",
            operations: operations(false, null),
          },
          A06: {
            status: "SKIPPED",
            reason: "UPSTREAM_OPERATIONAL_ERROR",
            result: null,
            outcome: "SKIPPED_UPSTREAM_FAILURE",
            operations: skipped,
          },
          A08: {
            status: "SKIPPED",
            reason: "UPSTREAM_OPERATIONAL_ERROR",
            result: null,
            outcome: "SKIPPED_UPSTREAM_FAILURE",
            operations: skipped,
          },
        },
        evidence: [],
        validity: c1Validity,
      },
    };
  return {
    ...c1Envelope,
    query_identity: c1v2Ids.relevant,
    document: {
      ...doc,
      stages: {
        A05: {
          ...doc.stages.A05,
          result: { ...doc.stages.A05.result!, reason_code: "TOPIC_AMR" },
          outcome: "VALID",
          operations: operations(true, 203),
        },
        A06: {
          ...doc.stages.A06,
          result: { ...doc.stages.A06.result!, mentions: [], events: [] },
          outcome: "VALID_EMPTY",
          operations: operations(true, 115),
        },
        A08: {
          ...doc.stages.A08,
          result: { ...doc.stages.A08.result!, lexical_mention_ids: [] },
          outcome: "VALID",
          operations: operations(true, 299),
        },
      },
      evidence: doc.evidence.filter((item) => item.stage !== "A06"),
      validity: c1Validity,
    },
  };
}

export function s51ComparisonFixture(): S51Comparison {
  const zero = { relevant: 0, irrelevant: 0, abstained: 0, error: 0 };
  return {
    presentation_version: "s51-condition-comparison-v1",
    presentation_sha256: sha("a"),
    baseline: "C0",
    condition: "C1-v2",
    query_identity: null,
    corpus_sha256: sha("c"),
    baseline_plan_sha256: sha("d"),
    condition_manifest_sha256: sha("9"),
    pairing: {
      documents: 3,
      compared: 2,
      redacted: 1,
      keys: [
        "candidate_id",
        "prepared_id",
        "prepared_sha256",
        "content_sha256",
      ],
      exact: true,
    },
    a05: {
      labels: ["relevant", "irrelevant", "abstained", "error"],
      crosstab: {
        relevant: { ...zero, relevant: 1 },
        irrelevant: { ...zero },
        abstained: { ...zero, error: 1 },
        error: { ...zero },
      },
      decided_pairs: 1,
      decided_agreements: 1,
      cohen_kappa: null,
      exact_agreements: 1,
      by_stratum: [
        {
          category: "NEWS",
          documents: 1,
          C0: { ...zero, abstained: 1 },
          "C1-v2": { ...zero, error: 1 },
          decided_pairs: 0,
          decided_agreements: 0,
        },
        {
          category: "SCIENTIFIC_ARTICLE",
          documents: 1,
          C0: { ...zero, relevant: 1 },
          "C1-v2": { ...zero, relevant: 1 },
          decided_pairs: 1,
          decided_agreements: 1,
        },
        {
          category: "OFFICIAL_COMMUNICATION",
          documents: 0,
          C0: { ...zero },
          "C1-v2": { ...zero },
          decided_pairs: 0,
          decided_agreements: 0,
        },
      ],
    },
    a06: {
      both_executed: 1,
      both_C0_VALID: 1,
      "both_C1-v2_VALID_EMPTY": 1,
      both_valid: 1,
      shared_terms_documents: 0,
      only_C0: 0,
      "only_C1-v2": 0,
    },
    a08: {
      C0_VALID: 1,
      C0_SKIPPED_NOT_FORWARDED: 1,
      "C1-v2_VALID": 1,
      "C1-v2_SKIPPED_UPSTREAM_FAILURE": 1,
      both_valid: 1,
      shared_span_documents: 1,
    },
    scientific_evaluation: "NOT_PERFORMED",
    metrics: null,
    rows: [
      {
        rank: 1,
        candidate_id: "fixture-sci-001",
        category: "SCIENTIFIC_ARTICLE",
        display_state: "DISPLAYABLE",
        display_reason: null,
        title: "Authored resistance fixture",
        query_identities: { C0: s51Ids.relevant, "C1-v2": c1v2Ids.relevant },
        A05: {
          C0: "relevant",
          "C1-v2": "relevant",
          agreement: "AGREE",
          evidence_overlap: true,
        },
        A06: { C0: "VALID", "C1-v2": "VALID_EMPTY", shared_terms: 0 },
        A08: { C0: "VALID", "C1-v2": "VALID", shared_spans: 1 },
      },
      {
        rank: 2,
        candidate_id: "fixture-nws-002",
        category: "NEWS",
        display_state: "DISPLAYABLE",
        display_reason: null,
        title: "Authored ambiguous fixture",
        query_identities: { C0: s51Ids.abstained, "C1-v2": c1v2Ids.error },
        A05: {
          C0: "abstained",
          "C1-v2": "error",
          agreement: "C1_NO_OBSERVATION",
          evidence_overlap: null,
        },
        A06: {
          C0: "SKIPPED_NOT_FORWARDED",
          "C1-v2": "SKIPPED_UPSTREAM_FAILURE",
          shared_terms: null,
        },
        A08: {
          C0: "SKIPPED_NOT_FORWARDED",
          "C1-v2": "SKIPPED_UPSTREAM_FAILURE",
          shared_spans: null,
        },
      },
      {
        rank: 3,
        candidate_id: "fixture-off-003",
        category: "OFFICIAL_COMMUNICATION",
        display_state: "REDACTED",
        display_reason: "RIGHTS_EXPIRED",
        title: null,
        query_identities: { C0: s51Ids.redacted, "C1-v2": c1v2Ids.redacted },
      },
    ],
    limitations: ["Concordância entre condições não é acurácia."],
  };
}

// ---------------------------------------------------------------------------
// C1-v3 r1: fixtures autorais (P13 com 13 documentos sintéticos, sem E23 real).

export const c1v3Ranks = [1, 3, 4, 6, 8, 10, 11, 12, 15, 20, 21, 22, 23];
const c1v3P10 = [3, 4, 6, 10, 11, 12, 15, 20, 21, 23];
const c1v3P7 = [1, 3, 6, 8, 11, 12, 15];
export const c1v3Id = (rank: number) => rank.toString(16).padStart(64, "7");
const c1v3Envelope = {
  presentation_version: "s51-c1v3-presentation-v1",
  presentation_sha256: sha("a"),
  condition: "C1-v3",
  condition_method: "LLM_GPT_OSS_20B_C1V3_R1",
  corpus_sha256: sha("c"),
  closure_sha256: sha("8"),
} as const;
const qvDoc = (klass: string | null, usable: boolean | null) => ({
  a06_class: klass,
  mentions: 4,
  verdicts: { CORRETA: 4 },
  event_verdicts: { SUSTENTADO: 0, SEM_FUNDAMENTO: 1 },
  central_items: 2,
  central_items_recovered: 1,
  contractual_coverage: 0.5,
  a08:
    usable === null
      ? null
      : {
          usable,
          unsupported_claims: 0,
          scores: { fidelity_qualifiers: 2 },
          essential_literal_coverage: 1,
          essential_units: 4,
        },
});
const variantCell = (rank: number) =>
  rank === 23
    ? {
        a06_status: "PARTIAL",
        a06_reason: null,
        a08_status: "REJECTED",
        a08_reason: "INVALID_LITERAL_EVIDENCE",
        upstream_kind: "PARTIAL",
        summary_status: null,
        summary_spans: null,
        v2_typographic_matches: 0,
      }
    : {
        a06_status: "ACCEPTED",
        a06_reason: null,
        a08_status: "ACCEPTED",
        a08_reason: null,
        upstream_kind: "EMPTY",
        summary_status: "NO_SUITABLE_SENTENCE",
        summary_spans: 0,
        v2_typographic_matches: 0,
      };
const isoCell = {
  a08_status: "ACCEPTED",
  a08_reason: null,
  summary_status: "SUMMARIZED",
  summary_spans: 1,
};

export function c1v3Overview(): S51C1v3Overview {
  const criteria = (c1: boolean, c2: boolean) => ({
    C1: c1,
    C2: c2,
    C3: false,
    eligible: true,
    evaluable: true,
    gates_h0: true,
    informative_documents: c2 ? 4 : 0,
    usable_summaries: 3,
    n_mentions: c2 ? 20 : 0,
    unsupported_claims: 0,
  });
  return {
    ...c1v3Envelope,
    query_identity: null,
    conclusion: {
      outcome: "NONE_ELIGIBLE_AND_SATISFACTORY",
      selected: null,
      selection_order: ["P", "P+V2", "P+V1", "P+V1+V2"],
      a08_iso_no_paired_worsening: false,
      r2_status: "NOT_EXECUTABLE_UNDER_E1_V1",
      unused_calls: 54,
      unused_slots: 10,
      scientific_evaluation: "NOT_PERFORMED",
      evaluation_classification: "EXPLORATORY_AUTOMATED_JUDGE_NOT_GOLD",
    },
    criteria: {
      P: criteria(true, false),
      "P+V2": criteria(true, false),
      "P+V1": criteria(false, true),
      "P+V1+V2": criteria(false, true),
    },
    reference: { informative_documents: 1, usable_summaries: 2 },
    design: {
      populations: { P13: c1v3Ranks, P10: c1v3P10, P7: c1v3P7 },
      variants: ["P", "P+V2", "P+V1", "P+V1+V2"],
      a06_calls: 13,
      a08_pairs: 11,
      a08_iso_calls: 7,
      model: "gpt-oss-20b",
      prompts: ["fixture-h1", "fixture-h3"],
      producer_sha256: sha("9"),
      calls: 31,
      reserved_tokens: 1000,
      session_slots: 26,
    },
    evaluator: {
      classification: "EXPLORATORY_AUTOMATED_JUDGE_NOT_GOLD",
      model: "fixture-judge",
      surface: "fixture",
      batches: { A: 3, B1: 8 },
    },
    incidents: [{ reason: "READ_TIMEOUT", scope: "fixture-campaign" }],
    verification: {
      closure: true,
      qv2_reveal: true,
      software: true,
      reconstruction_reason: null,
      content_verified: 66,
      content_total: 66,
    },
    availability: { documents: 13, displayable: 13, redacted: 0 },
    items: c1v3Ranks.map((rank) => {
      const conditions: Record<string, unknown> = {};
      for (const v of ["P", "P+V2", "P+V1", "P+V1+V2"])
        conditions[`P·r1:${v}`] = variantCell(rank);
      if (c1v3P7.includes(rank)) {
        conditions["A08-iso"] = isoCell;
        conditions["A08-iso+V2"] = isoCell;
      }
      return {
        query_identity: c1v3Id(rank),
        rank,
        candidate_id: `fixture-c1v3-${rank}`,
        category: "SCIENTIFIC_ARTICLE",
        populations: [
          "P13",
          ...(c1v3P10.includes(rank) ? ["P10"] : []),
          ...(c1v3P7.includes(rank) ? ["P7"] : []),
        ],
        display_state: "DISPLAYABLE",
        display_reason: null,
        title:
          rank === 23 ? "Authored partial fixture" : `Authored fixture ${rank}`,
        conditions,
        c1v2: { A06: "REJECTED", A08: "SKIPPED_UPSTREAM_FAILURE" },
        qv2: { "C1-v2": qvDoc("REJEITADA", null) },
        content_verified: Object.keys(conditions).length,
        conditions_total: Object.keys(conditions).length,
      };
    }) as S51C1v3Overview["items"],
    limitations: ["C1-v3 encerrada sem configuração selecionada."],
  };
}

export function c1v3Document(): S51C1v3Document {
  const base = s51Document();
  const doc = base.document;
  const mention = doc.evidence.find((e) => e.kind === "mention")!;
  const accepted = {
    ...variantCell(23),
    content_verified: true,
    A06: doc.stages.A06.result!,
    A08: null,
    evidence: [mention],
    qv2: qvDoc("PARCIALMENTE_INFORMATIVA", null),
  };
  const rejected = {
    ...variantCell(23),
    a06_status: "REJECTED",
    a08_status: "A08_NOT_APPLICABLE_A06_NOT_ACCEPTED",
    a08_reason: null,
    upstream_kind: null,
    content_verified: false,
    A06: null,
    A08: null,
    evidence: [],
    qv2: qvDoc("REJEITADA", null),
  };
  return {
    ...c1v3Envelope,
    query_identity: c1v3Id(23),
    document: {
      identity: {
        ...doc.identity,
        rank: 23,
        candidate_id: "fixture-c1v3-23",
        populations: ["P13", "P10"],
      },
      display: doc.display,
      content: doc.content,
      conditions: {
        "P·r1:P": rejected,
        "P·r1:P+V2": rejected,
        "P·r1:P+V1": accepted,
        "P·r1:P+V1+V2": accepted,
      },
      c1v2: {
        A06: "REJECTED",
        A08: "SKIPPED_UPSTREAM_FAILURE",
        qv2: { C0: qvDoc("PARCIALMENTE_INFORMATIVA", true) },
      },
      verification: { software: true, reconstruction_reason: null },
      limitations: ["C1-v3 encerrada sem configuração selecionada."],
    },
  } as S51C1v3Document;
}

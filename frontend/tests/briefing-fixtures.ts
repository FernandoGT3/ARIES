import {
  PILOT_LABEL,
  type BriefingOverview,
  type BriefingPeriod,
  type BriefingPilot,
  type PilotDocument,
  type PilotSummary,
} from "../src/services/briefing-contracts";
import { c1v2Ids, c1v3Id, s51Ids } from "./s51-fixtures";
import { a09Ids } from "./a09-fixtures";

/** Fixtures autorais do Briefing: nenhum conteúdo real do acervo ChatGPT. */
export const briefingSha = "b".repeat(64);
const stats = (
  findings: number,
  sources: number,
  processed: number,
  verification: Record<string, number>,
  pilot = 0,
) => ({
  findings,
  finding_types: { REPORTED_FINDING: findings },
  sources,
  verification,
  aries_processed: processed,
  not_processed: sources - processed,
  pilot_processed: pilot,
});
const envelope = {
  presentation_version: "aries-briefing-presentation-v1" as const,
  briefing_sha256: briefingSha,
  generated_at: "2026-11-19T18:00:00+00:00",
};
const summary = (
  period: string,
  provenance: BriefingOverview["periods"][number]["provenance_class"],
  generated: string | null,
) => ({
  period_id: period,
  title: `Authored weekly report ${period}`,
  report_date: period,
  coverage: { start: null, end: period },
  provenance_class: provenance,
  completeness: "FULL" as const,
  generated_at: generated,
  generated_at_basis: generated ? "RECORDED_IN_EXPORT" : "UNKNOWN",
  recovered_at: "2026-11-19",
  limitations: ["Authored limitation."],
  sources: ["s-verified", "s-pending"],
  stats: stats(2, 2, 1, { VERIFIED: 1, PENDING: 1 }),
  themes: {
    one_health_dimensions: { animal: 1, humana: 1 },
    findings_with_dimensions: 1,
    aries_documents: 1,
    a05_pertinence: { C0: { relevant: 1 }, "C1-v2": { relevant: 1 } },
  },
});

export function briefingOverview(): BriefingOverview {
  return {
    ...envelope,
    stats: {
      periods: 2,
      findings_in_reports: 4,
      findings_outside_reports: 1,
      e23_documents: 1,
      e23_with_chatgpt_mentions: 1,
      e23_in_weekly_reports: 1,
      sources: {
        sources: 2,
        verification: { VERIFIED: 1, PENDING: 1 },
        aries_processed: 1,
        not_processed: 1,
      },
      sources_in_reports_not_processed: 1,
      report_coverage: {
        rule: "Authored rule.",
        cited_in_reports: 2,
        processed: 1,
        not_processed: 1,
        not_processed_linked_to_s51a_candidate: 0,
      },
      pilot: {
        admitted: 2,
        displayable: 2,
        not_displayable: 0,
        linked_sources: 1,
        condition: "E3B_DETERMINISTIC_S42M",
      },
      report_coverage_pilot: { cited_in_reports: 2, with_pilot_document: 1 },
    },
    periods: [
      summary(
        "2026-10-23",
        "AUTOMATED_EXECUTION_CONFIRMED",
        "2026-10-23T11:36:25Z",
      ),
      summary("2026-10-30", "RETROSPECTIVE_RECONSTRUCTION", "2026-11-14"),
    ],
    documents: [
      {
        example_id: "ex-1",
        candidate_id: "ART-1",
        s51a_candidate: "ART-1",
        rank: 1,
        category: "SCIENTIFIC_ARTICLE",
        display_state: "DISPLAYABLE",
        title: "Authored E23 article",
        publication_date: "2026-10-01",
        conditions: {
          C0: {
            query_identity: s51Ids.relevant,
            display_state: "DISPLAYABLE",
            stages: {
              A05: { status: "SUCCEEDED", label: "relevant" },
              A06: { status: "SUCCEEDED", mentions: 2, events: 0 },
              A08: { status: "SUCCEEDED", summary_spans: 1 },
            },
          },
          "C1-v2": {
            query_identity: c1v2Ids.relevant,
            display_state: "DISPLAYABLE",
            stages: { A05: { status: "SUCCEEDED", label: "relevant" } },
          },
          "C1-v3": {
            query_identity: c1v3Id(23),
            display_state: "DISPLAYABLE",
            populations: ["P13"],
            variants: {},
          },
        },
        a09: {
          C0: {
            record_id: a09Ids.scored,
            area: "REVIEW",
            routing: "S34_COMPATIBLE",
            score: 1,
            reason_code: "R",
            review_indication: "REQUIRED",
            review_performed: "NOT_OBSERVED",
            display_state: "DISPLAYABLE",
          },
        },
        chatgpt: {
          sources: ["s-verified"],
          findings: ["f-1"],
          periods: ["2026-10-23"],
        },
      },
    ],
    validity: {
      alert_authorized: false,
      scientific_evaluation: "NOT_PERFORMED",
      llm_calls: 0,
      gold_reference: false,
      chatgpt_material: "EXTERNAL_NOT_EVIDENCE_NOT_GOLD",
    },
    limitations: ["Material do ChatGPT não é evidência nem gold."],
    display_revalidated: true,
    inputs: {
      catalog_imports: ["i1"],
      catalog_reports: ["r1"],
      aries_views: {},
    },
    archive: {
      findings: 1,
      stats: stats(1, 1, 0, { PENDING: 1 }),
    },
  };
}

const finding = (
  id: string,
  title: string,
  sources: string[],
  docs: string[],
  pilot: string[] = [],
) => ({
  finding_id: id,
  title,
  type: "REPORTED_FINDING",
  provenance_class: "EXTERNAL_SYNTHESIS" as const,
  publication_date: "2026-10-01",
  identified_at: "2026-10-02",
  description: `Authored **description** of ${title}. <script>alert(1)</script> [bad](javascript:alert(1)) [good](https://example.org/x)`,
  evidence_presented: null,
  limitations_uncertainties: "Authored uncertainty.",
  monitoring_reason: null,
  one_health_dimensions: docs.length ? ["humana", "animal"] : [],
  sources,
  aries_documents: docs,
  pilot_documents: pilot,
  scientific_status: "EXTERNAL_MATERIAL_NOT_EVIDENCE_NOT_GOLD" as const,
});

export function briefingPeriod(period = "2026-10-23"): BriefingPeriod {
  const base = briefingOverview().periods.find((p) => p.period_id === period)!;
  return {
    ...envelope,
    period: {
      ...base,
      original_text: "Authored original weekly text.",
      findings: [
        finding("f-1", "Linked finding", ["s-verified"], ["ex-1"]),
        finding("f-2", "Unprocessed finding", ["s-pending"], []),
      ],
    },
    sources: [
      {
        source_id: "s-verified",
        title: "Verified source",
        url: "https://journal.example/a1",
        doi: "10.1000/abc.1",
        pmid: "111",
        verification_status: "METADATA_VERIFIED_PRIMARY",
        verification_class: "VERIFIED",
        e23: "ex-1",
        s51a_candidate: "ART-1",
        identity_basis: "DOI_EXACT+PMID_EXACT+URL_EXACT",
        aries_processed: true,
        pilot_document: null,
        pilot_identity_basis: null,
        findings: ["f-1"],
        periods: ["2026-10-23"],
      },
      {
        source_id: "s-pending",
        title: "Pending source",
        url: "https://news.example/story",
        doi: null,
        pmid: null,
        verification_status: "NOT_REVERIFIED_IN_EXPORT",
        verification_class: "PENDING",
        e23: null,
        s51a_candidate: null,
        identity_basis: null,
        aries_processed: false,
        pilot_document: null,
        pilot_identity_basis: null,
        findings: ["f-2"],
        periods: ["2026-10-23"],
      },
    ],
  };
}

/** Mesmo reporte, com a fonte pendente ligada a documento exibível do piloto E3-B. */
export function briefingPeriodWithPilot(): BriefingPeriod {
  const value = briefingPeriod();
  if (!("findings" in value.period) || !("provenance_class" in value.period))
    return value;
  return {
    ...value,
    period: {
      ...value.period,
      stats: { ...value.period.stats, pilot_processed: 1 },
      findings: value.period.findings.map((f) =>
        f.finding_id === "f-2" ? { ...f, pilot_documents: ["e3-test:T1"] } : f,
      ),
    },
    sources: value.sources.map((s) =>
      s.source_id === "s-pending"
        ? {
            ...s,
            pilot_document: "e3-test:T1",
            pilot_identity_basis: ["PMID_EXACT"],
          }
        : s,
    ),
  };
}

export function briefingArchive(): BriefingPeriod {
  return {
    ...envelope,
    period: {
      period_id: "archive",
      findings: [finding("f-9", "Archive finding", ["s-pending"], [])],
      stats: stats(1, 1, 0, { PENDING: 1 }),
    },
    sources: briefingPeriod().sources.slice(1),
  };
}

/** Piloto E3-B: documentos sintéticos, nenhum artigo real. */
export const pilotSha = "a".repeat(64);
export function pilotSummary(id: string, title: string): PilotSummary {
  return {
    pilot_id: `e3-test:${id}`,
    target_id: id,
    role: id.startsWith("R") ? "RESERVE" : "PRIMARY",
    substitutes: id.startsWith("R")
      ? { target_id: "T3", reason: "ACQUISITION_FAILED" }
      : null,
    label: PILOT_LABEL,
    scientific_status: "PILOT_DETERMINISTIC_NOT_VALIDATED",
    human_review: "NOT_PERFORMED",
    title,
    journal: "Authored Journal",
    publication_date: "2026 Oct",
    pmid: "920000001",
    dois: ["10.0000/e3d.a"],
    source: id === "T1" ? "s-pending" : null,
    identity_basis: id === "T1" ? ["PMID_EXACT"] : null,
    dimension_declared: "FOOD",
    a05: { label: "relevant", decision: "classified" },
    a06: { mentions: 2, events: 0 },
    a08: { status: "SUMMARIZED", sentences: 2 },
    s34: { review_priority: 1, reason_code: "RESISTANCE_MENTION_ONLY" },
    display: {
      purpose: "DISPLAY_INTERNAL",
      scope: ["abstract", "metadata", "title"],
      basis: "E3_TEST_RIGHTS",
      valid_until: null,
    },
  };
}

export function briefingPilot(
  documents: PilotSummary[] = [
    pilotSummary("T1", "Authored pilot article"),
    pilotSummary("R1", "Authored reserve article"),
  ],
  hidden = 0,
): BriefingPilot {
  return {
    ...envelope,
    pilot: {
      presentation_version: "aries-briefing-pilot-v1",
      label: PILOT_LABEL,
      available: true,
      unavailable_reason: null,
      counts: {
        admitted: documents.length + hidden,
        displayable: documents.length,
        not_displayable: hidden,
        linked_sources: documents.filter((d) => d.source).length,
        condition: "E3B_DETERMINISTIC_S42M",
      },
      documents,
      diagnostics: [
        {
          target_id: "T3",
          role: "PRIMARY",
          decision: "ACQUISITION_FAILED",
          reason: "SOURCE_ERROR",
          substitutes: null,
          requests: 1,
          observation: "ESEARCH_ZERO_RESULTS_WITH_PHRASE_NOT_FOUND",
        },
      ],
      integrity: {
        population_sha256: pilotSha,
        run_id: "run-1",
        mode: "LIVE",
        profile_id: "e3-test",
        profile_sha256: pilotSha,
        run_status: "COMPLETED_WITH_REJECTIONS",
        receipt_sha256: pilotSha,
        reopened: true,
        replay_equivalent: true,
      },
      validity: {
        alert_authorized: false,
        scientific_evaluation: "NOT_PERFORMED",
        human_review: "NOT_PERFORMED",
        llm_calls: 0,
      },
      limitations: ["Authored pilot limitation."],
    },
  };
}

export function pilotDocument(id = "T1"): PilotDocument {
  return {
    presentation_version: "aries-briefing-pilot-v1",
    briefing_sha256: briefingSha,
    generated_at: envelope.generated_at,
    document: {
      ...pilotSummary(id, "Authored pilot article"),
      abstract: "Authored abstract about resistance.",
      content_scope: "abstract",
      languages: ["eng"],
      publication_types: ["Journal Article"],
    },
    acquisition: {
      decision: "ADMITTED",
      requests: 2,
      response_sha256: [pilotSha, pilotSha],
      substitutes: null,
    },
    stages: {
      preparation: "SUCCEEDED",
      classification: "SUCCEEDED",
      extraction: "SUCCEEDED",
      summarization: "SUCCEEDED",
      prioritization: "SUCCEEDED",
    },
    errors: {},
    a04: {
      prepared_id: "prep-1",
      output_sha256: pilotSha,
      language: "eng",
      characters: 120,
      warnings: [],
      transformation_version: "t1",
    },
    a05: {
      decision: "classified",
      label: "relevant",
      reason_code: "EXPLICIT_AMR_PHRASE",
      evidence: ["antimicrobial resistance"],
      classifier: "rule-baseline",
    },
    a06: {
      state: "SUPPORTED_EXTRACTION",
      mentions: [
        {
          category: "resistance",
          text: "antimicrobial resistance",
          normalized: "antimicrobial resistance",
          field: "prepared_text",
          snippet: "antimicrobial resistance",
          rule_id: "lexicon:antimicrobial resistance",
        },
        {
          category: "microorganism",
          text: "Salmonella",
          normalized: "Salmonella",
          field: "normalized_title",
          snippet: "Salmonella",
          rule_id: "lexicon:Salmonella",
        },
      ],
      events: [],
    },
    a08: {
      status: "SUMMARIZED",
      structurally_valid: true,
      sentences: [
        {
          text: "Authored first sentence.",
          field: "prepared_text",
          literal: true,
        },
        {
          text: "Authored second sentence.",
          field: "prepared_text",
          literal: true,
        },
      ],
      limitations: ["EXTRACTIVE_NOT_SCIENTIFICALLY_VALIDATED"],
    },
    s34: {
      review_priority: 1,
      reason_code: "RESISTANCE_MENTION_ONLY",
      state: "AMR_MENTION_REVIEW",
      signal_candidate: true,
      requires_human_review: true,
      review_performed: false,
      alert_authorized: false,
      supporting_mentions: ["antimicrobial resistance"],
      event_reviews: [],
      limitations: ["EXPERIMENTAL_REVIEW_PRIORITY_NOT_HEALTH_RISK"],
    },
    integrity: {
      document_id: "doc-1",
      document_version: "v-1",
      content_sha256: pilotSha,
      row_sha256: pilotSha,
      analysis_configuration_sha256: pilotSha,
      condition: "E3B_DETERMINISTIC_S42M",
      run_id: "run-1",
      population_sha256: pilotSha,
    },
    limitations: ["Authored pilot limitation."],
  };
}

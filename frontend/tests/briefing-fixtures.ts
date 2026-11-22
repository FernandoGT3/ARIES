import type {
  BriefingOverview,
  BriefingPeriod,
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
) => ({
  findings,
  finding_types: { REPORTED_FINDING: findings },
  sources,
  verification,
  aries_processed: processed,
  not_processed: sources - processed,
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
        findings: ["f-2"],
        periods: ["2026-10-23"],
      },
    ],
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

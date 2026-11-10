import { describe, expect, it } from "vitest";
import {
  a09ReviewStatus,
  countOrUnknown,
  describeAgentStatus,
  describeClassification,
  describeError,
  describePriority,
  describeProcessingStatus,
  describeProvenance,
  describeQualifier,
  describeScientificEvaluation,
  emptyFilters,
  formatCount,
  formatObserved,
  identityFields,
  listCount,
  matchesFilters,
  MISSING_STATUS,
  summarizeItems,
} from "../src/services/s50-presentation";
import { s50Overview } from "./s50-fixtures";

describe("UX-01 semantic presentation", () => {
  it("never turns a null score into 0 nor a score into risk", () => {
    const none = describePriority({ score: null, state: "NEEDS_HUMAN_REVIEW" });
    expect(none.label).toBe("Prioridade não calculada");
    expect(none.label).not.toContain("0");
    expect(none.description).toMatch(/não equivale a prioridade 0/);
    expect(none.code).toBe("NEEDS_HUMAN_REVIEW");
    const zero = describePriority({ score: 0, state: "S34_COMPATIBLE" });
    expect(zero.label).toBe("Prioridade 0");
    for (const score of [1, 2] as const) {
      const value = describePriority({ score, state: "S34_COMPATIBLE" });
      expect(value.label).toBe(`Prioridade ${score}`);
      expect(value.description).toMatch(
        /não é probabilidade nem risco epidemiológico/i,
      );
    }
  });
  it("keeps abstention, irrelevance and unavailability distinct", () => {
    expect(
      describeClassification({ decision: "abstained", label: null }).kind,
    ).toBe("abstained");
    expect(describeClassification({ status: "ABSTAINED" }).kind).toBe(
      "abstained",
    );
    expect(
      describeClassification({ decision: "classified", label: "irrelevant" })
        .kind,
    ).toBe("irrelevant");
    expect(describeClassification({ label: "relevant" }).description).toMatch(
      /não confirma ocorrência/,
    );
    const missing = describeClassification({});
    expect(missing.kind).toBe("unavailable");
    expect(missing.code).toBeNull();
    const skipped = describeClassification({ status: "SKIPPED" });
    expect(skipped.kind).toBe("unavailable");
    expect(skipped.description).toMatch(/não executada/);
  });
  it("separates skipped, invalid and failed stages without negative meaning", () => {
    expect(describeAgentStatus("SKIPPED").tone).toBe("neutral");
    expect(describeAgentStatus("SKIPPED").description).toMatch(
      /Não é falha operacional/,
    );
    expect(describeAgentStatus("INVALID_RESPONSE").tone).toBe("error");
    expect(describeAgentStatus("OPERATIONAL_ERROR").description).toMatch(
      /Não é um resultado científico negativo/,
    );
    expect(describeAgentStatus("FAILED").description).toMatch(
      /não equivale a resultado científico negativo/,
    );
    expect(describeProcessingStatus("FAILED").description).toMatch(
      /não é resultado científico negativo/,
    );
    expect(describeAgentStatus(undefined)).toMatchObject({
      label: "Estado não informado",
      code: null,
    });
  });
  it("preserves unknown codes instead of guessing a meaning", () => {
    const unknown = describeProcessingStatus("SOMETHING_NEW");
    expect(unknown).toMatchObject({ known: false, code: "SOMETHING_NEW" });
    expect(describeError("NEW_ERROR")).toMatchObject({
      known: false,
      code: "NEW_ERROR",
    });
    expect(describeError(null)).toBeNull();
    expect(describeQualifier("negation", "NEGATED")).toMatchObject({
      known: false,
      code: "NEGATED",
      label: "valor não traduzido",
    });
    expect(describeQualifier("negation", undefined)).toBeNull();
    expect(describeQualifier("uncertainty", "not_detected")?.label).toBe(
      "incerteza não detectada",
    );
  });
  it("never upgrades provenance or scientific evaluation", () => {
    for (const code of ["SIMULATED", "TEST_ONLY/SIMULATED", "TEST_ONLY"]) {
      const value = describeProvenance(code);
      expect(value.label).not.toMatch(/LIVE|real/i);
      expect(value.code).toBe(code);
    }
    expect(describeProvenance("NOT_EXECUTED").label).toBe("Não executado");
    expect(describeProvenance(undefined).code).toBeNull();
    expect(describeScientificEvaluation("NOT_PERFORMED").label).toBe(
      "Avaliação científica não realizada",
    );
  });
  it("distinguishes absent, zero and boolean optional fields", () => {
    expect(listCount(undefined)).toBeUndefined();
    expect(listCount([])).toBe(0);
    expect(formatCount(undefined, "menção", "menções")).toBe("não informado");
    expect(formatCount(0, "menção", "menções")).toBe("0 menções");
    expect(formatCount(1, "menção", "menções")).toBe("1 menção");
    expect(countOrUnknown(undefined)).toBe("não informado");
    expect(countOrUnknown([])).toBe("0");
    expect(formatObserved(undefined, "sim", "não")).toBe("não informado");
    expect(formatObserved(false, "sim", "não")).toBe("não");
    expect(formatObserved(true, "sim", "não")).toBe("sim");
  });
  it("reports review as indicated, not indicated or not observed — never performed", () => {
    expect(a09ReviewStatus({ requires_human_review: true })).toBe("REQUIRED");
    expect(a09ReviewStatus({ requires_human_review: false })).toBe(
      "NOT_INDICATED",
    );
    expect(a09ReviewStatus({})).toBe("NOT_OBSERVED");
  });
  it("shows only identity fields actually returned, literally", () => {
    expect(
      identityFields({
        document_id: "d",
        source_id: "src",
        published_at_raw: "2026-09",
        language: 3,
        event_date: "",
      }),
    ).toEqual([
      { key: "source_id", label: "Fonte", value: "src" },
      {
        key: "published_at_raw",
        label: "Publicação declarada",
        value: "2026-09",
      },
    ]);
  });
  it("summarizes and filters only the loaded items", () => {
    const [item] = s50Overview().items;
    const other = {
      ...item!,
      document_id: "other",
      status: null,
      classification: { decision: "abstained" },
      a09: { score: 2 as const, alert_authorized: false as const },
    };
    const summary = summarizeItems([item!, other]);
    expect(summary.classification).toEqual({
      relevant: 1,
      irrelevant: 0,
      abstained: 1,
      unavailable: 0,
    });
    expect(summary.priority).toEqual({ 0: 0, 1: 0, 2: 1, null: 1 });
    expect(summary.review).toEqual({
      REQUIRED: 1,
      NOT_INDICATED: 0,
      NOT_OBSERVED: 1,
    });
    expect(matchesFilters(other, { ...emptyFilters, query: "OTH" })).toBe(true);
    expect(matchesFilters(item!, { ...emptyFilters, query: "zzz" })).toBe(
      false,
    );
    expect(
      matchesFilters(other, { ...emptyFilters, status: MISSING_STATUS }),
    ).toBe(true);
    expect(
      matchesFilters(item!, { ...emptyFilters, classification: "abstained" }),
    ).toBe(false);
  });
});

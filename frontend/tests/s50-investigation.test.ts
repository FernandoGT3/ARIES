import { describe, expect, it } from "vitest";
import type { S50Document } from "../src/services/s50-contracts";
import {
  a09EvidenceIds,
  buildInvestigation,
  emptyFindingFilters,
  filterFindings,
  findEvidence,
  presentCategories,
  resolveA09,
} from "../src/services/s50-investigation";
import { s50Document } from "./s50-fixtures";

type Doc = S50Document["document"];
const ev = (id: string, fields: Partial<Doc["evidence"][number]>) => ({
  evidence_id: id.repeat(64),
  stage: "extraction" as const,
  kind: "mention",
  ...fields,
});
function doc(
  result: Record<string, unknown> | null,
  evidence: Doc["evidence"] = [],
): Doc {
  const base = s50Document().document;
  base.processing.agents.extraction.result = result;
  base.evidence = evidence;
  return base;
}

describe("UX-02A investigation model", () => {
  it("reads valid mentions and events, preserving order and qualifiers", () => {
    const value = buildInvestigation(
      doc(
        {
          mentions: [
            { mention_id: "m1", category: "resistance", text: "resistant" },
            { mention_id: "m2", category: "microorganism", text: "E. coli" },
          ],
          events: [
            {
              event_id: "e1",
              event_type: "outbreak",
              text: "outbreak may be",
              negation: "not_detected",
              uncertainty: "explicit",
              state: "TEXTUAL_CANDIDATE_NOT_CONFIRMED",
              rule_id: "r1",
            },
          ],
        },
        [
          ev("a", { mention_id: "m1", text: "resistant" }),
          ev("b", { kind: "event_candidate", event_id: "e1" }),
        ],
      ),
    );
    expect(value.mentions.state).toBe("available");
    expect(value.mentions.findings.map((f) => f.id)).toEqual(["m1", "m2"]);
    expect(value.mentions.findings[0]!.link).toEqual({
      status: "linked",
      evidenceId: "a".repeat(64),
    });
    expect(value.mentions.findings[1]!.link.status).toBe("missing");
    const event = value.events.findings[0]!;
    expect(event).toMatchObject({
      eventType: "outbreak",
      uncertainty: "explicit",
      negation: "not_detected",
      ruleId: "r1",
    });
    expect(event.link.status).toBe("linked");
    expect(value.findingsByEvidence.get("b".repeat(64))).toEqual(["event-0"]);
  });
  it("distinguishes absent, empty and malformed lists", () => {
    expect(buildInvestigation(doc({})).mentions.state).toBe("absent");
    expect(buildInvestigation(doc({ mentions: [] })).mentions.state).toBe(
      "empty",
    );
    expect(buildInvestigation(doc({ mentions: "x" })).mentions.state).toBe(
      "invalid",
    );
    const partial = buildInvestigation(
      doc({ mentions: [42, { text: 7 }, {}, { text: "ok" }] }),
    );
    expect(partial.mentions.state).toBe("available");
    expect(partial.mentions.rejected).toBe(3);
    expect(partial.mentions.findings).toHaveLength(1);
    expect(partial.mentions.findings[0]!.index).toBe(3);
    const none = buildInvestigation(doc({ mentions: [1, "a"] }));
    expect(none.mentions.state).toBe("invalid");
    const missing = buildInvestigation(doc(null));
    expect(missing.extractionAvailable).toBe(false);
    expect(missing.mentions.findings).toEqual([]);
  });
  it("never links without explicit identity, by text or by position", () => {
    const value = buildInvestigation(
      doc({ mentions: [{ text: "resistant", category: "resistance" }] }, [
        ev("a", {
          text: "resistant",
          category: "resistance",
          span: { field: "prepared_text", start: 0, end: 9 },
        }),
      ]),
    );
    expect(value.mentions.findings[0]!.link.status).toBe("no_identity");
    expect(value.findingsByEvidence.size).toBe(0);
  });
  it("does not link across finding kinds or other stages", () => {
    const value = buildInvestigation(
      doc({ events: [{ event_id: "x1", text: "t" }] }, [
        ev("a", { kind: "mention", mention_id: "x1" }),
        ev("b", {
          stage: "summarization",
          kind: "event_candidate",
          event_id: "x1",
        }),
      ]),
    );
    expect(value.events.findings[0]!.link.status).toBe("missing");
  });
  it("represents ambiguity instead of choosing a match", () => {
    const ambiguous = buildInvestigation(
      doc({ mentions: [{ mention_id: "m1", text: "a" }] }, [
        ev("a", { mention_id: "m1" }),
        ev("b", { mention_id: "m1" }),
      ]),
    );
    expect(ambiguous.mentions.findings[0]!.link).toEqual({
      status: "ambiguous",
      evidenceIds: ["a".repeat(64), "b".repeat(64)],
    });
    const duplicated = buildInvestigation(
      doc(
        {
          mentions: [
            { mention_id: "m1", text: "a" },
            { mention_id: "m1", text: "b" },
          ],
        },
        [ev("a", { mention_id: "m1" })],
      ),
    );
    expect(
      duplicated.mentions.findings.map((finding) => finding.link.status),
    ).toEqual(["duplicate_identity", "duplicate_identity"]);
  });
  it("does not use rule_id as identity", () => {
    const value = buildInvestigation(
      doc({ mentions: [{ rule_id: "r1", text: "a" }] }, [
        ev("a", { rule_id: "r1" }),
      ]),
    );
    expect(value.mentions.findings[0]!.link.status).toBe("no_identity");
  });
  it("never reports linked when the matched evidence_id is duplicated", () => {
    // Regressão: o mesmo evidence_id em outra linha tornava o vínculo "linked"
    // para uma evidência que findEvidence recusa.
    const value = buildInvestigation(
      doc({ mentions: [{ mention_id: "m1", text: "a" }] }, [
        ev("a", { mention_id: "m1" }),
        ev("a", { kind: "summary_source", stage: "summarization" }),
      ]),
    );
    const finding = value.mentions.findings[0]!;
    expect(finding.link.status).toBe("ambiguous");
    expect(value.findingsByEvidence.size).toBe(0);
    for (const found of value.mentions.findings)
      if (found.link.status === "linked")
        expect(findEvidence(value, found.link.evidenceId)).not.toBeNull();
  });
  it("blocks selection of duplicated evidence identifiers", () => {
    const value = buildInvestigation(
      doc({}, [ev("a", {}), ev("a", { kind: "summary_source" })]),
    );
    expect(findEvidence(value, "a".repeat(64))).toBeNull();
  });
  it("filters findings locally by kind, category, link and qualifiers", () => {
    const value = buildInvestigation(
      doc(
        {
          mentions: [
            { mention_id: "m1", category: "resistance", text: "a" },
            { mention_id: "m2", category: "date", text: "b" },
          ],
          events: [
            { event_id: "e1", text: "c", negation: "explicit" },
            { event_id: "e2", text: "d", negation: "not_detected" },
          ],
        },
        [ev("a", { mention_id: "m1" })],
      ),
    );
    const all = [...value.mentions.findings, ...value.events.findings];
    expect(presentCategories(all)).toEqual(["resistance", "date"]);
    expect(
      filterFindings(all, { ...emptyFindingFilters, kind: "event" }),
    ).toHaveLength(2);
    expect(
      filterFindings(all, { ...emptyFindingFilters, category: "date" })[0]!.id,
    ).toBe("m2");
    expect(
      filterFindings(all, { ...emptyFindingFilters, linkedOnly: true })[0]!.id,
    ).toBe("m1");
    expect(
      filterFindings(all, { ...emptyFindingFilters, qualifiedOnly: true })[0]!
        .id,
    ).toBe("e1");
  });
});

describe("UX-02A A09 reference resolution", () => {
  const investigation = buildInvestigation(
    doc(
      {
        mentions: [{ mention_id: "m1", text: "a" }],
        events: [{ event_id: "e1", text: "b" }],
      },
      [
        ev("a", { mention_id: "m1" }),
        ev("b", { kind: "event_candidate", event_id: "e1" }),
      ],
    ),
  );
  const explanation = (
    references: {
      kind: "mention" | "event";
      id: string;
      evidence_id?: string;
    }[],
    reference_status: "AVAILABLE" | "NOT_AVAILABLE" | "REDACTED" = "AVAILABLE",
  ) => ({
    schema: "s50-a09-explanation-v1" as const,
    eligibility: "ELIGIBLE" as const,
    review_status: "REQUIRED" as const,
    review_performed: "NOT_OBSERVED" as const,
    reference_status,
    assessment_sha256: "9".repeat(64),
    references,
    event_reviews: [],
  });

  it("confirms complete support only when every reference matches", () => {
    const support = resolveA09(
      explanation([
        { kind: "mention", id: "m1", evidence_id: "a".repeat(64) },
        { kind: "event", id: "e1", evidence_id: "b".repeat(64) },
      ]),
      investigation,
    );
    expect(support.status).toBe("complete");
    expect([...a09EvidenceIds(support)]).toHaveLength(2);
  });
  it("keeps partial references even when origin says NOT_AVAILABLE", () => {
    const support = resolveA09(
      explanation(
        [
          { kind: "mention", id: "m1", evidence_id: "a".repeat(64) },
          { kind: "event", id: "e9" },
        ],
        "NOT_AVAILABLE",
      ),
      investigation,
    );
    expect(support.status).toBe("partial");
    expect(support.references.map((ref) => ref.status)).toEqual([
      "available",
      "missing",
    ]);
  });
  it("rejects incompatible, unknown and ambiguous references", () => {
    const support = resolveA09(
      explanation([
        { kind: "event", id: "m1", evidence_id: "a".repeat(64) },
        { kind: "mention", id: "m1", evidence_id: "f".repeat(64) },
        { kind: "event", id: "e1", evidence_id: "b".repeat(64) },
        { kind: "event", id: "e1", evidence_id: "a".repeat(64) },
      ]),
      investigation,
    );
    expect(support.references.map((ref) => ref.status)).toEqual([
      "incompatible",
      "incompatible",
      "ambiguous",
      "ambiguous",
    ]);
    expect(support.status).toBe("none");
  });
  it("treats redaction and absence of explanation distinctly", () => {
    expect(resolveA09(explanation([], "REDACTED"), investigation).status).toBe(
      "redacted",
    );
    expect(resolveA09(undefined, investigation).status).toBe("not_observed");
    expect(resolveA09(explanation([]), investigation).status).toBe("none");
  });
});

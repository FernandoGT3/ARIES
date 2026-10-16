import { describe, expect, it } from "vitest";
import {
  documentSchema,
  overviewSchema,
  safeUrl,
  spanSchema,
} from "../src/services/contracts";
import { document, item, overview } from "./fixtures";
import { filterDocuments } from "../src/features/Documents";

describe("S38 presentation boundary", () => {
  it("accepts consumed projections for both kinds", () => {
    expect(overviewSchema.parse(overview()).items).toHaveLength(1);
    expect(
      overviewSchema.parse(
        overview([item({ query_identity: "fixture-001" })], "HISTORICAL_S35"),
      ).bundle_kind,
    ).toBe("HISTORICAL_S35");
    expect(documentSchema.parse(document()).analysis.document_version).toBe(
      "test-v1",
    );
  });
  it("keeps null distinct from zero and abstention from failure", () => {
    const data = overview([
      item({
        prepared_id: null,
        score: null,
        label: null,
        classification_decision: "abstained",
      }),
    ]);
    const parsed = overviewSchema.parse(data);
    expect(parsed.items[0]?.score).toBeNull();
    expect(parsed.items[0]?.prepared_id).toBeNull();
    expect(parsed.items[0]?.classification_decision).toBe("abstained");
    expect(
      overviewSchema.parse(overview([item({ score: 0 })])).items[0]?.score,
    ).toBe(0);
  });
  it.each(["presentation_version", "bundle_kind", "summary", "items"])(
    "rejects missing %s",
    (key) => {
      const data: Record<string, unknown> = { ...overview() };
      delete data[key];
      expect(overviewSchema.safeParse(data).success).toBe(false);
    },
  );
  it("rejects duplicate identities and preserves same document in different versions", () => {
    expect(overviewSchema.safeParse(overview([item(), item()])).success).toBe(
      false,
    );
    expect(
      overviewSchema.parse(
        overview([
          item(),
          item({
            query_identity: "selection-v2",
            selection_key: "selection-v2",
            document_version: "v2",
          }),
        ]),
      ).items,
    ).toHaveLength(2);
  });
  it("rejects mismatched or absent selection_key", () => {
    expect(
      overviewSchema.safeParse(overview([item({ selection_key: undefined })]))
        .success,
    ).toBe(false);
  });
  it("does not fill missing aggregate counts with zero", () => {
    const data = overview();
    delete data.summary.mentions;
    expect(overviewSchema.parse(data).summary.mentions).toBeUndefined();
  });
  it("rejects a succeeded stage without result; supports failed pre-preparation", () => {
    const data = document();
    data.analysis.stages.preparation.result = null;
    expect(documentSchema.safeParse(data).success).toBe(false);
    data.analysis.prepared_id = null;
    for (const s of Object.values(data.analysis.stages)) {
      s.result = null;
      s.status = "SKIPPED";
    }
    data.analysis.stages.preparation.status = "FAILED";
    expect(documentSchema.parse(data).analysis.prepared_id).toBeNull();
  });
  it("checks half-open nonnegative spans", () => {
    expect(
      spanSchema.safeParse({ field: "prepared_text", start: 2, end: 2 })
        .success,
    ).toBe(false);
    expect(
      spanSchema.safeParse({ field: "title", start: 0, end: 1 }).success,
    ).toBe(false);
  });
  it.each([
    "javascript:alert(1)",
    "data:text/html,test",
    "https://user:secret@example.invalid",
    "https://example.invalid/\nsecret",
    "//example.invalid",
  ])("blocks unsafe URL %s", (value) => {
    expect(safeUrl(value)).toBeNull();
  });
  it("allows explicit safe http(s)", () => {
    expect(safeUrl("https://example.invalid/test")).toBe(
      "https://example.invalid/test",
    );
  });
  it("filters search, source, abstention and unavailable without merging versions", () => {
    const items = [
      item(),
      item({
        query_identity: "b",
        classification_decision: "abstained",
        label: null,
      }),
      item({ query_identity: "c", classification_decision: null, label: null }),
    ];
    expect(filterDocuments(items, "AUTORAL", "", "")).toHaveLength(3);
    expect(filterDocuments(items, "", "abstained", "")).toHaveLength(1);
    expect(filterDocuments(items, "", "unavailable", "")).toHaveLength(1);
    expect(filterDocuments(items, "", "", "other")).toHaveLength(0);
  });
});

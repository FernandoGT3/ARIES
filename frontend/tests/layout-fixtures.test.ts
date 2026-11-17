import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import type { ZodType } from "zod";
import { documentSchema, overviewSchema } from "../src/services/contracts";
import {
  s50DocumentSchema,
  s50OverviewSchema,
} from "../src/services/s50-contracts";
import {
  s51C1v2DocumentSchema,
  s51C1v3DocumentSchema,
  s51C1v3OverviewSchema,
  s51C1v2OverviewSchema,
  s51ComparisonSchema,
  s51DocumentSchema,
  s51OverviewSchema,
} from "../src/services/s51-contracts";

/**
 * As respostas autorais usadas por `npm run test:layout` seguem os contratos
 * S38 e S50-A validados pela aplicação; se divergirem, o layout medido não
 * representa telas reais.
 */
const recorded: Record<string, unknown> = JSON.parse(
  readFileSync(resolve(__dirname, "layout/fixture-api.json"), "utf8"),
);
const schemas: [string, ZodType][] = [
  ["/api/overview?", overviewSchema],
  ["/api/document?", documentSchema],
  ["/api/s50/overview?", s50OverviewSchema],
  ["/api/s50/document?", s50DocumentSchema],
  ["/api/s51/overview?condition=C1-v2", s51C1v2OverviewSchema],
  ["/api/s51/overview?condition=C1-v3", s51C1v3OverviewSchema],
  ["/api/s51/document?condition=C1-v3", s51C1v3DocumentSchema],
  ["/api/s51/document?condition=C1-v2", s51C1v2DocumentSchema],
  ["/api/s51/overview?", s51OverviewSchema],
  ["/api/s51/document?", s51DocumentSchema],
  ["/api/s51/comparison?", s51ComparisonSchema],
];

describe("UX-05 layout fixtures", () => {
  it("cover the eleven consulted endpoints", () => {
    for (const [prefix] of schemas)
      expect(Object.keys(recorded).some((key) => key.startsWith(prefix))).toBe(
        true,
      );
  });
  it.each(Object.entries(recorded))("%s matches its contract", (key, body) => {
    const schema = schemas.find(([prefix]) => key.startsWith(prefix))?.[1];
    expect(schema).toBeDefined();
    expect(() => schema!.parse(body)).not.toThrow();
  });
});

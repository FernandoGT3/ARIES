import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { z } from "zod";
import { A09Consultative } from "../src/features/A09Consultative";
import {
  s50DocumentSchema,
  type S50Document,
} from "../src/services/s50-contracts";
import { s50Document } from "./s50-fixtures";

afterEach(cleanup);
describe("A09 consultative explanation", () => {
  it.each([0, 1, 2] as const)(
    "preserves ordinal %s and never authorizes an alert",
    (score) => {
      render(
        <A09Consultative
          value={{
            score,
            alert_authorized: false,
            state: "S34_COMPATIBLE",
            requires_human_review: score > 0,
          }}
          explanation={{
            schema: "s50-a09-explanation-v1",
            eligibility: "ELIGIBLE",
            review_status: score > 0 ? "REQUIRED" : "NOT_INDICATED",
            review_performed: "NOT_OBSERVED",
            reference_status: "NOT_AVAILABLE",
            assessment_sha256: "9".repeat(64),
            references: [],
            event_reviews: [],
          }}
        />,
      );
      expect(
        screen.getByText(new RegExp(`Prioridade de revisão: ${score}`)),
      ).toBeTruthy();
      expect(screen.getByText("Alertas desabilitados")).toBeTruthy();
      expect(screen.getByText(/Revisão realizada: não observada/)).toBeTruthy();
      expect(screen.queryByRole("button")).toBeNull();
    },
  );
  it.each([
    ["NEEDS_HUMAN_REVIEW", "Política experimental não validada"],
    ["ABSTAINED", "Classificação abstida"],
    ["NOT_RELEVANT", "Documento classificado como irrelevante"],
    ["INCOMPLETE", "Etapas necessárias incompletas"],
    ["PROCESSING_ERROR", "Falha de processamento"],
  ])("explains %s without replacing absence by zero", (state, label) => {
    render(
      <A09Consultative
        value={{ score: null, alert_authorized: false, state }}
      />,
    );
    expect(screen.getByText(`Prioridade indisponível: ${label}`)).toBeTruthy();
    expect(screen.queryByText(/Prioridade de revisão: 0/)).toBeNull();
  });
  it("shows only existing evidence links and exclusions, respecting redaction", () => {
    const value = s50Document().document.processing.a09;
    let explanation: NonNullable<
      S50Document["document"]["processing"]["a09_explanation"]
    > = {
      schema: "s50-a09-explanation-v1",
      eligibility: "ELIGIBLE",
      review_status: "REQUIRED",
      review_performed: "NOT_OBSERVED",
      reference_status: "AVAILABLE",
      references: [
        { kind: "mention", id: "m1", evidence_id: "3".repeat(64) },
        { kind: "event", id: "missing" },
      ],
      event_reviews: [
        {
          event_id: "e1",
          reason_code: "NEGATED_EVENT",
          negation: "explicit",
          uncertainty: "not_detected",
        },
        {
          event_id: "e2",
          reason_code: "UNCERTAIN_EVENT",
          negation: "not_detected",
          uncertainty: "explicit",
        },
      ],
    };
    const view = render(
      <A09Consultative value={value} explanation={explanation} />,
    );
    expect(screen.getByRole("link").getAttribute("href")).toBe(
      `#evidence-${"3".repeat(64)}`,
    );
    expect(screen.getByText(/referência literal indisponível/)).toBeTruthy();
    expect(screen.getByText(/Evento candidato negado/)).toBeTruthy();
    expect(screen.getByText(/Evento candidato incerto/)).toBeTruthy();
    explanation = {
      ...explanation,
      reference_status: "REDACTED",
      references: [],
      event_reviews: [],
    };
    view.rerender(<A09Consultative value={value} explanation={explanation} />);
    expect(screen.queryByRole("link")).toBeNull();
    expect(screen.getByText(/Referências redigidas/)).toBeTruthy();
  });
  it("accepts previous presentations but rejects alerts and extra explanation fields", () => {
    const fixture = s50Document();
    expect(s50DocumentSchema.safeParse(fixture).success).toBe(true);
    expect(
      s50DocumentSchema.safeParse({
        ...fixture,
        document: {
          ...fixture.document,
          processing: {
            ...fixture.document.processing,
            a09: { score: 1, alert_authorized: true },
          },
        },
      }).success,
    ).toBe(false);
    fixture.document.processing.a09_explanation = {
      schema: "s50-a09-explanation-v1",
      eligibility: "NOT_ELIGIBLE",
      review_status: "REQUIRED",
      review_performed: "NOT_OBSERVED",
      reference_status: "NOT_AVAILABLE",
      references: [],
      event_reviews: [],
    };
    expect(s50DocumentSchema.safeParse(fixture).success).toBe(true);
    Object.assign(fixture.document.processing.a09_explanation, {
      prompt: "forbidden",
    });
    expect(s50DocumentSchema.safeParse(fixture).success).toBe(false);
  });
  it("keeps the strict published A09 object compatible with the new sibling", () => {
    const legacyA09 = z
      .object({
        score: z.union([z.literal(0), z.literal(1), z.literal(2)]).nullable(),
        alert_authorized: z.literal(false),
        state: z.string().optional(),
        method: z.string().optional(),
        version: z.string().optional(),
        requires_human_review: z.boolean().optional(),
        reason: z.string().optional(),
        decision: z.record(z.string(), z.unknown()).optional(),
        limitations: z.array(z.string()).optional(),
      })
      .strict();
    const fixture = s50Document();
    fixture.document.processing.a09_explanation = {
      schema: "s50-a09-explanation-v1",
      eligibility: "NOT_ELIGIBLE",
      review_status: "REQUIRED",
      review_performed: "NOT_OBSERVED",
      reference_status: "NOT_AVAILABLE",
      references: [],
      event_reviews: [],
    };
    expect(legacyA09.safeParse(fixture.document.processing.a09).success).toBe(
      true,
    );
    const parsedByPublishedClient = z
      .object({ a09: legacyA09 })
      .parse(fixture.document.processing);
    expect("a09_explanation" in parsedByPublishedClient).toBe(false);
    expect(s50DocumentSchema.safeParse(fixture).success).toBe(true);
  });
});

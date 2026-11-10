import { describe, expect, it } from "vitest";
import {
  canResend,
  canonical,
  classifyPost,
  decisionOptions,
  describeDecision,
  describeEventProvenance,
  describeRejection,
  errorCode,
  findAttempt,
  historyEntries,
  initialReview,
  predecessor,
  reconcileDecision,
  requestBody,
  reviewReducer,
  ticketExpiry,
  validateDraft,
  type Attempt,
  type FeedbackContext,
  type FeedbackEvent,
  type ReviewState,
} from "../src/services/s50-feedback";
import { s50Document } from "./s50-fixtures";

const H = (c: string) => c.repeat(64);
const event = (
  hash: string,
  extra: Partial<FeedbackEvent> = {},
): FeedbackEvent => ({
  event_sha256: H(hash),
  operator: "OP",
  created_at: "2026-11-06T12:00:00+00:00",
  decision: "INCONCLUSIVE",
  rationale: "r",
  provenance: "TEST_ONLY",
  alert_authorized: false,
  ...extra,
});
const context = (extra: Partial<FeedbackContext> = {}): FeedbackContext => ({
  operator: "OP",
  ticket: { expires: 2_000_000_000 },
  signature: "sig",
  history: [],
  decisions: [
    "PERTINENT",
    "NOT_PERTINENT",
    "INCONCLUSIVE",
    "INVESTIGATE",
    "CONTEST",
  ],
  alert_authorized: false,
  view: s50Document(),
  ...extra,
});
const attempt: Attempt = {
  binding: canonical(undefined),
  requestId: "req-0000000000000001",
  decision: "PERTINENT",
  rationale: "Motivo",
  evidenceIds: [],
  supersedes: null,
};
function ready(ctx = context()): ReviewState {
  let state = reviewReducer(initialReview("req-new"), { type: "AUTH_START" });
  state = reviewReducer(state, { type: "AUTH_OK", context: ctx });
  return state;
}
const submitting = (ctx = context()) =>
  reviewReducer(ready(ctx), { type: "SUBMIT_START", attempt });
const done = (
  state: ReviewState,
  outcome: Parameters<typeof reviewReducer>[1] & { type: "SUBMIT_DONE" },
) => reviewReducer(state, outcome);

describe("UX-04A decisions", () => {
  it("translates every known decision and keeps the code", () => {
    for (const code of [
      "PERTINENT",
      "NOT_PERTINENT",
      "INCONCLUSIVE",
      "INVESTIGATE",
      "CONTEST",
    ]) {
      const value = describeDecision(code);
      expect(value).toMatchObject({ code, known: true });
      expect(value.label).not.toBe(code);
    }
    expect(describeDecision("NEW_CODE")).toMatchObject({
      code: "NEW_CODE",
      known: false,
    });
  });
  it("offers only authorized decisions and reconciles the choice", () => {
    expect(
      decisionOptions(["CONTEST", "CONTEST", "PERTINENT"]).map((o) => o.code),
    ).toEqual(["CONTEST", "PERTINENT"]);
    expect(decisionOptions([])).toEqual([]);
    expect(reconcileDecision("CONTEST", ["CONTEST", "PERTINENT"])).toBe(
      "CONTEST",
    );
    expect(
      reconcileDecision("CONTEST", ["PERTINENT", "INCONCLUSIVE"]),
    ).toBeNull();
    expect(reconcileDecision(null, ["INCONCLUSIVE"])).toBe("INCONCLUSIVE");
    expect(reconcileDecision("CONTEST", [])).toBeNull();
  });
});

describe("UX-04A local validation mirrors the server rules", () => {
  const ok = { decision: "PERTINENT", rationale: "texto", evidence: [] };
  const all = context().decisions;
  it("requires an authorized decision", () => {
    expect(validateDraft({ ...ok, decision: null }, all, []).decision).toMatch(
      /Escolha/,
    );
    expect(validateDraft(ok, ["CONTEST"], []).decision).toMatch(
      /não está autorizada/,
    );
    expect(validateDraft(ok, [], []).decision).toMatch(/nenhuma decisão/);
  });
  it("rejects empty, whitespace, control characters and over-limit text", () => {
    expect(
      validateDraft({ ...ok, rationale: "" }, all, []).rationale,
    ).toBeTruthy();
    expect(
      validateDraft({ ...ok, rationale: "   " }, all, []).rationale,
    ).toBeTruthy();
    expect(
      validateDraft({ ...ok, rationale: "a\nb" }, all, []).rationale,
    ).toMatch(/quebras de linha/);
    expect(
      validateDraft({ ...ok, rationale: "a​b" }, all, []).rationale,
    ).toBeTruthy();
    // Limite em pontos de código (Python len): 2000 emojis cabem.
    expect(
      validateDraft({ ...ok, rationale: "😀".repeat(2000) }, all, []).rationale,
    ).toBeUndefined();
    expect(
      validateDraft({ ...ok, rationale: "a".repeat(2001) }, all, []).rationale,
    ).toMatch(/2000/);
  });
  it("rejects evidence outside the permitted view", () => {
    expect(
      validateDraft({ ...ok, evidence: [H("a")] }, all, [H("b")]).evidence,
    ).toBeTruthy();
    expect(validateDraft({ ...ok, evidence: [H("b")] }, all, [H("b")])).toEqual(
      {},
    );
  });
});

describe("UX-04A request contract and responses", () => {
  it("serializes exactly the seven contract fields", () => {
    const body = JSON.parse(requestBody(context(), attempt));
    expect(Object.keys(body).sort()).toEqual(
      [
        "decision",
        "evidence_ids",
        "rationale",
        "request_id",
        "signature",
        "supersedes",
        "ticket",
      ].sort(),
    );
    expect(body.operator).toBeUndefined();
  });
  it("reads predecessor and ticket expiry without inventing them", () => {
    expect(predecessor(context())).toBeNull();
    expect(predecessor(context({ history: [event("a"), event("b")] }))).toBe(
      H("b"),
    );
    expect(ticketExpiry(context())).toBe(2_000_000_000);
    expect(ticketExpiry(context({ ticket: {} }))).toBeNull();
  });
  it("keeps only sanitized S50B codes", () => {
    expect(errorCode({ error: "S50B_TICKET" })).toBe("S50B_TICKET");
    expect(errorCode({ error: "/private/path leaked" })).toBeNull();
    expect(errorCode("S50B_TICKET")).toBeNull();
    expect(describeRejection("S50B_TICKET").title).toMatch(/Ticket/);
    expect(describeRejection("S50B_SOMETHING").message).toMatch(
      /sem um motivo/,
    );
  });
  it("classifies POST outcomes conservatively", () => {
    const confirmed = event("e", {
      decision: "PERTINENT",
      rationale: "Motivo",
      request_id: attempt.requestId,
    });
    expect(classifyPost(null, attempt, "OP").kind).toBe("uncertain");
    expect(
      classifyPost({ ok: true, status: 200, body: confirmed }, attempt, "OP")
        .kind,
    ).toBe("confirmed");
    expect(
      classifyPost({ ok: true, status: 200, body: {} }, attempt, "OP").kind,
    ).toBe("uncertain");
    expect(
      classifyPost(
        {
          ok: true,
          status: 200,
          body: { ...confirmed, request_id: "other-request-id-1" },
        },
        attempt,
        "OP",
      ).kind,
    ).toBe("uncertain");
    expect(
      classifyPost(
        { ok: false, status: 409, body: { error: "S50B_STALE" } },
        attempt,
        "OP",
      ),
    ).toEqual({
      kind: "rejected",
      code: "S50B_STALE",
    });
    expect(
      classifyPost(
        { ok: false, status: 403, body: { error: "S50B_UNAUTHENTICATED" } },
        attempt,
        "OP",
      ).kind,
    ).toBe("rejected");
    expect(
      classifyPost({ ok: false, status: 409, body: "x" }, attempt, "OP").kind,
    ).toBe("uncertain");
    expect(
      classifyPost(
        { ok: false, status: 502, body: { error: "S50B_X" } },
        attempt,
        "OP",
      ).kind,
    ).toBe("uncertain");
  });
  it("finds the attempt in history only by operator and request_id", () => {
    const mine = event("a", { request_id: attempt.requestId });
    expect(findAttempt(context({ history: [mine] }), attempt)).toBe(mine);
    expect(
      findAttempt(context({ history: [{ ...mine, operator: "X" }] }), attempt),
    ).toBeNull();
    expect(
      findAttempt(
        context({ history: [event("b", { rationale: "Motivo" })] }),
        attempt,
      ),
    ).toBeNull();
  });
});

describe("UX-04A review lifecycle", () => {
  it("authenticates, ignores late or out-of-phase actions and signs out", () => {
    const start = initialReview("req-1");
    expect(reviewReducer(start, { type: "AUTH_OK", context: context() })).toBe(
      start,
    );
    const state = ready();
    expect(state.phase).toBe("ready");
    expect(
      reviewReducer(state, { type: "VERIFY_DONE", context: context() }),
    ).toBe(state);
    const out = reviewReducer(state, { type: "SIGN_OUT", requestId: "req-2" });
    expect(out).toEqual(initialReview("req-2"));
  });
  it("confirms, clears the draft and rotates the request id", () => {
    const state = done(submitting(), {
      type: "SUBMIT_DONE",
      outcome: { kind: "confirmed", event: event("e") },
      requestId: "req-next",
    });
    expect(state).toMatchObject({
      phase: "confirmed",
      attempt: null,
      nextRequestId: "req-next",
      historyStale: false,
    });
    const stale = reviewReducer(state, {
      type: "HISTORY_FAIL",
      notice: describeRejection(null),
    });
    expect(stale.phase).toBe("confirmed");
    expect(stale.historyStale).toBe(true);
    expect(stale.confirmed?.event_sha256).toBe(H("e"));
  });
  it("freezes the attempt while uncertain and ignores draft edits", () => {
    const state = done(submitting(), {
      type: "SUBMIT_DONE",
      outcome: { kind: "uncertain", reason: "x" },
      requestId: "req-unused",
    });
    expect(state.phase).toBe("uncertain");
    expect(state.attempt).toBe(attempt);
    expect(
      reviewReducer(state, { type: "DRAFT", draft: { rationale: "outro" } }),
    ).toBe(state);
    const resend = reviewReducer(state, {
      type: "SUBMIT_START",
      attempt: state.attempt!,
    });
    expect(resend.attempt?.requestId).toBe(attempt.requestId);
  });
  it("returns a first-try rejection to an editable draft with a new id", () => {
    const state = done(submitting(), {
      type: "SUBMIT_DONE",
      outcome: { kind: "rejected", code: "S50B_REVISION_CONFLICT" },
      requestId: "req-next",
    });
    expect(state).toMatchObject({
      phase: "ready",
      attempt: null,
      nextRequestId: "req-next",
    });
    expect(state.draft.rationale).toBe("Motivo");
    expect(state.notice?.code).toBe("S50B_REVISION_CONFLICT");
  });
  it("keeps the uncertainty when a resend is rejected before the idempotency lookup", () => {
    let state = done(submitting(), {
      type: "SUBMIT_DONE",
      outcome: { kind: "uncertain", reason: "x" },
      requestId: "unused",
    });
    state = reviewReducer(state, {
      type: "SUBMIT_START",
      attempt: state.attempt!,
    });
    const ticket = done(state, {
      type: "SUBMIT_DONE",
      outcome: { kind: "rejected", code: "S50B_TICKET" },
      requestId: "unused",
    });
    expect(ticket.phase).toBe("uncertain");
    expect(ticket.notice?.message).toMatch(/continua desconhecido/);
    const conflict = done(state, {
      type: "SUBMIT_DONE",
      outcome: { kind: "rejected", code: "S50B_REVISION_CONFLICT" },
      requestId: "req-next",
    });
    expect(conflict.phase).toBe("ready");
  });
  it("resolves uncertainty from history: found confirms, absent allows resend", () => {
    const uncertain = done(submitting(), {
      type: "SUBMIT_DONE",
      outcome: { kind: "uncertain", reason: "x" },
      requestId: "unused",
    });
    const verifying = reviewReducer(uncertain, { type: "VERIFY_START" });
    const found = reviewReducer(verifying, {
      type: "VERIFY_DONE",
      // O evento precisa corresponder à tentativa inteira, não só ao request_id.
      context: context({
        history: [
          event("f", {
            request_id: attempt.requestId,
            decision: attempt.decision,
            rationale: attempt.rationale,
          }),
        ],
      }),
    });
    expect(found.phase).toBe("confirmed");
    expect(found.confirmed?.event_sha256).toBe(H("f"));
    const absent = reviewReducer(verifying, {
      type: "VERIFY_DONE",
      context: context(),
    });
    expect(absent).toMatchObject({ phase: "uncertain", verifiedAbsent: true });
    expect(absent.attempt).toBe(attempt);
  });
});

describe("UX-04C history", () => {
  it("labels initial records, corrections and dangling predecessors", () => {
    const entries = historyEntries([
      event("a", { supersedes: null }),
      event("b", { supersedes: H("a") }),
      event("c", { supersedes: H("9") }),
    ]);
    expect(
      entries.map((e) => [e.index, e.corrects, e.dangling, e.current]),
    ).toEqual([
      [1, null, false, false],
      [2, 1, false, false],
      [3, null, true, true],
    ]);
  });
  it("never upgrades TEST_ONLY or HUMAN_FEEDBACK provenance", () => {
    expect(describeEventProvenance("TEST_ONLY").label).toMatch(/teste/);
    expect(describeEventProvenance("HUMAN_FEEDBACK").description).toMatch(
      /não é certificação/,
    );
  });
});

describe("UX-04 closing review regressions", () => {
  const bound = (binding: unknown, extra: Partial<FeedbackContext> = {}) =>
    context({ ticket: { expires: 2_000_000_000, binding }, ...extra });
  const frozen: Attempt = { ...attempt, binding: canonical({ q: "doc-1" }) };
  const persisted = event("e", {
    decision: frozen.decision,
    rationale: frozen.rationale,
    request_id: frozen.requestId,
    evidence_ids: [],
    supersedes: null,
  });

  it("treats generic storage failures and unknown codes as uncertain", () => {
    for (const code of [
      "S50B_VALIDATION_OR_STORAGE_FAILED",
      "S50B_FUTURE_CODE",
    ])
      expect(
        classifyPost(
          { ok: false, status: 409, body: { error: code } },
          frozen,
          "OP",
        ),
      ).toMatchObject({ kind: "uncertain", code });
    for (const [status, code] of [
      [403, "S50B_DISABLED_OR_ORIGIN"],
      [403, "S50B_UNAUTHENTICATED"],
      [409, "S50B_TICKET"],
      [409, "S50B_REVISION_CONFLICT"],
    ] as const)
      expect(
        classifyPost({ ok: false, status, body: { error: code } }, frozen, "OP")
          .kind,
      ).toBe("rejected");
  });
  it("confirms only a response that matches the whole attempt", () => {
    const check = (body: unknown, operator = "OP") =>
      classifyPost({ ok: true, status: 200, body }, frozen, operator).kind;
    expect(check(persisted)).toBe("confirmed");
    expect(check(persisted, "OTHER")).toBe("uncertain");
    expect(check({ ...persisted, request_id: undefined })).toBe("uncertain");
    expect(check({ ...persisted, evidence_ids: [H("a")] })).toBe("uncertain");
    expect(check({ ...persisted, supersedes: H("b") })).toBe("uncertain");
    expect(check({ ...persisted, alert_authorized: true })).toBe("uncertain");
  });
  it("keeps corrections blocked until the refreshed history holds the record", () => {
    let state = reviewReducer(ready(bound({ q: "doc-1" })), {
      type: "SUBMIT_START",
      attempt: frozen,
    });
    state = reviewReducer(state, {
      type: "SUBMIT_DONE",
      outcome: { kind: "confirmed", event: persisted },
      requestId: "req-next",
    });
    expect(state.historySynced).toBe(false);
    expect(reviewReducer(state, { type: "NEW_REVIEW", requestId: "x" })).toBe(
      state,
    );
    const without = reviewReducer(state, {
      type: "HISTORY_OK",
      context: bound({ q: "doc-1" }),
    });
    expect(without.historySynced).toBe(false);
    expect(without.historyStale).toBe(true);
    expect(reviewReducer(without, { type: "NEW_REVIEW", requestId: "x" })).toBe(
      without,
    );
    const synced = reviewReducer(state, {
      type: "HISTORY_OK",
      context: bound({ q: "doc-1" }, { history: [persisted] }),
    });
    expect(synced.historySynced).toBe(true);
    const next = reviewReducer(synced, {
      type: "NEW_REVIEW",
      requestId: "req-3",
    });
    expect(next.phase).toBe("ready");
    expect(predecessor(next.context!)).toBe(persisted.event_sha256);
  });
  it("refuses to resend when the renewed ticket carries another binding", () => {
    let state = reviewReducer(ready(bound({ q: "doc-1" })), {
      type: "SUBMIT_START",
      attempt: frozen,
    });
    state = reviewReducer(state, {
      type: "SUBMIT_DONE",
      outcome: { kind: "uncertain", reason: "x" },
      requestId: "unused",
    });
    const same = reviewReducer(reviewReducer(state, { type: "VERIFY_START" }), {
      type: "VERIFY_DONE",
      context: bound({ q: "doc-1" }),
    });
    expect(canResend(same)).toBe(true);
    const changed = reviewReducer(
      reviewReducer(state, { type: "VERIFY_START" }),
      {
        type: "VERIFY_DONE",
        context: bound({ q: "doc-1", result: "changed" }),
      },
    );
    expect(changed.phase).toBe("uncertain");
    expect(canResend(changed)).toBe(false);
    expect(changed.notice?.title).toMatch(/Vínculo/);
    expect(
      reviewReducer(changed, { type: "SUBMIT_START", attempt: frozen }),
    ).toBe(changed);
  });
  it("does not confirm a history event that shares the id but not the content", () => {
    let state = reviewReducer(ready(bound({ q: "doc-1" })), {
      type: "SUBMIT_START",
      attempt: frozen,
    });
    state = reviewReducer(state, {
      type: "SUBMIT_DONE",
      outcome: { kind: "uncertain", reason: "x" },
      requestId: "unused",
    });
    const verified = reviewReducer(
      reviewReducer(state, { type: "VERIFY_START" }),
      {
        type: "VERIFY_DONE",
        context: bound(
          { q: "doc-1" },
          { history: [{ ...persisted, rationale: "outro" }] },
        ),
      },
    );
    expect(verified.phase).toBe("uncertain");
    expect(canResend(verified)).toBe(false);
  });
});

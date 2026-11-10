import { describe, expect, it } from "vitest";
import type { S50Document } from "../src/services/s50-contracts";
import {
  buildRagInvestigation,
  emptyRagFilters,
  filterRagItems,
  hitObservations,
  ragItems,
  shortId,
} from "../src/services/s50-rag-investigation";

type Rag = S50Document["document"]["rag"];
const H = (c: string) => c.repeat(64);
function rag(partial: Partial<Rag>): Rag {
  return { hits: [], agents: {}, ...partial };
}
const hit = (chunk_id: string, extra: Partial<Rag["hits"][number]> = {}) => ({
  chunk_id,
  content_sha256: H("5"),
  rank: 1,
  score: 0.5,
  ...extra,
});

describe("UX-03A RAG investigation model", () => {
  it("preserves hit metadata and order, flagging missing and duplicate ids", () => {
    const value = buildRagInvestigation(
      rag({
        hits: [
          hit("c1", { rank: 2, score: 0.9, prepared_id: "p1" }),
          { rank: 3 },
          hit("c2"),
          hit("c2"),
        ],
      }),
    );
    expect(value.hits.map((h) => h.status)).toEqual([
      "unique",
      "no_identity",
      "duplicate",
      "duplicate",
    ]);
    expect(value.hits[0]).toMatchObject({
      chunkId: "c1",
      preparedId: "p1",
      rank: 2,
      score: 0.9,
    });
    expect(value.hits[1]).toMatchObject({ chunkId: null, score: null });
  });
  it("links an object reference through the declared id = chunk_id rule", () => {
    const value = buildRagInvestigation(
      rag({
        hits: [hit(H("a"))],
        agents: {
          classification: {
            included: [{ id: H("a"), sha256: H("b") }],
            cited: [{ id: H("a"), sha256: H("b") }],
          },
        },
      }),
    );
    const [included] = value.agents[0]!.lists.included.refs;
    expect(included!.identity).toEqual({
      kind: "chunk",
      value: H("a"),
      via: "id",
    });
    expect(included!.link).toEqual({ status: "linked", hitKey: "hit-0" });
    const observed = hitObservations(value, "hit-0").get("classification");
    expect([...observed!]).toEqual(["included", "cited"]);
    expect(value.unmatched).toEqual([]);
  });
  it("keeps string references uncorrelated even when values coincide", () => {
    const value = buildRagInvestigation(
      rag({
        hits: [hit("c1")],
        agents: { extraction: { included: ["c1"] } },
      }),
    );
    const ref = value.agents[1]!.lists.included.refs[0]!;
    expect(ref.form).toBe("string");
    expect(ref.link.status).toBe("no_identity");
    expect(value.refsByHit.size).toBe(0);
  });
  it("never links by sha256, content hash, rank or score", () => {
    const value = buildRagInvestigation(
      rag({
        hits: [hit("c1", { content_sha256: H("5"), rank: 1, score: 0.5 })],
        agents: {
          classification: {
            included: [
              { sha256: H("5") },
              { content_sha256: H("5") },
              { rank: 1, score: 0.5 },
            ],
          },
        },
      }),
    );
    expect(
      value.agents[0]!.lists.included.refs.map((ref) => ref.link.status),
    ).toEqual(["no_identity", "no_identity", "no_identity"]);
  });
  it("marks missing, ambiguous and incompatible links without choosing", () => {
    const value = buildRagInvestigation(
      rag({
        hits: [
          hit("c1"),
          hit("c2"),
          hit("c2"),
          hit("c3", { prepared_id: "p" }),
        ],
        agents: {
          summarization: {
            included: [
              { id: "c9" },
              { id: "c2" },
              { id: "c3", prepared_id: "other" },
              { id: "c1", chunk_id: "c3" },
              { chunk_id: "c1", content_sha256: H("6") },
            ],
          },
        },
      }),
    );
    const links = value.agents[2]!.lists.included.refs.map((ref) => ref.link);
    expect(links[0]).toEqual({ status: "missing" });
    expect(links[1]).toEqual({
      status: "ambiguous",
      hitKeys: ["hit-1", "hit-2"],
    });
    expect(links[2]!.status).toBe("incompatible");
    expect(links[3]!.status).toBe("incompatible");
    expect(links[4]!.status).toBe("incompatible");
    expect(value.unmatched).toHaveLength(5);
  });
  it("flags duplicated references but keeps every record", () => {
    const value = buildRagInvestigation(
      rag({
        hits: [hit("c1")],
        agents: {
          classification: { included: [{ id: "c1" }, { id: "c1" }] },
        },
      }),
    );
    const refs = value.agents[0]!.lists.included.refs;
    expect(refs).toHaveLength(2);
    expect(refs.every((ref) => ref.duplicate)).toBe(true);
    expect(value.refsByHit.get("hit-0")).toHaveLength(2);
  });
  it("downgrades links whose sha256 diverges for the same chunk", () => {
    const value = buildRagInvestigation(
      rag({
        hits: [hit("c1")],
        agents: {
          classification: { included: [{ id: "c1", sha256: H("a") }] },
          extraction: { included: [{ id: "c1", sha256: H("b") }] },
        },
      }),
    );
    expect(
      value.agents
        .slice(0, 2)
        .map((agent) => agent.lists.included.refs[0]!.link.status),
    ).toEqual(["incompatible", "incompatible"]);
  });
  it("distinguishes absent agent, absent list and empty list", () => {
    const value = buildRagInvestigation(
      rag({ agents: { classification: { included: [], sent: [] } } }),
    );
    const [a05, a06] = value.agents;
    expect(a05!.observed).toBe(true);
    expect(a05!.lists.included.state).toBe("empty");
    expect(a05!.lists.cited.state).toBe("absent");
    expect(a06!.observed).toBe(false);
    expect(a06!.lists.included.state).toBe("absent");
  });
  it("keeps consumption and contract validation tri-state at agent level", () => {
    const value = buildRagInvestigation(
      rag({
        hits: [hit("c1")],
        agents: {
          classification: {
            included: [{ id: "c1" }],
            retrieval_consumed: true,
            contract_validated: false,
          },
          extraction: { retrieval_consumed: false },
          summarization: {},
        },
      }),
    );
    expect(value.agents.map((a) => a.consumed)).toEqual([
      true,
      false,
      undefined,
    ]);
    expect(value.agents.map((a) => a.contractValidated)).toEqual([
      false,
      undefined,
      undefined,
    ]);
    // Consumo do agente nunca vira observação de uma referência específica.
    expect([...hitObservations(value, "hit-0").get("classification")!]).toEqual(
      ["included"],
    );
  });
  it("treats a successful retrieval with zero hits as distinct from absence", () => {
    const done = buildRagInvestigation(rag({ retrieval_status: "SUCCEEDED" }));
    expect(done.retrievalStatus).toBe("SUCCEEDED");
    expect(done.hits).toEqual([]);
    expect(buildRagInvestigation(rag({})).retrievalStatus).toBeUndefined();
  });
  it("does not mutate the API payload", () => {
    const payload = rag({
      hits: [hit("c1")],
      agents: { classification: { included: [{ id: "c1" }] } },
    });
    const before = JSON.stringify(payload);
    buildRagInvestigation(payload);
    expect(JSON.stringify(payload)).toBe(before);
  });
  it("filters items locally by agent, observation and correlation", () => {
    const value = buildRagInvestigation(
      rag({
        hits: [hit("c1"), hit("c2")],
        agents: {
          classification: { included: [{ id: "c1" }], cited: [{ id: "c1" }] },
          extraction: { included: [{ id: "c9" }] },
        },
      }),
    );
    const items = ragItems(value);
    expect(items.map((item) => item.key)).toEqual([
      "hit-0",
      "hit-1",
      "extraction-included-0",
    ]);
    const keys = (filters: Partial<typeof emptyRagFilters>) =>
      filterRagItems(value, items, { ...emptyRagFilters, ...filters }).map(
        (item) => item.key,
      );
    expect(keys({ correlation: "linked" })).toEqual(["hit-0"]);
    expect(keys({ correlation: "unlinked" })).toEqual([
      "hit-1",
      "extraction-included-0",
    ]);
    expect(keys({ agent: "extraction" })).toEqual(["extraction-included-0"]);
    expect(keys({ observation: "cited" })).toEqual(["hit-0"]);
    expect(shortId(H("a"))).toMatch(/…/);
    expect(shortId("c1")).toBe("c1");
  });
});

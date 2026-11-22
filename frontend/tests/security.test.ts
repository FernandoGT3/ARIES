import { createServer as createHttpServer } from "node:http";
import { createServer as createViteServer } from "vite";
import { expect, it, describe } from "vitest";
import { allowedRequest, backendTarget, localBoundary } from "../dev/security";

// ---------------------------------------------------------------------------
// Base fixture — valid same-origin GET for the legacy overview endpoint
// ---------------------------------------------------------------------------
const valid = {
  method: "GET",
  url: "/api/overview?kind=PROSPECTIVE_S37",
  headers: {
    host: "127.0.0.1:5173",
    origin: "http://127.0.0.1:5173",
    "sec-fetch-site": "same-origin",
  },
};

// ---------------------------------------------------------------------------
// 1. Legacy endpoints preserved
// ---------------------------------------------------------------------------
describe("historical endpoints preserved", () => {
  it("allows GET /api/overview (legacy S35/S37)", () => {
    expect(
      allowedRequest(
        { ...valid, url: "/api/overview?kind=HISTORICAL_S35" },
        5173,
      ),
    ).toBe(true);
  });
  it("allows GET /api/document (legacy)", () => {
    expect(
      allowedRequest(
        { ...valid, url: "/api/document?kind=HISTORICAL_S35&id=abc" },
        5173,
      ),
    ).toBe(true);
  });
  it("allows GET /api/evidence (legacy)", () => {
    expect(
      allowedRequest(
        {
          ...valid,
          url: "/api/evidence?kind=HISTORICAL_S35&id=abc&stage=extraction&index=0",
        },
        5173,
      ),
    ).toBe(true);
  });
  it("allows HEAD for legacy overview", () => {
    expect(allowedRequest({ ...valid, method: "HEAD" }, 5173)).toBe(true);
  });
});

// ---------------------------------------------------------------------------
// 2. S50-A endpoints allowed on correct origin
// ---------------------------------------------------------------------------
describe("S50-A endpoints allowed on correct origin", () => {
  it("allows GET /api/s50/overview on correct origin", () => {
    expect(
      allowedRequest(
        { ...valid, url: "/api/s50/overview?source=FUNCTIONAL_BATCH" },
        5173,
      ),
    ).toBe(true);
  });
  it("allows GET /api/s50/document on correct origin", () => {
    expect(
      allowedRequest(
        {
          ...valid,
          url: "/api/s50/document?source=FUNCTIONAL_BATCH&id=" + "a".repeat(64),
        },
        5173,
      ),
    ).toBe(true);
  });
  it("allows HEAD /api/s50/overview on correct origin", () => {
    expect(
      allowedRequest(
        {
          ...valid,
          method: "HEAD",
          url: "/api/s50/overview?source=PROSPECTIVE_BATCH",
        },
        5173,
      ),
    ).toBe(true);
  });
});

// ---------------------------------------------------------------------------
// 3. S50-A: reject bad method
// ---------------------------------------------------------------------------
describe("S50-A: unsafe method rejected", () => {
  it("rejects POST /api/s50/overview", () => {
    expect(
      allowedRequest(
        {
          ...valid,
          method: "POST",
          url: "/api/s50/overview?source=FUNCTIONAL_BATCH",
        },
        5173,
      ),
    ).toBe(false);
  });
});

// ---------------------------------------------------------------------------
// 4. S50-A: reject bad host / origin / sec-fetch-site
// ---------------------------------------------------------------------------
describe("S50-A: bad host / origin / sec-fetch-site rejected", () => {
  it("rejects unexpected host on S50 route", () => {
    expect(
      allowedRequest(
        {
          ...valid,
          url: "/api/s50/overview?source=FUNCTIONAL_BATCH",
          headers: { ...valid.headers, host: "attacker.invalid:5173" },
        },
        5173,
      ),
    ).toBe(false);
  });
  it("rejects external origin on S50 route", () => {
    expect(
      allowedRequest(
        {
          ...valid,
          url: "/api/s50/overview?source=FUNCTIONAL_BATCH",
          headers: { ...valid.headers, origin: "https://attacker.invalid" },
        },
        5173,
      ),
    ).toBe(false);
  });
  it("rejects Sec-Fetch-Site: cross-site on S50 route", () => {
    expect(
      allowedRequest(
        {
          ...valid,
          url: "/api/s50/overview?source=FUNCTIONAL_BATCH",
          headers: { ...valid.headers, "sec-fetch-site": "cross-site" },
        },
        5173,
      ),
    ).toBe(false);
  });
});

// ---------------------------------------------------------------------------
// 5. Unlisted /api/* routes rejected (no wildcard)
// ---------------------------------------------------------------------------
describe("S51 endpoints: read-only allowlist", () => {
  it("allows GET /api/s51/overview and /api/s51/document", () => {
    expect(
      allowedRequest({ ...valid, url: "/api/s51/overview?condition=C0" }, 5173),
    ).toBe(true);
    expect(
      allowedRequest(
        {
          ...valid,
          url: "/api/s51/document?condition=C0&id=" + "a".repeat(64),
        },
        5173,
      ),
    ).toBe(true);
  });
  it("allows GET /api/s51/comparison", () => {
    expect(
      allowedRequest(
        { ...valid, url: "/api/s51/comparison?baseline=C0&condition=C1-v2" },
        5173,
      ),
    ).toBe(true);
    expect(
      allowedRequest(
        {
          ...valid,
          method: "POST",
          url: "/api/s51/comparison?baseline=C0&condition=C1-v2",
        },
        5173,
      ),
    ).toBe(false);
  });
  it("rejects unsafe methods and unlisted S51 routes", () => {
    expect(
      allowedRequest(
        { ...valid, method: "POST", url: "/api/s51/overview?condition=C0" },
        5173,
      ),
    ).toBe(false);
    for (const url of [
      "/api/s51/evidence?condition=C0",
      "/api/s51/feedback",
      "/api/s51",
    ])
      expect(allowedRequest({ ...valid, url }, 5173)).toBe(false);
  });
});

describe("unlisted /api routes rejected", () => {
  it("rejects /api/s50/other (not in allowlist)", () => {
    expect(allowedRequest({ ...valid, url: "/api/s50/other" }, 5173)).toBe(
      false,
    );
  });
  it("rejects /api/private.json", () => {
    expect(allowedRequest({ ...valid, url: "/api/private.json" }, 5173)).toBe(
      false,
    );
  });
  it("rejects /api/admin", () => {
    expect(allowedRequest({ ...valid, url: "/api/admin" }, 5173)).toBe(false);
  });
});

// ---------------------------------------------------------------------------
// 6. Path-prefix / path-traversal attacks rejected
// ---------------------------------------------------------------------------
describe("path-prefix and similar attacks rejected", () => {
  it("rejects /api/s50overview (no slash separator)", () => {
    expect(allowedRequest({ ...valid, url: "/api/s50overview" }, 5173)).toBe(
      false,
    );
  });
  it("rejects /api/s50/overview/extra (suffix after allowed path)", () => {
    expect(
      allowedRequest({ ...valid, url: "/api/s50/overview/extra" }, 5173),
    ).toBe(false);
  });
  it("rejects //attacker.invalid/api (double-slash URL)", () => {
    expect(
      allowedRequest({ ...valid, url: "//attacker.invalid/api" }, 5173),
    ).toBe(false);
  });
  it("rejects /api/s50/document%2Fextra (encoded slash)", () => {
    expect(
      allowedRequest({ ...valid, url: "/api/s50/document%2Fextra" }, 5173),
    ).toBe(false);
  });
});

// ---------------------------------------------------------------------------
// 7. Original unsafe-request matrix preserved
// ---------------------------------------------------------------------------
describe("original unsafe-request matrix", () => {
  it.each([
    { method: "POST" },
    { url: "/api/private.json" },
    { url: "//attacker.invalid/api" },
    { headers: { ...valid.headers, origin: "https://attacker.invalid" } },
    { headers: { ...valid.headers, host: "attacker.invalid:5173" } },
    { headers: { ...valid.headers, "sec-fetch-site": "cross-site" } },
  ])("rejects unsafe request %j", (change) => {
    expect(allowedRequest({ ...valid, ...change }, 5173)).toBe(false);
  });
});

// ---------------------------------------------------------------------------
// 8. backendTarget validation
// ---------------------------------------------------------------------------
describe("backendTarget validation", () => {
  it.each([
    "https://127.0.0.1:8766",
    "http://localhost:8766",
    "http://127.0.0.1:8766/private",
    "http://user:pass@127.0.0.1:8766",
    "http://10.0.0.1:8766",
  ])("rejects unsafe backend %s", (target) => {
    expect(() => backendTarget(target)).toThrow();
  });
  it("accepts explicit loopback backend", () => {
    expect(backendTarget()).toBe("http://127.0.0.1:8766");
  });
});

// ---------------------------------------------------------------------------
// 9. Integration: actual Vite middleware and proxy over loopback HTTP.
// ---------------------------------------------------------------------------
describe("middleware integration (no fetch mock)", () => {
  it("routes allowed S50 and historical requests through Vite's proxy", async () => {
    const observed: string[] = [];
    const backend = createHttpServer((req, res) => {
      observed.push(req.url ?? "");
      res.writeHead(200, { "Content-Type": "application/json" });
      res.end('{"proxied":true}');
    });
    await new Promise<void>((resolve) =>
      backend.listen(0, "127.0.0.1", resolve),
    );
    const backendPort = (backend.address() as { port: number }).port;

    const reservation = createHttpServer();
    await new Promise<void>((resolve) =>
      reservation.listen(0, "127.0.0.1", resolve),
    );
    const vitePort = (reservation.address() as { port: number }).port;
    await new Promise<void>((resolve) => reservation.close(() => resolve()));

    const vite = await createViteServer({
      configFile: false,
      plugins: [localBoundary(vitePort)],
      server: {
        host: "127.0.0.1",
        port: vitePort,
        strictPort: true,
        proxy: { "/api": { target: `http://127.0.0.1:${backendPort}` } },
      },
    });
    try {
      await vite.listen();
      const base = `http://127.0.0.1:${vitePort}`;
      for (const path of [
        "/api/s50/overview?source=FUNCTIONAL_BATCH",
        "/api/s50/document?source=FUNCTIONAL_BATCH&id=" + "a".repeat(64),
        "/api/overview?kind=HISTORICAL_S35",
      ]) {
        const response = await fetch(base + path, {
          headers: { Origin: base, "Sec-Fetch-Site": "same-origin" },
        });
        expect(response.status).toBe(200);
        expect(await response.json()).toEqual({ proxied: true });
        expect(response.headers.get("Cache-Control")).toBe("no-store");
      }
      const rejected = await fetch(
        base + "/api/s50/overview?source=FUNCTIONAL_BATCH",
        {
          headers: { Origin: "https://attacker.invalid" },
        },
      );
      expect(rejected.status).toBe(403);
      expect(observed).toEqual([
        "/api/s50/overview?source=FUNCTIONAL_BATCH",
        "/api/s50/document?source=FUNCTIONAL_BATCH&id=" + "a".repeat(64),
        "/api/overview?kind=HISTORICAL_S35",
      ]);
    } finally {
      await vite.close();
      await new Promise<void>((resolve) => backend.close(() => resolve()));
    }
  });
});

// ---------------------------------------------------------------------------
// E2: Briefing ARIES, somente leitura
// ---------------------------------------------------------------------------
describe("E2: Briefing read-only routes", () => {
  it("allows the three Briefing GET routes and nothing else under /api/briefing", () => {
    for (const url of [
      "/api/briefing/overview",
      "/api/briefing/period?period=2026-10-23",
      "/api/briefing/sources",
    ])
      expect(allowedRequest({ ...valid, url }, 5173)).toBe(true);
    expect(
      allowedRequest({ ...valid, url: "/api/briefing/generate" }, 5173),
    ).toBe(false);
    expect(
      allowedRequest(
        { ...valid, method: "POST", url: "/api/briefing/overview" },
        5173,
      ),
    ).toBe(false);
  });

  it("E3-D: allows only the two read-only pilot routes", () => {
    for (const url of [
      "/api/briefing/pilot",
      "/api/briefing/pilot/document?pilot_id=e3-test:T1",
    ])
      expect(allowedRequest({ ...valid, url }, 5173)).toBe(true);
    for (const url of [
      "/api/briefing/pilot/rights",
      "/api/briefing/pilot/build",
    ])
      expect(allowedRequest({ ...valid, url }, 5173)).toBe(false);
    expect(
      allowedRequest(
        { ...valid, method: "POST", url: "/api/briefing/pilot/document" },
        5173,
      ),
    ).toBe(false);
  });
});

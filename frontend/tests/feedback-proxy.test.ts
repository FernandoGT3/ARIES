import { createServer } from "node:http";
import { createServer as createVite } from "vite";
import { expect, it } from "vitest";
import { feedbackBoundary, sanitizeFeedbackProxy } from "../dev/feedback";
import { localBoundary, sanitizeReadonlyProxy } from "../dev/security";

it("uses actual Vite feedback middleware/proxy and keeps readonly POST denied", async () => {
  const observed: Array<{ route: string; authorization?: string }> = [];
  const backend = createServer((req, res) => {
    observed.push({
      route: `${req.method} ${req.url}`,
      authorization: req.headers.authorization,
    });
    res.writeHead(200, { "Content-Type": "application/json" });
    res.end('{"synthetic_transport":true}');
  });
  await new Promise<void>((resolve) => backend.listen(0, "127.0.0.1", resolve));
  const target = `http://127.0.0.1:${(backend.address() as { port: number }).port}`;
  const reservation = createServer();
  await new Promise<void>((resolve) =>
    reservation.listen(0, "127.0.0.1", resolve),
  );
  const port = (reservation.address() as { port: number }).port;
  await new Promise<void>((resolve) => reservation.close(() => resolve()));
  const vite = await createVite({
    configFile: false,
    plugins: [feedbackBoundary(target, port), localBoundary(port)],
    server: {
      host: "127.0.0.1",
      port,
      strictPort: true,
      proxy: {
        "/feedback": {
          target,
          configure(proxy) {
            proxy.on("proxyReq", (request) =>
              sanitizeFeedbackProxy(request, target),
            );
          },
        },
        "/api": {
          target,
          configure(proxy) {
            proxy.on("proxyReq", (request) =>
              sanitizeReadonlyProxy(request, target),
            );
          },
        },
      },
    },
  });
  try {
    await vite.listen();
    const base = `http://127.0.0.1:${port}`;
    const headers = {
      Origin: base,
      Authorization: "Bearer synthetic",
      "X-ARIES-Feedback": "1",
      "Content-Type": "application/json",
    };
    expect(
      (
        await fetch(
          base + "/feedback/context?source=FUNCTIONAL_BATCH&id=test",
          { headers },
        )
      ).status,
    ).toBe(200);
    expect(
      (
        await fetch(base + "/feedback/events", {
          method: "POST",
          headers,
          body: "{}",
        })
      ).status,
    ).toBe(200);
    for (const path of [
      "/api/s50/document",
      "/api/document",
      "/feedback/events/extra",
    ]) {
      expect(
        (await fetch(base + path, { method: "POST", headers, body: "{}" }))
          .status,
      ).toBe(403);
    }
    expect(
      (
        await fetch(base + "/feedback/events", {
          method: "POST",
          headers: { ...headers, Origin: "https://evil.invalid" },
          body: "{}",
        })
      ).status,
    ).toBe(403);
    expect(
      (
        await fetch(base + "/api/s50/overview?source=FUNCTIONAL_BATCH", {
          headers,
        })
      ).status,
    ).toBe(200);
    expect(observed).toEqual([
      {
        route: "GET /feedback/context?source=FUNCTIONAL_BATCH&id=test",
        authorization: "Bearer synthetic",
      },
      { route: "POST /feedback/events", authorization: "Bearer synthetic" },
      {
        route: "GET /api/s50/overview?source=FUNCTIONAL_BATCH",
        authorization: undefined,
      },
    ]);
  } finally {
    await vite.close();
    await new Promise<void>((resolve) => backend.close(() => resolve()));
  }
});

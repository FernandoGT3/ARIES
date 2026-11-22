import type { ClientRequest, IncomingMessage, ServerResponse } from "node:http";
import type { Plugin } from "vite";
import { feedbackValidated, type FeedbackRequest } from "./feedback.ts";

export function backendTarget(value = "http://127.0.0.1:8766"): string {
  const url = new URL(value);
  if (
    url.protocol !== "http:" ||
    url.hostname !== "127.0.0.1" ||
    !url.port ||
    url.username ||
    url.password ||
    url.pathname !== "/" ||
    url.search ||
    url.hash
  )
    throw new Error(
      "ARIES_API_TARGET deve ser HTTP loopback com porta explícita.",
    );
  return url.origin;
}

export function sanitizeReadonlyProxy(request: ClientRequest, target: string) {
  request.setHeader("Origin", target);
  request.removeHeader("cookie");
  request.removeHeader("authorization");
}

export function allowedRequest(
  req: Pick<IncomingMessage, "headers" | "method" | "url">,
  port: number,
): boolean {
  const host = `127.0.0.1:${port}`;
  if (
    req.headers.host !== host ||
    (req.headers.origin !== undefined &&
      req.headers.origin !== `http://${host}`)
  )
    return false;
  if (
    ![undefined, "same-origin", "none"].includes(
      req.headers["sec-fetch-site"] as string | undefined,
    )
  )
    return false;
  if (
    !["GET", "HEAD"].includes(req.method ?? "") ||
    !req.url?.startsWith("/") ||
    req.url.startsWith("//")
  )
    return false;
  if (req.url.startsWith("/api")) {
    const url = new URL(req.url, `http://${host}`);
    if (
      ![
        "/api/overview",
        "/api/document",
        "/api/evidence",
        "/api/s50/overview",
        "/api/s50/document",
        "/api/s51/overview",
        "/api/s51/document",
        "/api/s51/comparison",
        "/api/a09/overview",
        "/api/a09/queue",
        "/api/a09/document",
        "/api/briefing/overview",
        "/api/briefing/period",
        "/api/briefing/sources",
        "/api/briefing/pilot",
        "/api/briefing/pilot/document",
      ].includes(url.pathname)
    )
      return false;
  }
  return true;
}

export function localBoundary(port: number): Plugin {
  const middleware = (
    req: IncomingMessage,
    res: ServerResponse,
    next: () => void,
  ) => {
    res.setHeader("Cache-Control", "no-store");
    res.setHeader("Referrer-Policy", "no-referrer");
    res.setHeader("X-Content-Type-Options", "nosniff");
    if (
      !(req as FeedbackRequest)[feedbackValidated] &&
      !allowedRequest(req, port)
    ) {
      res.writeHead(403, { "Content-Type": "application/json" });
      res.end('{"error":"LOCAL_ORIGIN_REQUIRED"}');
      return;
    }
    next();
  };
  return {
    name: "aries-loopback-boundary",
    configureServer(server) {
      server.middlewares.use(middleware);
    },
  };
}

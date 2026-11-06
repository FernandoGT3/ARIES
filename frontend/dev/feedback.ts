import type { ClientRequest, IncomingMessage } from "node:http";
import type { Plugin } from "vite";

export function feedbackAllowed(
  req: Pick<IncomingMessage, "headers" | "method" | "url">,
  port: number,
): boolean {
  const origin = `http://127.0.0.1:${port}`;
  const path = req.url?.split("?")[0];
  return (
    req.headers.host === `127.0.0.1:${port}` &&
    (req.headers.origin === origin ||
      (req.method === "GET" && req.headers.origin === undefined)) &&
    [undefined, "same-origin", "none"].includes(
      req.headers["sec-fetch-site"] as string | undefined,
    ) &&
    req.headers["x-aries-feedback"] === "1" &&
    !req.headers.cookie &&
    typeof req.headers.authorization === "string" &&
    ((req.method === "GET" && path === "/feedback/context") ||
      (req.method === "POST" &&
        req.url === "/feedback/events" &&
        req.headers["content-type"] === "application/json"))
  );
}

export function sanitizeFeedbackProxy(request: ClientRequest, target: string) {
  request.setHeader("Origin", target);
  request.removeHeader("cookie");
}

// The old read-only guard is unchanged. Only an explicitly enabled, separate
// boundary handles these routes before it; all other requests reach that guard.
export function feedbackBoundary(
  target: string | undefined,
  port = 5173,
): Plugin {
  return {
    name: "aries-feedback-boundary",
    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        if (!req.url?.startsWith("/feedback")) return next();
        res.setHeader("Cache-Control", "no-store");
        if (!target || !feedbackAllowed(req, port)) {
          res.writeHead(403, { "Content-Type": "application/json" });
          res.end('{"error":"S50B_DISABLED_OR_ORIGIN"}');
          return;
        }
        // Vite's own proxy middleware is mounted later; skip only the readonly
        // guard using a private Symbol, never a browser-controlled header.
        (req as FeedbackRequest)[feedbackValidated] = true;
        next();
      });
    },
  };
}
export const feedbackValidated = Symbol("feedbackValidated");
export type FeedbackRequest = IncomingMessage & {
  [feedbackValidated]?: boolean;
};
